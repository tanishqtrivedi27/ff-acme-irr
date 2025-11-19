from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Optional, Any
import uuid

class ProductBase(BaseModel):
    name: str = Field(..., max_length=255)
    sku: str = Field(..., max_length=100)
    description: Optional[str] = None
    is_active: bool = True
    
    @field_validator('sku')
    def lowercase_sku(cls, v: str) -> str:
        """Convert SKU to lowercase."""
        return v.lower() if v else v
        
    model_config = ConfigDict(
        from_attributes=True,
        str_strip_whitespace=True
    )

class ProductCreate(ProductBase):
    pass

class ProductUpdate(ProductBase):
    name: Optional[str] = Field(None, max_length=255)
    sku: Optional[str] = Field(None, max_length=255, to_lower=True)
    description: Optional[str] = None
    is_active: Optional[bool] = None

class ProductInDB(ProductBase):
    id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)