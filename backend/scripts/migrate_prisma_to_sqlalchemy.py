"""
Migrate data from Prisma-created PostgreSQL tables to SQLAlchemy tables.

Reads from old tables (singular name, camelCase columns) and writes
to new tables (plural name, snake_case columns) in dependency order.

Usage:
    python scripts/migrate_prisma_to_sqlalchemy.py
"""
import asyncio
import logging
import sys
from textwrap import dedent

import asyncpg

logger = logging.getLogger(__name__)

DSN = "postgresql://postgres@localhost:5432/ecotrack"

# Map of (old_table, new_table) → column renames (old → new)
# NULL means the column is dropped in the new schema.
TABLES: list[tuple[str, str, dict[str, str | None]]] = [
    ("User", "users", {
        "id": "id", "email": "email", "password": "password",
        "name": "name", "phone": "phone", "address": "address",
        "role": "role", "isActive": "is_active",
        "emailVerified": "email_verified",
        "referralCode": "referral_code",
        "createdAt": "created_at", "updatedAt": "updated_at",
    }),
    ("Wallet", "wallets", {
        "id": "id", "userId": "user_id",
        "balance": "balance", "currency": "currency",
        "updatedAt": "updated_at",
    }),
    ("PickupRequest", "pickup_requests", {
        "id": "id", "userId": "user_id",
        "collectorId": "collector_id",
        "wasteType": "waste_type", "weightKg": "weight_kg",
        "address": "address", "latitude": "latitude",
        "longitude": "longitude", "scheduledFor": "scheduled_for",
        "status": "status", "estimatedPrice": "estimated_price",
        "actualPrice": "actual_price", "notes": "notes",
        "createdAt": "created_at", "updatedAt": "updated_at",
    }),
    ("Payment", "payments", {
        "id": "id", "userId": "user_id",
        "pickupId": "pickup_id",
        "amount": "amount", "currency": "currency",
        "status": "status", "method": "method",
        "transactionId": "transaction_id",
        "gatewayResponse": "gateway_response",
        "createdAt": "created_at",
    }),
    ("Notification", "notifications", {
        "id": "id", "userId": "user_id",
        "title": "title", "body": "body",
        "type": "type", "isRead": "is_read",
        "data": "data", "createdAt": "created_at",
    }),
    ("Earnings", "earnings", {
        "id": "id", "userId": "user_id",
        "amount": "amount", "currency": "currency",
        "source": "source", "description": "description",
        "date": "date",
    }),
    ("Feedback", "feedback", {
        "id": "id", "userId": "user_id",
        "collectorId": "collector_id",
        "rating": "rating", "comment": "comment",
        "createdAt": "created_at",
    }),
    ("RewardPoint", "reward_points", {
        "id": "id", "userId": "user_id",
        "points": "points", "type": "type",
        "source": "source", "description": "description",
        "createdAt": "created_at",
    }),
    ("Referral", "referrals", {
        "id": "id", "referrerId": "referrer_id",
        "referredId": "referred_id",
        "referralCode": "referral_code",
        "status": "status",
        "createdAt": "created_at",
        "completedAt": "completed_at",
    }),
    ("RewardTier", "reward_tiers", {
        "id": "id", "name": "name",
        "minPoints": "min_points",
        "maxPoints": "max_points",
        "cashbackPercent": "cashback_percent",
        "description": "description", "icon": "icon",
        "color": "color", "isActive": "is_active",
        "createdAt": "created_at",
    }),
    ("RewardRedemption", "reward_redemptions", {
        "id": "id", "userId": "user_id",
        "points": "points", "rewardType": "reward_type",
        "rewardValue": "reward_value",
        "status": "status",
        "createdAt": "created_at",
        "processedAt": "processed_at",
    }),
    ("LandingPageFeature", "landing_page_features", {
        "id": "id", "title": "title",
        "subtitle": "subtitle", "description": "description",
        "icon": "icon", "link": "link",
        "linkText": "link_text", "imageUrl": "image_url",
        "badge": "badge", "badgeColor": "badge_color",
        "displayOrder": "display_order",
        "targetAudience": "target_audience",
        "isActive": "is_active",
        "startDate": "start_date", "endDate": "end_date",
        "clickCount": "click_count", "viewCount": "view_count",
        "createdAt": "created_at", "updatedAt": "updated_at",
    }),
    ("ChatConversation", "chat_conversations", {
        "id": "id", "userId": "user_id",
        "sessionId": "session_id", "status": "status",
        "isResolved": "is_resolved",
        "rating": "rating", "feedback": "feedback",
        "createdAt": "created_at", "updatedAt": "updated_at",
    }),
    ("ChatMessage", "chat_messages", {
        "id": "id", "conversationId": "conversation_id",
        "sender": "sender", "content": "content",
        "metadata": "metadata",
        "isRead": "is_read", "createdAt": "created_at",
    }),
    ("Analytics", "analytics", {
        "id": "id", "date": "date",
        "totalPickups": "total_pickups",
        "completedPickups": "completed_pickups",
        "revenue": "revenue", "avgRating": "avg_rating",
        "activeUsers": "active_users",
        "activeCollectors": "active_collectors",
    }),
    ("SiteSettings", "site_settings", {
        "id": "id", "siteName": "site_name",
        "tagline": "tagline",
        "description": "description", "keywords": "keywords",
        "author": "author", "ogImage": "og_image",
        "favicon": "favicon", "logo": "logo",
        "logoAlt": "logo_alt",
        "contactEmail": "contact_email",
        "contactPhone": "contact_phone",
        "contactAddress": "contact_address",
        "socialFacebook": "social_facebook",
        "socialTwitter": "social_twitter",
        "socialInstagram": "social_instagram",
        "socialLinkedIn": "social_linkedin",
        "analyticsCode": "analytics_code",
        "enabled": "enabled", "updatedAt": "updated_at",
    }),
    ("CMSPage", "cms_pages", {
        "id": "id", "slug": "slug",
        "title": "title", "content": "content",
        "metaTitle": "meta_title",
        "metaDescription": "meta_description",
        "keywords": "keywords", "status": "status",
        "pageType": "page_type", "authorId": "author_id",
        "featuredImage": "featured_image",
        "createdAt": "created_at", "updatedAt": "updated_at",
        "publishedAt": "published_at",
    }),
    ("BlogPost", "blog_posts", {
        "id": "id", "slug": "slug",
        "title": "title", "excerpt": "excerpt",
        "content": "content", "coverImage": "cover_image",
        "authorId": "author_id",
        "authorName": "author_name",
        "category": "category", "tags": "tags",
        "status": "status", "featured": "featured",
        "views": "views",
        "createdAt": "created_at", "updatedAt": "updated_at",
        "publishedAt": "published_at",
    }),
]


