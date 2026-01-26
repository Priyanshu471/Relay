"""Encryption utilities for securing user API keys."""
from cryptography.fernet import Fernet
from dotenv import load_dotenv
import os

load_dotenv()

# Get encryption key from environment
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")

# If no key exists, generate one for development
if not ENCRYPTION_KEY:
    ENCRYPTION_KEY = Fernet.generate_key().decode()
    print(f"⚠️  No ENCRYPTION_KEY found in .env file.")
    print(f"Generated new key: {ENCRYPTION_KEY}")
    print(f"Add this to your .env file:")
    print(f"ENCRYPTION_KEY={ENCRYPTION_KEY}")
    print()

# Ensure key is properly formatted
if isinstance(ENCRYPTION_KEY, str):
    try:
        # Try to create Fernet instance to validate key
        test_cipher = Fernet(ENCRYPTION_KEY.encode())
        ENCRYPTION_KEY = ENCRYPTION_KEY.encode()
    except Exception as e:
        # If invalid, generate a new valid key
        print(f"⚠️  Invalid ENCRYPTION_KEY in .env file: {str(e)}")
        ENCRYPTION_KEY = Fernet.generate_key()
        print(f"Generated new key: {ENCRYPTION_KEY.decode()}")
        print(f"Update your .env file with:")
        print(f"ENCRYPTION_KEY={ENCRYPTION_KEY.decode()}")
        print()

# Create Fernet cipher
cipher = Fernet(ENCRYPTION_KEY)


def encrypt_token(token: str) -> bytes:
    """
    Return token as bytes (Encryption disabled).
    """
    if not token:
        return None
    return token.encode()


def decrypt_token(encrypted_token: bytes) -> str:
    """
    Return token as string (Encryption disabled).
    """
    if not encrypted_token:
        return None
    try:
        return encrypted_token.decode()
    except AttributeError:
        # Handle case where it might already be a string
        return str(encrypted_token)
