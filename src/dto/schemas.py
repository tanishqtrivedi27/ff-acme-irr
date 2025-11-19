from pydantic import BaseModel, Field, ConfigDict, AfterValidator
from typing import Optional, Annotated
import uuid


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
    name: Optional[str] = Field(None, max_length=255)
    sku: Annotated[Optional[str], AfterValidator(lambda x: x.lower() if x else x)] = Field(..., max_length=255)
    description: Optional[str] = None
    is_active: Optional[bool] = None


class ProductInDB(ProductBase):
    id: uuid.UUID
