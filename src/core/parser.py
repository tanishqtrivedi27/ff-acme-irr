import csv
import io
from typing import Dict, List, Optional

from pydantic import ValidationError

from src.core.job_cache import job_cache
from src.core.session import async_session_maker
from src.dao.repository import ProductRepository
from src.dto.schemas import ProductCreate


BATCH_SIZE = 500
REQUIRED_COLUMNS = {"name", "sku"}


def validate_csv_structure(file_content: str) -> tuple[bool, str]:
    """Validate CSV file structure."""
    try:
        if not file_content or not file_content.strip():
            return False, "File is empty"

        file_like = io.StringIO(file_content)
        reader = csv.DictReader(file_like)

        headers = reader.fieldnames

        if not headers:
            return False, "No headers found in CSV file"

        if not REQUIRED_COLUMNS.issubset(set(headers)):
            missing = REQUIRED_COLUMNS - set(headers)
            return False, f"Missing required columns: {', '.join(missing)}"

        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, f"Error validating CSV structure: {exc}"


def _row_has_values(row: Dict[str, Optional[str]]) -> bool:
    return any((value or "").strip() for value in row.values())


def _count_rows(csv_text: str) -> int:
    file_like = io.StringIO(csv_text)
    reader = csv.DictReader(file_like)
    return sum(1 for row in reader if _row_has_values(row))


def _map_row_to_product(row: Dict[str, Optional[str]], row_number: int) -> ProductCreate:
    name = (row.get("name") or "").strip()
    sku = (row.get("sku") or "").strip()

    if not name or not sku:
        raise ValueError("Missing required fields 'name' or 'sku'")

    description = (row.get("description") or "").strip()

    return ProductCreate(
        name=name,
        sku=sku,
        description=description or None,
    )


def _dedupe_products_by_sku(items: List[ProductCreate]) -> List[ProductCreate]:
    deduped: dict[str, ProductCreate] = {}

    for item in items:
        deduped[item.sku] = item

    return list(deduped.values())


async def process_products_csv(job_id: str, file_bytes: bytes) -> None:
    job_cache.update(job_id, status="processing", message="Validating CSV")

    try:
        text_content = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        job_cache.update(job_id, status="failed", message="Unable to decode file. Use UTF-8 encoding.")
        return

    is_valid, validation_error = validate_csv_structure(text_content)
    if not is_valid:
        job_cache.update(job_id, status="failed", message=validation_error or "Invalid CSV structure.")
        return

    total_rows = _count_rows(text_content)
    job_cache.update(job_id, total_rows=total_rows)

    if total_rows == 0:
        job_cache.update(job_id, status="completed", message="No rows to process.")
        return

    reader = csv.DictReader(io.StringIO(text_content))

    batch: List[ProductCreate] = []
    processed_rows = 0
    error_rows = 0

    try:
        async with async_session_maker() as session:
            repo = ProductRepository(session)

            for row_index, row in enumerate(reader, start=1):
                if not _row_has_values(row):
                    continue

                try:
                    product = _map_row_to_product(row, row_index)
                except (ValueError, ValidationError) as row_error:
                    error_rows += 1
                    job_cache.update(
                        job_id,
                        error_rows=error_rows,
                        processed_rows=processed_rows,
                        message=f"Row {row_index}: {row_error}",
                    )
                    continue

                batch.append(product)

                if len(batch) >= BATCH_SIZE:
                    batch_count = len(batch)
                    deduped_batch = _dedupe_products_by_sku(batch)
                    await repo.bulk_upsert(deduped_batch)
                    processed_rows += batch_count
                    batch.clear()
                    job_cache.update(
                        job_id,
                        processed_rows=processed_rows,
                        error_rows=error_rows,
                        message="Processing batches",
                    )

            if batch:
                batch_count = len(batch)
                deduped_batch = _dedupe_products_by_sku(batch)
                await repo.bulk_upsert(deduped_batch)
                processed_rows += batch_count
                job_cache.update(
                    job_id,
                    processed_rows=processed_rows,
                    error_rows=error_rows,
                    message="Processing batches",
                )

    except Exception as exc:  # noqa: BLE001
        job_cache.update(job_id, status="failed", message=f"Import failed: {exc}")
        return

    job_cache.update(
        job_id,
        status="completed",
        processed_rows=processed_rows,
        error_rows=error_rows,
        message=f"Import finished: {processed_rows} rows succeeded, {error_rows} rows failed.",
    )