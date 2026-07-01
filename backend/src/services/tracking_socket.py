import json
import logging

import jwt
import socketio
from sqlalchemy import select

from src.config import settings
from src.database import AsyncSessionLocal
from src.models.domain import User
from src.models.domains.pickup import PickupRequest

logger = logging.getLogger(__name__)


class TrackingNamespace(socketio.AsyncNamespace):
    def __init__(self, namespace: str = "/tracking"):
        super().__init__(namespace)
        self.collector_sockets: dict[str, str] = {}

    async def on_connect(self, sid, environ, auth=None):
        token = None
        if auth and "token" in auth:
            token = auth["token"]
        else:
            qs = environ.get("QUERY_STRING", "")
            params = dict(p.split("=") for p in qs.split("&") if "=" in p)
            token = params.get("token")

        if not token:
            raise socketio.exceptions.ConnectionRefusedError("Authentication required")

        try:
            payload = jwt.decode(
                token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
            )
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(User).where(User.id == payload["user_id"])
                )
                user = result.scalar_one_or_none()
                if not user:
                    raise socketio.exceptions.ConnectionRefusedError("User not found")
                self.save_session(sid, {"user_id": str(user.id), "role": user.role})
        except (jwt.ExpiredSignatureError, jwt.InvalidTokenError) as e:
            raise socketio.exceptions.ConnectionRefusedError(str(e))

    async def on_collector_connect(self, sid, data):
        collector_id = data.get("collector_id")
        session = await self.get_session(sid)
        if not collector_id or session.get("role") not in ("COLLECTOR", "ADMIN"):
            await self.emit("error", {"message": "Invalid collector ID"}, to=sid)
            return

        self.collector_sockets[collector_id] = sid
        await self.enter_room(sid, f"collector:{collector_id}")
        await self.emit("tracking:connected", {"collector_id": collector_id}, to=sid)

    async def on_collector_location_update(self, sid, data):
        session = await self.get_session(sid)
        collector_id = None
        for cid, csid in self.collector_sockets.items():
            if csid == sid:
                collector_id = cid
                break

        if not collector_id:
            await self.emit("error", {"message": "Collector not authenticated"}, to=sid)
            return

        location_data = {
            "collector_id": collector_id,
            "latitude": data.get("latitude"),
            "longitude": data.get("longitude"),
            "accuracy": data.get("accuracy"),
            "heading": data.get("heading"),
            "speed": data.get("speed"),
            "timestamp": __import__("datetime").datetime.utcnow().isoformat(),
        }

        await self.emit(
            "collector:location:update", location_data, room="admin:tracking"
        )

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(PickupRequest).where(
                    PickupRequest.collector_id == collector_id,
                    PickupRequest.status.in_(["ASSIGNED", "COLLECTED"]),
                )
            )
            active_pickups = result.scalars().all()
            for pickup in active_pickups:
                await self.emit(
                    "collector:location:update",
                    location_data,
                    room=f"pickup:{pickup.id}",
                )

        await self.emit("location:updated", {"success": True}, to=sid)

    async def on_user_start_tracking(self, sid, data):
        pickup_id = data.get("pickup_id")
        session = await self.get_session(sid)

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(PickupRequest).where(
                    PickupRequest.id == pickup_id,
                    PickupRequest.user_id == session["user_id"],
                )
            )
            pickup = result.scalar_one_or_none()
            if not pickup:
                await self.emit(
                    "error", {"message": "Unauthorized or pickup not found"}, to=sid
                )
                return

        await self.enter_room(sid, f"pickup:{pickup_id}")

        if pickup and pickup.collector_id and str(pickup.collector_id) in self.collector_sockets:
            await self.emit(
                "tracking:activated",
                {"pickup_id": pickup_id, "collector_id": str(pickup.collector_id)},
                to=sid,
            )

        await self.emit("tracking:started", {"pickup_id": pickup_id}, to=sid)

    async def on_admin_start_tracking(self, sid):
        session = await self.get_session(sid)
        if session.get("role") != "ADMIN":
            await self.emit("error", {"message": "Unauthorized"}, to=sid)
            return

        await self.enter_room(sid, "admin:tracking")
        await self.emit("admin:tracking:activated", to=sid)

    async def on_disconnect(self, sid):
        session = await self.get_session(sid)
        if session:
            user_id = session.get("user_id")
            for cid, csid in list(self.collector_sockets.items()):
                if csid == sid:
                    del self.collector_sockets[cid]
                    break


def create_socketio_server() -> socketio.AsyncServer:
    sio = socketio.AsyncServer(
        async_mode="sanic",
        cors_allowed_origins=settings.CORS_ORIGINS,
        async_handlers=True,
    )
    sio.register_namespace(TrackingNamespace())
    return sio
