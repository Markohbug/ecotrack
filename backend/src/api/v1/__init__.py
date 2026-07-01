from fastapi import APIRouter

from src.api.v1.endpoints.auth import router as auth_router
from src.api.v1.endpoints.pickups import router as pickups_router
from src.api.v1.endpoints.payments import router as payments_router
from src.api.v1.endpoints.tracking import router as tracking_router
from src.api.v1.endpoints.notifications import router as notifications_router
from src.api.v1.endpoints.rewards import router as rewards_router
from src.api.v1.endpoints.features import router as features_router
from src.api.v1.endpoints.cms import router as cms_router
from src.api.v1.endpoints.settings import router as settings_router
from src.api.v1.endpoints.chatbot import router as chatbot_router
from src.api.v1.endpoints.admin import router as admin_router
from src.api.v1.endpoints.collector import router as collector_router
from src.api.v1.endpoints.public import router as public_router
from src.api.v1.endpoints.newsletter import router as newsletter_router
from src.api.v1.endpoints.uploads import router as uploads_router
from src.api.v1.reports import router as reports_router

api_v1_router = APIRouter()

api_v1_router.include_router(auth_router)
api_v1_router.include_router(pickups_router)
api_v1_router.include_router(payments_router)
api_v1_router.include_router(tracking_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(rewards_router)
api_v1_router.include_router(features_router)
api_v1_router.include_router(cms_router)
api_v1_router.include_router(settings_router)
api_v1_router.include_router(chatbot_router)
api_v1_router.include_router(admin_router)
api_v1_router.include_router(collector_router)
api_v1_router.include_router(public_router)
api_v1_router.include_router(newsletter_router)
api_v1_router.include_router(uploads_router)
api_v1_router.include_router(reports_router)
