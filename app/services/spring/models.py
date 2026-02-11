
from sqlalchemy import Column, Integer, String, DateTime, Text
from app.services.spring.database import Base
from datetime import datetime, timezone

class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    user_input = Column(Text, nullable=False)
    bot_response = Column(Text, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
