from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, and_, func, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.dao.model import Product
from src.dto.schemas import ProductCreate, ProductUpdate, ProductSearchQuery


class ProductRepository:
    """Repository for Product CRUD + filtering + full-text search."""

    DEFAULT_PAGE_SIZE = 20
    ALLOWED_UPDATE_FIELDS = {"name", "sku", "description", "is_active"}

    def __init__(self, session: AsyncSession):
        self.session = session

    # ---------------------------------------------------------
    # PAGINATION HELPER
    # ---------------------------------------------------------
    async def _paginate(self, stmt, page: int = 1):
        if page < 1:
            page = 1

        # Count total rows
        total_query = await self.session.execute(select(func.count()).select_from(stmt.subquery()))
        total = total_query.scalar() or 0

        page_size = self.DEFAULT_PAGE_SIZE
        total_pages = max(1, (total + page_size - 1) // page_size)

        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        result = await self.session.execute(stmt)

        return {
            "products": result.scalars().all(),
            "total": total,
            "total_pages": total_pages,
            "current_page": page,
            "next_page": page + 1 if page < total_pages else None,
            "prev_page": page - 1 if page > 1 else None,
        }

    # ---------------------------------------------------------
    # CREATE
    # ---------------------------------------------------------
    async def create(self, data: ProductCreate) -> Optional[Product]:
        stmt = (
            pg_insert(Product)
            .values(**data.model_dump())
            .on_conflict_do_nothing(index_elements=["sku"])
            .returning(Product)
        )

        try:
            result = await self.session.execute(stmt)
            product = result.scalar_one_or_none()

            if not product:
                await self.session.rollback()
                return None

            await self.session.commit()
            return product

        except IntegrityError:
            await self.session.rollback()
            return None

    # ---------------------------------------------------------
    # UPDATE / DELETE
    # ---------------------------------------------------------
    async def update(self, product_id: UUID, update_data: ProductUpdate) -> Optional[Product]:
        product = await self.get_by_id(product_id)
        if not product:
            return None

        update_dict = update_data.model_dump()

        for key, value in update_dict.items():
            setattr(product, key, value)

        try:
            await self.session.commit()
        except IntegrityError:
            await self.session.rollback()
            return None

        await self.session.refresh(product)
        return product

    async def soft_delete(self, product_id: UUID) -> bool:
        product = await self.get_by_id(product_id)
        if not product:
            return False

        product.is_deleted = True
        product.is_active = False

        await self.session.commit()
        return True

    async def bulk_delete(self) -> int:
        """Soft-delete multiple products by ID."""

        stmt = (
            update(Product)
            .where(Product.is_deleted == False)
            .values(
                is_deleted=True,
                is_active=False
            )
            .returning(Product.id)
        )

        result = await self.session.execute(stmt)
        deleted_ids = result.scalars().all()
        await self.session.commit()

        return len(deleted_ids)
    # ---------------------------------------------------------
    # UPSERT FOR FILE UPLOAD
    # ---------------------------------------------------------
    async def bulk_upsert(self, items: List[ProductCreate]) -> int:
        if not items:
            return 0

        rows = [item.model_dump() for item in items]

        base_stmt = pg_insert(Product).values(rows)

        stmt = base_stmt.on_conflict_do_update(
            index_elements=["sku"],
            set_={
                "name": base_stmt.excluded.name,
                "description": base_stmt.excluded.description,
                "is_active": base_stmt.excluded.is_active,
            },
        )

        await self.session.execute(stmt)
        await self.session.commit()

        return len(items)

    # ---------------------------------------------------------
    # GETTERS
    # ---------------------------------------------------------
    async def get_by_id(self, product_id: UUID) -> Optional[Product]:
        stmt = select(Product).where(and_(Product.id == product_id, Product.is_deleted == False))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    # ---------------------------------------------------------
    # SEARCH + FILTER + PAGINATION
    # ---------------------------------------------------------

    async def search(self, params: ProductSearchQuery, page: int = 1, full_text: bool = False):
        stmt = select(Product)
        conditions = [Product.is_deleted == False]

        if params.is_active is not None:
            conditions.append(Product.is_active == params.is_active)

        if full_text:
            text_parts = []
            if params.name:
                text_parts.append(Product.name)
            if params.sku:
                text_parts.append(Product.sku)
            if params.description:
                text_parts.append(Product.description)

            if text_parts:  # Only apply FTS if at least one field sent
                vector = func.to_tsvector(
                    "english",
                    func.concat_ws(" ", *[func.coalesce(p, "") for p in text_parts])
                )
                tsquery_parts = " ".join([
                    p for p in [params.name, params.sku, params.description]
                    if p is not None
                ])
                tsquery = func.websearch_to_tsquery("english", tsquery_parts)

                conditions.append(vector.op("@@")(tsquery))

        # LIKE SEARCH MODE (fallback)
        else:
            if params.name:
                conditions.append(Product.name.ilike(f"%{params.name}%"))

            if params.sku:
                conditions.append(Product.sku.ilike(f"%{params.sku}%"))

            if params.description:
                conditions.append(Product.description.ilike(f"%{params.description}%"))

        # Apply conditions
        if conditions:
            stmt = stmt.where(and_(*conditions))

        stmt = stmt.order_by(Product.name.asc())
        return await self._paginate(stmt, page)
