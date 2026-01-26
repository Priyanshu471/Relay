"""Session router for managing coding agent sessions."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from database import get_db
from models import ActiveSession, User, ContextFile
from schemas import (
    SessionStart,
    SessionResponse,
    SessionUpdate,
    ContextFileAdd,
    ContextFileResponse
)

router = APIRouter(prefix="/session", tags=["Sessions"])


@router.post("/start", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def start_session(session_data: SessionStart, db: Session = Depends(get_db)):
    """Start a new coding agent session."""
    # Verify user exists
    user = db.query(User).filter(User.id == session_data.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Create new session
    new_session = ActiveSession(
        user_id=session_data.user_id,
        repo_url=session_data.repo_url
    )
    
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    
    return new_session


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(session_id: str, db: Session = Depends(get_db)):
    """Get session details by ID."""
    session = db.query(ActiveSession).filter(ActiveSession.id == session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    return session


@router.get("/user/{user_id}", response_model=List[SessionResponse])
async def get_user_sessions(user_id: int, db: Session = Depends(get_db)):
    """Get all sessions for a user."""
    sessions = db.query(ActiveSession).filter(ActiveSession.user_id == user_id).all()
    return sessions


@router.put("/{session_id}", response_model=SessionResponse)
async def update_session(
    session_id: str,
    session_update: SessionUpdate,
    db: Session = Depends(get_db)
):
    """Update session status or details."""
    session = db.query(ActiveSession).filter(ActiveSession.id == session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    # Update fields if provided
    if session_update.status is not None:
        session.status = session_update.status
    if session_update.e2b_sandbox_id is not None:
        session.e2b_sandbox_id = session_update.e2b_sandbox_id
    if session_update.repo_url is not None:
        session.repo_url = session_update.repo_url
    
    db.commit()
    db.refresh(session)
    
    return session


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def stop_session(session_id: str, db: Session = Depends(get_db)):
    """Stop and delete a session."""
    session = db.query(ActiveSession).filter(ActiveSession.id == session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    # TODO: Clean up E2B sandbox if exists
    
    db.delete(session)
    db.commit()
    
    return None


# Context file endpoints
@router.post("/context/add", response_model=ContextFileResponse, status_code=status.HTTP_201_CREATED)
async def add_context_file(context_data: ContextFileAdd, db: Session = Depends(get_db)):
    """Add a file to session context."""
    # Verify session exists
    session = db.query(ActiveSession).filter(ActiveSession.id == context_data.session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    # Create context file
    context_file = ContextFile(
        session_id=context_data.session_id,
        file_path=context_data.file_path
    )
    
    db.add(context_file)
    db.commit()
    db.refresh(context_file)
    
    return context_file


@router.get("/context/{session_id}", response_model=List[ContextFileResponse])
async def get_context_files(session_id: str, db: Session = Depends(get_db)):
    """Get all context files for a session."""
    files = db.query(ContextFile).filter(ContextFile.session_id == session_id).all()
    return files


@router.delete("/context/{context_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_context_file(context_id: int, db: Session = Depends(get_db)):
    """Remove a file from session context."""
    context_file = db.query(ContextFile).filter(ContextFile.id == context_id).first()
    if not context_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Context file not found"
        )
    
    db.delete(context_file)
    db.commit()
    
    return None
