"""Incident file analysis endpoints.

The validation and metrics come from the shared ``incident_analyzer``
package, the same code that ``scripts/analyze.py`` uses.
"""

from __future__ import annotations

from threading import Lock

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import Response

from incident_analyzer import AnalysisResult, IncidentFileError, analyze_bytes, results_csv
from auth.dependencies import get_current_user  # every route in this module needs a valid token


router = APIRouter(prefix="/api/incidents", dependencies=[Depends(get_current_user)], tags=["incidents"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB
CSV_CONTENT_TYPES = {
    "text/csv",
    "application/csv",
    "application/vnd.ms-excel",
    "text/plain",
    "application/octet-stream",
}

# Last analysis, kept in memory for the export endpoint.
_last_result: AnalysisResult | None = None
_lock = Lock()


def _store(result: AnalysisResult) -> None:
    global _last_result
    with _lock:
        _last_result = result


def get_last_result() -> AnalysisResult | None:
    with _lock:
        return _last_result


def reset_last_result() -> None:
    _store(None)  # type: ignore[arg-type]


@router.post("/analyze", summary="Analyse an incidents CSV")
async def analyze(file: UploadFile = File(..., description="Nexova ticket export (CSV)")) -> dict:
    name = file.filename or "upload.csv"
    if not name.lower().endswith(".csv"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            detail="Only .csv files are accepted.")
    if file.content_type and file.content_type not in CSV_CONTENT_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            detail=f"Unsupported content type '{file.content_type}'. Upload a CSV file.")

    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE,
                            detail="The file is larger than 20 MB.")
    if not data.strip():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="The file is empty.")

    try:
        result = analyze_bytes(data, name)
    except IncidentFileError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    _store(result)
    return result.to_dict()


@router.get("/results/export", summary="Download the last analysis as CSV")
def export_results() -> Response:
    result = get_last_result()
    if result is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            detail="No analysis yet. Upload a file to /api/incidents/analyze first.")
    return Response(
        content=results_csv(result),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="results.csv"'},
    )
