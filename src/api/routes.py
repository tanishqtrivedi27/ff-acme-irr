import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.responses import JSONResponse
from starlette.status import HTTP_204_NO_CONTENT, HTTP_201_CREATED

from src.core.session import get_async_session
from src.dao.repository import ProductRepository
from src.dto.schemas import ProductCreate, ProductUpdate, ProductInDB, ProductSearchQuery, ProductListResponse

router = APIRouter(prefix="/api/v1", tags=["products"])


def get_product_repo(session: AsyncSession = Depends(get_async_session)) -> ProductRepository:
    """Dependency that creates a ProductRepository instance."""
    return ProductRepository(session)

@router.get("/products", response_model=ProductListResponse)
async def list_products(
    name: Optional[str] = None,
    sku: Optional[str] = None,
    description: Optional[str] = None,
    is_active: Optional[bool] = None,
    page: int = Query(1, ge=1),
    repo: ProductRepository = Depends(get_product_repo)
):
    query = ProductSearchQuery(
        name=name,
        sku=sku,
        description=description,
        is_active=is_active,
    )

    resp = await repo.search(query, page)
    return resp

# -----------------------------------------------------------------------------
# GET /products/{id}  → Retrieve by ID
# -----------------------------------------------------------------------------
@router.get("/products/{product_id}", response_model=ProductInDB)
async def get_product(
    product_id: uuid.UUID,
    repo: ProductRepository = Depends(get_product_repo)
):
    product = await repo.get_by_id(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product

# -----------------------------------------------------------------------------
# POST /products  → Create
# -----------------------------------------------------------------------------
@router.post("/products", response_model=ProductInDB, status_code=HTTP_201_CREATED)
async def create_product(
    data: ProductCreate,
    repo: ProductRepository = Depends(get_product_repo)
):
    product = await repo.create(data)
    if not product:
        raise HTTPException(
            status_code=400,
            detail="Product with same SKU already exists."
        )
    return product


# -----------------------------------------------------------------------------
# PUT /products/{id}  → Full Update
# -----------------------------------------------------------------------------
@router.put("/products/{product_id}", response_model=ProductInDB, status_code=HTTP_201_CREATED)
async def update_product(
    product_id: uuid.UUID,
    data: ProductUpdate,
    repo: ProductRepository = Depends(get_product_repo)
):
    updated = await repo.update(product_id, data)
    if not updated:
        raise HTTPException(
            status_code=400,
            detail="Failed to update product. Possible SKU conflict or No such product exists."
        )
    return updated


# -----------------------------------------------------------------------------
# DELETE /products/{id}
# -----------------------------------------------------------------------------
@router.delete("/products/{product_id}", status_code=HTTP_204_NO_CONTENT)
async def delete_product(
    product_id: uuid.UUID,
    repo: ProductRepository = Depends(get_product_repo)
):
    deleted = await repo.soft_delete(product_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Product not found")
    return None

@router.delete("/products", status_code=HTTP_204_NO_CONTENT)
async def delete_all_products(
    repo: ProductRepository = Depends(get_product_repo)
):
    count = await repo.bulk_delete()

    return JSONResponse({"deleted": count})
