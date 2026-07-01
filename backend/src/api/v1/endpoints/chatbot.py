import json
import re
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import get_current_user
from src.database import get_db
from src.models.domain import User
from src.models.domains.chat import ChatConversation, ChatMessage
from src.models.domains.content import CMSPage
from src.schemas.chatbot import (
    ConversationHistoryResponse,
    MessageResponse,
    RateConversationRequest,
    SendMessageRequest,
    SendMessageResponse,
    StartConversationRequest,
    StartConversationResponse,
    UserConversationsResponse,
    WaitingConversationsResponse,
)

router = APIRouter(prefix="/chatbot", tags=["chatbot"])

AI_RESPONSES: dict[str, list[dict]] = {
    "greeting": [
        {
            "keywords": ["hello", "hi", "hey", "good morning", "good afternoon", "good evening"],
            "response": "Hello! Welcome to EcoTrack. I'm your waste management assistant. How can I help you today?",
            "follow_up": "I can help you with scheduling pickups, tracking orders, payment issues, or general questions about our services.",
        }
    ],
    "faq": [
        {
            "keywords": ["faq", "question", "help", "how", "what", "why", "when", "where"],
            "response": "I found some helpful information for you:",
            "follow_up": "",
        }
    ],
    "pricing": [
        {
            "keywords": ["price", "cost", "charge", "fee", "how much", "rates", "\u20a6", "naira"],
            "response": "Our pricing is flexible based on waste type and volume:",
            "follow_up": "\u2022 Household pickup: \u20a61,000 - \u20a62,000\n\u2022 Bulk waste: \u20a63,000 - \u20a610,000\n\u2022 Business subscriptions start from \u20a610,000/month\n\nWould you like a custom quote for your needs?",
        }
    ],
    "schedule": [
        {
            "keywords": ["schedule", "pickup", "book", "appointment", "when", "time", "date"],
            "response": "Scheduling a pickup is easy! You can:",
            "follow_up": "1. Go to your dashboard\n2. Click \"Schedule Pickup\"\n3. Select waste type, weight, and preferred date/time\n4. Confirm and pay\n\nOur collectors will arrive during your scheduled slot.",
        }
    ],
    "tracking": [
        {
            "keywords": ["track", "where", "location", "driver", "collector", "status"],
            "response": "You can track your collector in real-time!",
            "follow_up": "Once a collector is assigned, go to \"Track Collector\" in your dashboard to see their live location on the map.\n\nYou'll also receive notifications when they're on their way.",
        }
    ],
    "payment": [
        {
            "keywords": ["pay", "payment", "card", "transfer", "wallet", "ussd", "failed", "money"],
            "response": "We offer multiple payment options:",
            "follow_up": "\u2022 Card (Visa, Mastercard)\n\u2022 Bank Transfer\n\u2022 EcoTrack Wallet\n\u2022 USSD\n\nAll payments are secure. If you have issues, I can help you resolve them.",
        }
    ],
    "wasteTypes": [
        {
            "keywords": ["waste", "type", "plastic", "organic", "paper", "metal", "glass", "electronic", "hazardous", "mixed", "bulky"],
            "response": "We handle various waste types:",
            "follow_up": "\u2022 ORGANIC - Food waste, garden waste\n\u2022 PLASTIC - Bottles, containers\n\u2022 PAPER - Cardboard, newspapers\n\u2022 METAL - Cans, scrap metal\n\u2022 GLASS - Bottles, jars\n\u2022 ELECTRONIC - E-waste\n\u2022 HAZARDOUS - Batteries, chemicals\n\u2022 MIXED - General waste\n\u2022 BULKY - Furniture, appliances",
        }
    ],
    "referral": [
        {
            "keywords": ["refer", "invite", "friend", "share", "bonus", "earn"],
            "response": "Love that you want to spread the word!",
            "follow_up": "Share your referral code with friends and earn:\n\u2022 500 points when they sign up\n\u2022 200 bonus points for you\n\nGo to \"Rewards\" > \"Refer & Earn\" to get your code.",
        }
    ],
    "rewards": [
        {
            "keywords": ["reward", "points", "cashback", "redeem", "airtime", "discount"],
            "response": "Our rewards program is great!",
            "follow_up": "\u2022 Earn points for every pickup\n\u2022 Get cashback based on your tier\n\u2022 Redeem for airtime, wallet credit, or discounts\n\nCheck your points balance in the Rewards section.",
        }
    ],
    "complaint": [
        {
            "keywords": ["complaint", "problem", "issue", "wrong", "bad", "missed", "late", "cancel"],
            "response": "I'm sorry to hear about your experience. Let me help resolve this.",
            "follow_up": "Please provide more details:\n\u2022 What went wrong?\n\u2022 When did it happen?\n\u2022 Your pickup ID if applicable\n\nI'll escalate this to our support team if needed.",
        }
    ],
    "hours": [
        {
            "keywords": ["hour", "time", "open", "close", "available", "service"],
            "response": "Our service hours are:",
            "follow_up": "\u2022 Pickup scheduling: 24/7 app access\n\u2022 Live support: 6 AM - 10 PM daily\n\u2022 Collector service: 7 AM - 7 PM\n\nEmergency pickups can be arranged for urgent situations.",
        }
    ],
}


