import csv
import io
from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from src.core.session import get_async_session
from src.models.product import Product

router = APIRouter()

def process_csv_chunk(chunk: str, db: Session):
    # Convert string chunk to file-like object
    file_like = io.StringIO(chunk)
    reader = csv.DictReader(file_like)
    
    products = []
    for row in reader:
        # Create product from CSV row
        product_data = {
            "name": row["name"],
            "sku": row["sku"].lower(),  # Ensure case-insensitive SKU
            "description": row.get("description", ""),
            "is_active": True  # Default to active
        }
        products.append(product_data)
    
    # Batch upsert products
    if products:
        for product_data in products:
            # Check if product with this SKU exists
            existing_product = db.query(Product).filter(
                Product.sku.ilike(product_data["sku"])
            ).first()
            
            if existing_product:
                # Update existing product
                for key, value in product_data.items():
                    setattr(existing_product, key, value)
            else:
                # Create new product
                db_product = Product(**product_data)
                db.add(db_product)
        
        db.commit()

@router.post("/import/csv", status_code=status.HTTP_202_ACCEPTED)
async def import_products(
    file: UploadFile,
    session: AsyncSession = Depends(get_async_session)
):
    if not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV files are allowed"
        )
    
    try:
        # Read file in chunks for memory efficiency
        chunk_size = 1024 * 1024  # 1MB chunks
        chunk = ""
        
        while True:
            data = await file.read(chunk_size)
            if not data:
                break
                
            # Decode bytes to string and process
            chunk += data.decode('utf-8')
            # Process complete lines
            lines = chunk.split('\n')
            chunk = lines.pop()  # Keep last incomplete line for next chunk
            
            if lines:
                # Join complete lines and process
                process_csv_chunk('\n'.join(lines), db)
        
        # Process any remaining data
        if chunk:
            process_csv_chunk(chunk, db)
            
        return {"message": "File is being processed"}
        
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing file: {str(e)}"
        )
