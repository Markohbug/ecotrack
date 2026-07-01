from pydantic import BaseModel, Field


class StartConversationRequest(BaseModel):
    user_id: str | None = None


class SendMessageRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(..., min_length=1, max_length=1000)
    user_id: str | None = None


class RateConversationRequest(BaseModel):
    conversation_id: str
    rating: int = Field(..., ge=1, le=5)
    feedback: str | None = Field(None, max_length=500)


class StartConversationResponse(BaseModel):
    session_id: str
    conversation_id: str
    message: str


class SendMessageResponse(BaseModel):
    user_message: dict
    bot_message: dict
    session_id: str
    conversation_id: str


class ConversationHistoryResponse(BaseModel):
    conversation_id: str
    session_id: str
    status: str
    messages: list[dict]


class UserConversationsResponse(BaseModel):
    conversations: list[dict]


class WaitingConversationsResponse(BaseModel):
    count: int
    conversations: list[dict]


class MessageResponse(BaseModel):
    message: str
