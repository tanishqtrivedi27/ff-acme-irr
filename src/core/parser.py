import csv
import io
from typing import Dict, List

def validate_csv_structure(file_content: str) -> tuple[bool, str]:
    """Validate CSV file structure.
    
    Args:
        file_content: CSV file content as string
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    try:
        if not file_content or not file_content.strip():
            return False, "File is empty"
        
        file_like = io.StringIO(file_content)
        reader = csv.DictReader(file_like)
        
        required_columns = {'name', 'sku'}
        headers = reader.fieldnames
        
        if not headers:
            return False, "No headers found in CSV file"
        
        if not required_columns.issubset(set(headers)):
            missing = required_columns - set(headers)
            return False, f"Missing required columns: {', '.join(missing)}"
        
        return True, ""
    except Exception as e:
        return False, f"Error validating CSV structure: {str(e)}"