def _quote_ident(name: str) -> str:
    """Quote a PostgreSQL identifier (column or table name)."""
    return f'"{name}"'


# Columns that look like FK refs (ending in "Id") but are actually text fields
_NON_UUID_ID_COLUMNS = {
    "transactionId",   # Payment - Paystack transaction ref like TXNxxx
    "sessionId",       # ChatConversation - session identifier string
    "referralCode",    # Referral - alphanumeric code
}


def _needs_uuid_cast(old_col: str, new_table: str) -> bool:
    """Return True if the column needs ::uuid cast (text → uuid)."""
    if old_col in _NON_UUID_ID_COLUMNS:
        return False
    if old_col == "id":
        return new_table != "site_settings"
    return old_col.endswith("Id")


def _build_insert_sql(
    old_table: str, new_table: str, column_map: dict[str, str | None]
) -> str:
    old_exprs: list[str] = []
    new_cols: list[str] = []
    for old_col, new_col in column_map.items():
        if new_col is not None:
            expr = _quote_ident(old_col)
            if _needs_uuid_cast(old_col, new_table):
                expr += "::uuid"
            old_exprs.append(expr)
            new_cols.append(_quote_ident(new_col))

    old_list = ", ".join(old_exprs)
    new_list = ", ".join(new_cols)
    return dedent(f"""\
        INSERT INTO {_quote_ident(new_table)} ({new_list})
        SELECT {old_list}
        FROM {_quote_ident(old_table)}
        ON CONFLICT DO NOTHING
    """)


async def migrate() -> int:
    conn = await asyncpg.connect(DSN)
    total = 0
    try:
        for old_table, new_table, column_map in TABLES:
            exists = await conn.fetchval(
                f"SELECT COUNT(*) FROM {_quote_ident(old_table)}"
            )
            if exists == 0:
                logger.info("  %s → %s: 0 rows (skip)", old_table, new_table)
                continue

            sql = _build_insert_sql(old_table, new_table, column_map)
            result = await conn.execute(sql)
            # asyncpg returns "INSERT 0 N" for INSERT
            count = int(result.split()[-1])
            total += count
            status = "OK" if count == exists else f"MISMATCH (src={exists}, dst={count})"
            logger.info("  %s → %s: %d rows %s", old_table, new_table, count, status)
    finally:
        await conn.close()
    return total


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        stream=sys.stderr,
    )
    logger.info("Migrating data from Prisma tables to SQLAlchemy tables...")
    total = await migrate()
    logger.info("Done. %d total rows migrated.", total)


if __name__ == "__main__":
    asyncio.run(main())
