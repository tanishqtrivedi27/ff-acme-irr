import os
import tempfile
import uuid
from typing import Dict

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile, status

from src.core.job_cache import job_cache
from src.core.parser import process_products_csv

router = APIRouter(prefix="/api/v1/import", tags=["upload"])


@router.post("/products", status_code=status.HTTP_202_ACCEPTED)
async def import_products(
    file: UploadFile,
    background_tasks: BackgroundTasks,
) -> Dict[str, str]:
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only CSV files are allowed")

    job_id = str(uuid.uuid4())
    job_cache.init(job_id)

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as temp_file:
            temp_path = temp_file.name
            total_written = 0

            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break

                temp_file.write(chunk)
                total_written += len(chunk)

        if total_written == 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty")

        background_tasks.add_task(process_products_csv, job_id, temp_path)
    except Exception:
        if temp_path:
            try:
                os.remove(temp_path)
            except OSError:
                pass
        raise

    return {
        "job_id": job_id,
        "status_url": f"/api/v1/import/status/{job_id}",
    }


@router.get("/status/{job_id}")
async def get_import_status(job_id: str) -> Dict[str, object]:
    job = job_cache.get(job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    total = job.get("total_rows", 0)
    processed = job.get("processed_rows", 0)
    errors = job.get("error_rows", 0)
    completed = processed + errors
    percentage = round((completed / total) * 100, 2) if total else 0.0

    return {
        "job_id": job_id,
        "status": job.get("status"),
        "total_rows": total,
        "processed_rows": processed,
        "error_rows": errors,
        "percentage": percentage,
        "message": job.get("message", ""),
    }
