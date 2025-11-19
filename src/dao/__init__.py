from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

# Import models here to ensure they are registered with SQLAlchemy
from .model import Product  # noqa: F401
