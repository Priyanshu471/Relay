"""SQLAlchemy database models."""
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Enum as SQLEnum, LargeBinary
from sqlalchemy.orm import relationship
from datetime import datetime
import enum
import uuid

from database import Base


class SessionStatus(str, enum.Enum):
    """Enum for active session status."""
    IDLE = "IDLE"
    PLANNING = "PLANNING"
    CODING = "CODING"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"  # For kill switch


class User(Base):
    """User model for storing Telegram user information and API keys."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(String, unique=True, nullable=False, index=True)
    github_pat = Column(LargeBinary, nullable=True)  # Encrypted GitHub Personal Access Token
    gemini_key = Column(LargeBinary, nullable=True)  # Encrypted Gemini API Key
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    sessions = relationship("ActiveSession", back_populates="user", cascade="all, delete-orphan")


class ActiveSession(Base):
    """Active session model for tracking coding agent sessions."""
    __tablename__ = "active_sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    repo_url = Column(String, nullable=True)
    status = Column(SQLEnum(SessionStatus), default=SessionStatus.IDLE, nullable=False)
    e2b_sandbox_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="sessions")
    context_files = relationship("ContextFile", back_populates="session", cascade="all, delete-orphan")


class ContextFile(Base):
    """Context file model for tracking files associated with a session."""
    __tablename__ = "context_files"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String, ForeignKey("active_sessions.id"), nullable=False)
    file_path = Column(String, nullable=False)
    added_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    session = relationship("ActiveSession", back_populates="context_files")
