from typing import List, Dict, Optional, Any, Union
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.sql.expression import func

from src.dao.model import Product
from src.dto.product import ProductCreate, ProductUpdate, ProductInDB

class ProductRepository:
    """Repository for handling database operations for Products."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_sku(self, sku: str) -> Optional[Product]:
        """Get a product by its SKU.
        
        Args:
            sku: The SKU to search for (will be converted to lowercase)
            
        Returns:
            The product if found, None otherwise
        """
        sku = sku.lower() if sku else sku
        stmt = select(Product).where(Product.sku == sku)
        result = await self.session.execute(stmt)
        return result.scalars().first()
        
    async def get_by_skus(self, skus: List[str]) -> List[Product]:
        """Get multiple products by their SKUs.
        
        Args:
            skus: List of SKUs to search for (will be converted to lowercase)
            
        Returns:
            List of products found
        """
        if not skus:
            return []
            
        skus = [sku.lower() for sku in skus if sku]
        stmt = select(Product).where(Product.sku.in_(skus))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create(self, product_data: Union[Dict[str, Any], ProductCreate]) -> Product:
        """Create a new product.
        
        Args:
            product_data: Dictionary or ProductCreate instance with product data
            
        Returns:
            The created product
        """
        if isinstance(product_data, dict):
            product_data = ProductCreate(**product_data)
            
        db_product = Product(
            name=product_data.name,
            sku=product_data.sku,
            description=product_data.description,
            is_active=product_data.is_active
        )
        self.session.add(db_product)
        await self.session.commit()
        await self.session.refresh(db_product)
        return db_product

    async def update(
        self, 
        db_product: Product, 
        update_data: Union[Dict[str, Any], ProductUpdate]
    ) -> Product:
        """Update an existing product.
        
        Args:
            db_product: The product to update
            update_data: Dictionary or ProductUpdate instance with update data
            
        Returns:
            The updated product
        """
        if isinstance(update_data, dict):
            update_data = ProductUpdate(**update_data)
            
        update_dict = update_data.model_dump(exclude_unset=True)
        
        for key, value in update_dict.items():
            setattr(db_product, key, value)
            
        self.session.add(db_product)
        await self.session.commit()
        await self.session.refresh(db_product)
        return db_product

    async def bulk_upsert(self, products_data: List[Union[Dict, ProductCreate]]) -> int:
        """Bulk upsert products.
        
        Args:
            products_data: List of product data to upsert (can be dicts or ProductCreate instances)
            
        Returns:
            Number of affected rows
        """
        if not products_data:
            return 0
            
        # Convert all SKUs to lowercase and create a mapping
        products_map = {}
        for item in products_data:
            if isinstance(item, dict):
                sku = item.get('sku', '').lower()
                if sku:  # Only process items with valid SKUs
                    products_map[sku] = item
            elif hasattr(item, 'sku') and item.sku:
                products_map[item.sku.lower()] = item
        
        if not products_map:
            return 0
            
        # Get existing products in a single query
        existing_products = await self.get_by_skus(list(products_map.keys()))
        existing_skus = {p.sku.lower(): p for p in existing_products}
        
        # Process updates and creates
        created = updated = 0
        for sku, product_data in products_map.items():
            if sku in existing_skus:
                await self.update(existing_skus[sku], product_data)
                updated += 1
            else:
                await self.create(product_data)
                created += 1
        
        await self.session.commit()
        return created + updated

    async def get_all_active(self) -> List[Product]:
        """Get all active products."""
        stmt = select(Product).where(Product.is_active == True).order_by(Product.sku)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_ids(self, product_ids: List[int]) -> List[Product]:
        """Get multiple products by their IDs."""
        if not product_ids:
            return []
            
        stmt = select(Product).where(Product.id.in_(product_ids))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())