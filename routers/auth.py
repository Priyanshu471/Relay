"""Authentication router for user registration and API key management."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import UserRegister, UserResponse, UserUpdate
from encryption import encrypt_token, decrypt_token

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register_user(user_data: UserRegister, db: Session = Depends(get_db)):
    """Register a new user with Telegram ID and optional API keys."""
    # Check if user already exists
    existing_user = db.query(User).filter(User.telegram_id == user_data.telegram_id).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this Telegram ID already exists"
        )
    
    # Create new user
    new_user = User(
        telegram_id=user_data.telegram_id,
        github_pat=encrypt_token(user_data.github_pat) if user_data.github_pat else None,
        gemini_key=encrypt_token(user_data.gemini_key) if user_data.gemini_key else None
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    return new_user


@router.get("/user/{telegram_id}", response_model=UserResponse)
async def get_user(telegram_id: str, db: Session = Depends(get_db)):
    """Get user information by Telegram ID."""
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return user


@router.put("/user/{telegram_id}/keys", response_model=UserResponse)
async def update_user_keys(
    telegram_id: str,
    user_update: UserUpdate,
    db: Session = Depends(get_db)
):
    """Update user API keys."""
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Update keys if provided
    if user_update.github_pat is not None:
        user.github_pat = encrypt_token(user_update.github_pat)
    if user_update.gemini_key is not None:
        user.gemini_key = encrypt_token(user_update.gemini_key)
    
    db.commit()
    db.refresh(user)
    
    return user


@router.delete("/user/{telegram_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(telegram_id: str, db: Session = Depends(get_db)):
    """Delete a user account."""
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    db.delete(user)
    db.commit()
    
    return None
