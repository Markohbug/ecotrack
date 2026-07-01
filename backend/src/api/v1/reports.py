import json
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from geoalchemy2 import WKTElement
from sqlalchemy import func as f
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_optional_user
from src.database import get_db
from src.models.domain import User, WasteReport
from src.schemas.report import HotspotCluster, WasteReportCreate, WasteReportResponse

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/{report_id}")
async def get_report(
    report_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> WasteReportResponse:
    stmt = select(
        WasteReport,
        f.ST_X(WasteReport.location).label("longitude"),
        f.ST_Y(WasteReport.location).label("latitude"),
    ).where(WasteReport.id == report_id)
    row = (await db.execute(stmt)).one_or_none()
    if not row:
        from fastapi import HTTPException, status
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

    report: WasteReport = row[0]
    lng: float = row.longitude
    lat: float = row.latitude

    return WasteReportResponse(
        id=str(report.id),
        ai_validation_status=report.ai_validation_status,
        waste_type=report.waste_type,
        weight_kg=report.weight_kg,
        address=report.address,
        latitude=lat,
        longitude=lng,
        image_urls=report.image_urls or [],
        ai_confidence_score=report.ai_confidence_score,
        created_at=report.created_at,
    )


# ---------------------------------------------------------------------------
# Background task — simulated AI fraud-prevention check
# ---------------------------------------------------------------------------
async def _run_ai_fraud_check(report_id: uuid.UUID) -> None:
    """Out-of-band AI validation stub.  Runs after the response is sent."""
    from src.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(WasteReport).where(WasteReport.id == report_id)
        )
        report = result.scalar_one_or_none()
        if report is None:
            return

        confidence = 0.95
        status = "VERIFIED"

        if report.image_urls:
            passed = _check_image_metadata(report.image_urls)
            if not passed:
                status = "FRAUDULENT"
                confidence = 0.12

        report.ai_validation_status = status
        report.ai_confidence_score = confidence
        report.ai_analysis_result = {
            "checks": ["image_exif_correlation", "gps_proximity_check"],
            "passed": status == "VERIFIED",
        }
        db.add(report)
        await db.commit()


def _check_image_metadata(image_urls: list[str]) -> bool:
    """Stub: in production this would inspect EXIF GPS tags."""
    return len(image_urls) <= 5  # arbitrary threshold for demo


# ---------------------------------------------------------------------------
# POST /api/v1/reports
# ---------------------------------------------------------------------------
@router.post("", status_code=202)
async def create_report(
    payload: WasteReportCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
) -> WasteReportResponse:
    report = WasteReport(
        user_id=current_user.id if current_user else None,
        location=WKTElement(
            f"POINT({payload.longitude} {payload.latitude})", srid=4326
        ),
        address=payload.address,
        waste_type=payload.waste_type,
        weight_kg=payload.weight_kg,
        image_urls=payload.image_urls,
    )
    db.add(report)
    await db.flush()
    await db.refresh(report)

    background_tasks.add_task(_run_ai_fraud_check, report.id)

    return WasteReportResponse(
        id=str(report.id),
        ai_validation_status=report.ai_validation_status,
        waste_type=report.waste_type,
        weight_kg=report.weight_kg,
        address=report.address,
        latitude=payload.latitude,
        longitude=payload.longitude,
        image_urls=report.image_urls or [],
        ai_confidence_score=report.ai_confidence_score,
        created_at=report.created_at,
    )


# ---------------------------------------------------------------------------
# GET /api/v1/reports/hotspots
# ---------------------------------------------------------------------------
@router.get("/hotspots")
async def get_hotspots(
    eps: float = Query(0.001, description="DBSCAN distance threshold (degrees)"),
    min_points: int = Query(2, description="Minimum points per cluster"),
    db: AsyncSession = Depends(get_db),
) -> list[HotspotCluster]:
    cluster_id_col = f.ST_ClusterDBSCAN(
        WasteReport.location, eps, min_points
    ).over()

    subq = (
        select(
            WasteReport.location,
            cluster_id_col.label("cluster_id"),
            WasteReport.waste_type,
        )
        .where(WasteReport.ai_validation_status == "VERIFIED")
        .subquery()
    )

    stmt = (
        select(
            f.ST_AsGeoJSON(f.ST_Union(subq.c.location)).label("geometry"),
            f.count().label("report_count"),
            f.array_agg(f.distinct(subq.c.waste_type)).label("waste_types"),
        )
        .where(subq.c.cluster_id.isnot(None))
        .group_by(subq.c.cluster_id)
        .order_by(f.count().desc())
    )

    rows = await db.execute(stmt)
    clusters = []
    for row in rows:
        clusters.append(
            HotspotCluster(
                cluster_geometry=json.loads(row.geometry),
                report_count=row.report_count,
                waste_types=list(row.waste_types) if row.waste_types else [],
            )
        )

    return clusters
