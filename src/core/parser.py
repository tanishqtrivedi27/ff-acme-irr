import csv
import io
from typing import Dict, List, BinaryIO


def parse_csv_chunk(chunk: str) -> List[Dict]:
    """Parse a chunk of CSV data into a list of product dictionaries.
    
    Args:
        chunk: String containing CSV data
        
    Returns:
        List of dictionaries containing product data
    """
    file_like = io.StringIO(chunk)
    reader = csv.DictReader(file_like)
    
    products = []
    for row in reader:
        product_data = {
            "name": row["name"],
            "sku": row["sku"].lower(),  # Ensure case-insensitive SKU
            "description": row.get("description", ""),
            "is_active": True  # Default to active
        }
        products.append(product_data)
    
    return products