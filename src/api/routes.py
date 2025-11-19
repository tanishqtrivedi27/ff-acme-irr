from fastapi import APIRouter, Depends, HTTPException, UploadFile, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import uuid

from starlette.responses import JSONResponse
from starlette.status import HTTP_204_NO_CONTENT, HTTP_201_CREATED

from src.core.session import get_async_session
from src.core.parser import parse_csv_chunk, validate_csv_structure
from src.dao.repository import ProductRepository
from src.dto.schemas import ProductCreate, ProductUpdate, ProductInDB, ProductSearchQuery, ProductListResponse

router = APIRouter(prefix="/api/v1", tags=["products"])


def get_product_repo(session: AsyncSession = Depends(get_async_session)) -> ProductRepository:
    """Dependency that creates a ProductRepository instance."""
    return ProductRepository(session)

@router.post("/import/csv", status_code=status.HTTP_202_ACCEPTED)
async def import_products(
    file: UploadFile,
    product_repo: ProductRepository = Depends(get_product_repo)
):
    """Import products from a CSV file."""
    if not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV files are allowed"
        )
    
    try:
        # Read and validate the file
        content = await file.read()
        is_valid, error = validate_csv_structure(content.decode('utf-8'))
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid CSV file: {error}"
            )
        
        # Parse and import products
        products_data = parse_csv_chunk(content.decode('utf-8'))
        if not products_data:
            return {"message": "No valid products found in the file"}
        
        # Use repository to handle the import
        count = await product_repo.bulk_upsert(products_data)
        
        return {
            "message": "File processed successfully",
            "total_records": count
        }
        
    except HTTPException:
        raise
    except Exception as e:
        await product_repo.session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing file: {str(e)}"
        )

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
            detail="Failed to update product. Possible SKU conflict."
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
