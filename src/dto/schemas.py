import uuid
from typing import Optional, Annotated, List

from pydantic import BaseModel, Field, ConfigDict, AfterValidator


class ProductBase(BaseModel):
    name: str = Field(..., max_length=255)
    sku: Annotated[str, AfterValidator(lambda x: x.lower())] = Field(..., max_length=255)
    description: Optional[str] = None
    is_active: bool = True
    
    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True
    )

class ProductCreate(ProductBase):
    pass

class ProductUpdate(ProductBase):
    pass

class ProductInDB(ProductBase):
    id: uuid.UUID

class ProductSearchQuery(BaseModel):
    name: Optional[str] = None
    sku: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None

class ProductListResponse(BaseModel):
    products: List[ProductInDB]
    total: int
    total_pages: int
    current_page: int
    next_page: Optional[int]
    prev_page: Optional[int]

    model_config = ConfigDict(from_attributes=True)
