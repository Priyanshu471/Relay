"""Pydantic schemas for request/response validation."""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum


class SessionStatus(str, Enum):
    """Enum for session status."""
    IDLE = "IDLE"
    PLANNING = "PLANNING"
    CODING = "CODING"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"  # For kill switch


# User Schemas
class UserRegister(BaseModel):
    """Schema for user registration."""
    telegram_id: str = Field(..., description="Telegram user ID")
    github_pat: Optional[str] = Field(None, description="GitHub Personal Access Token")
    gemini_key: Optional[str] = Field(None, description="Gemini API Key")


class UserResponse(BaseModel):
    """Schema for user response."""
    id: int
    telegram_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    """Schema for updating user API keys."""
    github_pat: Optional[str] = None
    gemini_key: Optional[str] = None


# Session Schemas
class SessionStart(BaseModel):
    """Schema for starting a new session."""
    user_id: int = Field(..., description="User ID")
    repo_url: Optional[str] = Field(None, description="Repository URL to work on")


class SessionResponse(BaseModel):
    """Schema for session response."""
    id: str
    user_id: int
    repo_url: Optional[str]
    status: SessionStatus
    e2b_sandbox_id: Optional[str]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class SessionUpdate(BaseModel):
    """Schema for updating a session."""
    status: Optional[SessionStatus] = None
    e2b_sandbox_id: Optional[str] = None
    repo_url: Optional[str] = None


# Context File Schemas
class ContextFileAdd(BaseModel):
    """Schema for adding a context file."""
    session_id: str = Field(..., description="Session ID")
    file_path: str = Field(..., description="File path to add to context")


class ContextFileResponse(BaseModel):
    """Schema for context file response."""
    id: int
    session_id: str
    file_path: str
    added_at: datetime

    class Config:
        from_attributes = True


# Telegram Webhook Schemas
class TelegramUser(BaseModel):
    """Schema for Telegram user."""
    id: int
    is_bot: bool
    first_name: str
    last_name: Optional[str] = None
    username: Optional[str] = None


class TelegramChat(BaseModel):
    """Schema for Telegram chat."""
    id: int
    type: str
    title: Optional[str] = None
    username: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None


class TelegramMessage(BaseModel):
    """Schema for Telegram message."""
    message_id: int
    from_user: Optional[TelegramUser] = Field(None, alias="from")
    chat: TelegramChat
    date: int
    text: Optional[str] = None


class WebhookPayload(BaseModel):
    """Schema for Telegram webhook payload."""
    update_id: int
    message: Optional[TelegramMessage] = None


# Agent Command Schemas
class AgentCommand(BaseModel):
    """Schema for agent commands."""
    command: str = Field(..., description="Command to execute (e.g., 'start', 'pause', 'resume', 'stop')")
    parameters: Optional[dict] = Field(None, description="Additional parameters for the command")
