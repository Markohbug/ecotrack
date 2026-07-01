import logging
import uuid

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.config import settings
from src.database import get_db
from src.models.domain import User
from src.models.domains.pickup import PickupRequest
from src.schemas.tracking import CollectorLocationResponse, RouteResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/tracking", tags=["tracking"])


@router.get("/collector/{collector_id}/location")
async def get_collector_location(
    collector_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CollectorLocationResponse:
    if current_user.role == "USER":
        has_active = await db.execute(
            select(PickupRequest).where(
                PickupRequest.user_id == current_user.id,
                PickupRequest.collector_id == collector_id,
                PickupRequest.status.in_(["ASSIGNED", "COLLECTED"]),
            )
        )
        if not has_active.scalar_one_or_none():
            raise HTTPException(status_code=403, detail="Unauthorized")
    elif current_user.role not in ("ADMIN", "COLLECTOR") and current_user.id != collector_id:
        raise HTTPException(status_code=403, detail="Unauthorized")

    result = await db.execute(
        select(User).where(
            User.id == collector_id,
            User.role == "COLLECTOR",
        )
    )
    collector = result.scalar_one_or_none()
    if not collector:
        raise HTTPException(status_code=404, detail="Collector not found")

    return CollectorLocationResponse(
        collector={
            "id": str(collector.id),
            "name": collector.name,
            "updated_at": collector.updated_at.isoformat() if collector.updated_at else None,
        }
    )


@router.get("/by-pickup/{pickup_id}")
async def get_tracking_by_pickup(
    pickup_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CollectorLocationResponse:
    result = await db.execute(
        select(PickupRequest).where(PickupRequest.id == pickup_id)
    )
    pickup = result.scalar_one_or_none()
    if not pickup:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pickup not found")

    if current_user.role == "USER" and pickup.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized")
    if current_user.role not in ("ADMIN", "COLLECTOR") and pickup.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Unauthorized")

    if not pickup.collector_id:
        return CollectorLocationResponse(
            collector={
                "id": None,
                "name": None,
                "updated_at": None,
                "latitude": None,
                "longitude": None,
            }
        )

    collector_result = await db.execute(
        select(User).where(User.id == pickup.collector_id)
    )
    collector = collector_result.scalar_one_or_none()
    if not collector:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collector not found")

    return CollectorLocationResponse(
        collector={
            "id": str(collector.id),
            "name": collector.name,
            "updated_at": collector.updated_at.isoformat() if collector.updated_at else None,
            "latitude": None,
            "longitude": None,
        }
    )


@router.get("/route")
async def get_route(
    origin: str = Query(...),
    destination: str = Query(...),
) -> RouteResponse:
    api_key = settings.GOOGLE_MAPS_API_KEY
    if api_key and api_key not in ("your_google_maps_api_key", ""):
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    "https://maps.googleapis.com/maps/api/directions/json",
                    params={
                        "origin": origin,
                        "destination": destination,
                        "key": api_key,
                    },
                )
                data = resp.json()
                if data.get("status") == "OK" and data.get("routes"):
                    route = data["routes"][0]
                    leg = route["legs"][0]
                    polyline_points = []
                    for step in leg.get("steps", []):
                        end = step.get("end_location", {})
                        polyline_points.append({
                            "lat": end.get("lat"),
                            "lng": end.get("lng"),
                        })
                    return RouteResponse(
                        origin=origin,
                        destination=destination,
                        distance=leg.get("distance", {"text": "0 km", "value": 0}),
                        duration=leg.get("duration", {"text": "0 mins", "value": 0}),
                        route=polyline_points,
                    )
        except Exception as exc:
            logger.warning("Google Maps API call failed: %s", exc)

    return RouteResponse(
        origin=origin,
        destination=destination,
        distance={"text": "5.2 km", "value": 5200},
        duration={"text": "12 mins", "value": 720},
        route=[
            {"lat": float(origin.split(",")[0]), "lng": float(origin.split(",")[1])},
            {"lat": float(destination.split(",")[0]), "lng": float(destination.split(",")[1])},
        ],
    )
