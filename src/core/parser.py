import csv
import os
from typing import Dict, List, Optional

from pydantic import ValidationError

from src.core.job_cache import job_cache
from src.core.session import async_session_maker
from src.dao.repository import ProductRepository
from src.dto.schemas import ProductCreate


BATCH_SIZE = 100
REQUIRED_COLUMNS = {"name", "sku"}


def validate_csv_structure(reader: csv.DictReader) -> tuple[bool, str]:
    """Validate CSV file structure."""
    headers = reader.fieldnames

    if headers is None:
        return False, "No headers found in CSV file"

    if not REQUIRED_COLUMNS.issubset(set(headers)):
        missing = REQUIRED_COLUMNS - set(headers)
        return False, f"Missing required columns: {', '.join(sorted(missing))}"

    return True, ""


def _row_has_values(row: Dict[str, Optional[str]]) -> bool:
    return any((value or "").strip() for value in row.values())


def _count_rows(reader: csv.DictReader) -> int:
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


async def process_products_csv(job_id: str, file_path: str) -> None:
    job_cache.update(job_id, status="processing", message="Validating CSV")

    try:
        with open(file_path, "r", encoding="utf-8-sig", newline="") as file_obj:
            reader = csv.DictReader(file_obj)
            is_valid, validation_error = validate_csv_structure(reader)
            if not is_valid:
                job_cache.update(job_id, status="failed", message=validation_error or "Invalid CSV structure.")
                return

            total_rows = _count_rows(reader)
    except UnicodeDecodeError:
        job_cache.update(job_id, status="failed", message="Unable to decode file. Use UTF-8 encoding.")
        return
    except Exception as exc:  # noqa: BLE001
        job_cache.update(job_id, status="failed", message=f"Error reading file: {exc}")
        return

    job_cache.update(job_id, total_rows=total_rows)

    if total_rows == 0:
        job_cache.update(job_id, status="completed", message="No rows to process.")
        return

    batch: List[ProductCreate] = []
    processed_rows = 0
    error_rows = 0

    try:
        async with async_session_maker() as session:
            repo = ProductRepository(session)

            with open(file_path, "r", encoding="utf-8-sig", newline="") as file_obj:
                reader = csv.DictReader(file_obj)
                _ = reader.fieldnames  # Ensure headers are consumed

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

    except UnicodeDecodeError:
        job_cache.update(job_id, status="failed", message="Unable to decode file. Use UTF-8 encoding.")
        return
    except Exception as exc:  # noqa: BLE001
        job_cache.update(job_id, status="failed", message=f"Import failed: {exc}")
        return
    finally:
        try:
            os.remove(file_path)
        except FileNotFoundError:
            pass

    job_cache.update(
        job_id,
        status="completed",
        processed_rows=processed_rows,
        error_rows=error_rows,
        message=f"Import finished: {processed_rows} rows succeeded, {error_rows} rows failed.",
    )