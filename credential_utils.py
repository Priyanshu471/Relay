"""Utility functions for credential management."""
from sqlalchemy.orm import Session
from models import User


def delete_user_credentials(user_id: int, db: Session) -> bool:
    """
    Wipe user credentials (GitHub PAT and Gemini key) but keep the user record.
    
    Args:
        user_id: User ID to wipe credentials for
        db: Database session
        
    Returns:
        bool: True if credentials were wiped, False if user not found
    """
    user = db.query(User).filter(User.id == user_id).first()
    
    if not user:
        return False
    
    # Wipe the credentials
    user.github_pat = None
    user.gemini_key = None
    
    db.commit()
    return True