def _get_contextual_suggestions(history_length: int, last_messages: list[str] | None = None) -> list[str]:
    suggestions = []
    if history_length == 0:
        suggestions.extend(["How do I schedule a pickup?", "What are your prices?", "How does tracking work?"])
    else:
        has_pricing = any("price" in (m or "").lower() for m in (last_messages or []))
        has_schedule = any("schedule" in (m or "").lower() for m in (last_messages or []))
        if not has_pricing:
            suggestions.append("View pricing")
        if not has_schedule:
            suggestions.append("Book a pickup")
        suggestions.append("Contact human agent")
    return suggestions


async def _find_faq_response(lower_message: str, db: AsyncSession) -> dict:
    try:
        result = await db.execute(
            select(CMSPage).where(
                CMSPage.page_type == "FAQ",
                CMSPage.status == "PUBLISHED",
            )
        )
        faq_pages = result.scalars().all()

        for faq in faq_pages:
            faq_content = f"{faq.title} {faq.content}".lower()
            search_terms = [t for t in lower_message.split(" ") if len(t) > 3]
            matched = [t for t in search_terms if t in faq_content]
            if len(matched) >= 1:
                clean = re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', ' ', faq.content)).strip()
                relevant = clean[:500] + ("..." if len(clean) > 500 else "")
                return {
                    "response": f'Based on our FAQ: "{faq.title}"',
                    "follow_up": relevant[:300],
                }
    except Exception:
        pass

    for _category, responses in AI_RESPONSES.items():
        if _category == "faq":
            continue
        for item in responses:
            for keyword in item["keywords"]:
                if keyword in lower_message:
                    return {"response": item["response"], "follow_up": item.get("follow_up", "")}

    return {
        "response": "Thanks for your message! I'm here to help with EcoTrack services.",
        "follow_up": "I can assist with:\n\u2022 Scheduling pickups\n\u2022 Tracking collectors\n\u2022 Payment issues\n\u2022 Pricing information\n\u2022 Rewards & referrals\n\nCould you please rephrase your question?",
    }


@router.post("/start")
async def start_conversation(
    payload: StartConversationRequest,
    db: AsyncSession = Depends(get_db),
) -> StartConversationResponse:
    session_id = secrets.token_hex(16)
    conversation = ChatConversation(
        user_id=uuid.UUID(payload.user_id) if payload.user_id else None,
        session_id=session_id,
        status="ACTIVE",
    )
    db.add(conversation)
    await db.flush()

    welcome_msg = ChatMessage(
        conversation_id=conversation.id,
        sender="BOT",
        content="Hello! Welcome to EcoTrack Support. I'm here to help you with all your waste management questions. How can I assist you today?",
        metadata=json.dumps({"suggestions": _get_contextual_suggestions(0)}),
    )
    db.add(welcome_msg)
    await db.flush()

    return StartConversationResponse(
        session_id=session_id,
        conversation_id=str(conversation.id),
        message="Hello! Welcome to EcoTrack Support. I'm your AI assistant and I'm here to help!",
    )


@router.post("/message")
async def send_message(
    payload: SendMessageRequest,
    db: AsyncSession = Depends(get_db),
) -> SendMessageResponse:
    conversation = None
    if payload.session_id:
        result = await db.execute(
            select(ChatConversation)
            .where(ChatConversation.session_id == payload.session_id)
        )
        conversation = result.scalar_one_or_none()

    if not conversation:
        conversation = ChatConversation(
            user_id=uuid.UUID(payload.user_id) if payload.user_id else None,
            session_id=payload.session_id or secrets.token_hex(16),
            status="ACTIVE",
        )
        db.add(conversation)
        await db.flush()

    user_msg = ChatMessage(
        conversation_id=conversation.id,
        sender="USER",
        content=payload.message,
    )
    db.add(user_msg)
    await db.flush()

    ai_response = await _find_faq_response(payload.message.lower(), db)

    bot_content = ai_response["response"]
    if ai_response.get("follow_up"):
        bot_content = f"{ai_response['response']}\n\n{ai_response['follow_up']}"

    bot_msg = ChatMessage(
        conversation_id=conversation.id,
        sender="BOT",
        content=bot_content,
        metadata=json.dumps({"suggestions": _get_contextual_suggestions(1, [payload.message])}),
    )
    db.add(bot_msg)

    needs_escalation = any(
        phrase in payload.message.lower()
        for phrase in ["speak to human", "real agent", "complaint"]
    )

    if needs_escalation:
        conversation.status = "WAITING"
        db.add(conversation)

        escalation_msg = ChatMessage(
            conversation_id=conversation.id,
            sender="BOT",
            content="I'm connecting you with a human agent. Please hold on...",
        )
        db.add(escalation_msg)
        await db.flush()

        return SendMessageResponse(
            user_message={
                "id": str(user_msg.id),
                "content": user_msg.content,
                "sender": "USER",
                "created_at": user_msg.created_at.isoformat() if user_msg.created_at else None,
            },
            bot_message={
                "id": str(escalation_msg.id),
                "content": escalation_msg.content,
                "sender": "BOT",
                "created_at": escalation_msg.created_at.isoformat() if escalation_msg.created_at else None,
            },
            session_id=conversation.session_id,
            conversation_id=str(conversation.id),
        )

    await db.flush()

    return SendMessageResponse(
        user_message={
            "id": str(user_msg.id),
            "content": user_msg.content,
            "sender": "USER",
            "created_at": user_msg.created_at.isoformat() if user_msg.created_at else None,
        },
        bot_message={
            "id": str(bot_msg.id),
            "content": bot_msg.content,
            "sender": "BOT",
            "created_at": bot_msg.created_at.isoformat() if bot_msg.created_at else None,
                "metadata": bot_msg.meta_data,
        },
        session_id=conversation.session_id,
        conversation_id=str(conversation.id),
    )


@router.get("/conversation/{session_id}")
async def get_conversation_history(
    session_id: str,
    db: AsyncSession = Depends(get_db),
) -> ConversationHistoryResponse:
    result = await db.execute(
        select(ChatConversation).where(ChatConversation.session_id == session_id)
    )
    conversation = result.scalar_one_or_none()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    msgs_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation.id)
        .order_by(ChatMessage.created_at.asc())
    )
    messages = msgs_result.scalars().all()

    return ConversationHistoryResponse(
        conversation_id=str(conversation.id),
        session_id=conversation.session_id,
        status=conversation.status,
        messages=[
            {
                "id": str(m.id),
                "content": m.content,
                "sender": m.sender,
                "metadata": m.meta_data,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in messages
        ],
    )


@router.get("/conversations")
async def get_user_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserConversationsResponse:
    result = await db.execute(
        select(ChatConversation)
        .where(ChatConversation.user_id == current_user.id)
        .order_by(ChatConversation.updated_at.desc())
    )
    conversations = result.scalars().all()

    response_data = []
    for c in conversations:
        last_msg = await db.execute(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == c.id)
            .order_by(ChatMessage.created_at.desc())
            .limit(1)
        )
        msg = last_msg.scalar_one_or_none()
        response_data.append({
            "id": str(c.id),
            "session_id": c.session_id,
            "status": c.status,
            "rating": c.rating,
            "last_message": msg.content if msg else "",
            "last_message_time": msg.created_at.isoformat() if msg and msg.created_at else (c.created_at.isoformat() if c.created_at else None),
            "created_at": c.created_at.isoformat() if c.created_at else None,
        })

    return UserConversationsResponse(conversations=response_data)


@router.post("/rate")
async def rate_conversation(
    payload: RateConversationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    result = await db.execute(
        select(ChatConversation).where(ChatConversation.id == uuid.UUID(payload.conversation_id))
    )
    conversation = result.scalar_one_or_none()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    conversation.rating = payload.rating
    conversation.feedback = payload.feedback
    conversation.is_resolved = True
    conversation.status = "RESOLVED"
    db.add(conversation)
    await db.flush()

    return MessageResponse(message="Thank you for your feedback!")


@router.get("/waiting")
async def get_waiting_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WaitingConversationsResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = await db.execute(
        select(ChatConversation)
        .where(ChatConversation.status == "WAITING")
        .order_by(ChatConversation.created_at.asc())
    )
    conversations = result.scalars().all()

    response_data = []
    for c in conversations:
        msgs_result = await db.execute(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == c.id)
            .order_by(ChatMessage.created_at.asc())
        )
        msgs = msgs_result.scalars().all()
        response_data.append({
            "id": str(c.id),
            "session_id": c.session_id,
            "user_id": str(c.user_id) if c.user_id else None,
            "message_count": len(msgs),
            "messages": [
                {
                    "id": str(m.id),
                    "content": m.content,
                    "sender": m.sender,
                    "created_at": m.created_at.isoformat() if m.created_at else None,
                }
                for m in msgs
            ],
            "waiting_since": c.created_at.isoformat() if c.created_at else None,
        })

    return WaitingConversationsResponse(
        count=len(response_data),
        conversations=response_data,
    )


@router.patch("/{conversation_id}/assign")
async def assign_agent(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    result = await db.execute(
        select(ChatConversation).where(ChatConversation.id == conversation_id)
    )
    conversation = result.scalar_one_or_none()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    conversation.status = "ASSIGNED"
    db.add(conversation)

    assign_msg = ChatMessage(
        conversation_id=conversation.id,
        sender="BOT",
        content="A support agent has joined the conversation. How can we help you?",
    )
    db.add(assign_msg)
    await db.flush()

    return MessageResponse(message="Conversation assigned successfully")
