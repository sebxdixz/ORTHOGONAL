"""Security utilities: API Key validation, encryption."""

import hashlib
import hmac
import secrets
from datetime import datetime, timezone

from cryptography.fernet import Fernet

from app.core.config import settings


def generate_api_key(prefix: str = "pk_live") -> str:
    """
    Generate a new API key.
    
    Args:
        prefix: Key prefix (pk_live, pk_test, pk_admin)
        
    Returns:
        API key string
    """
    random_part = secrets.token_urlsafe(32)
    return f"{prefix}_{random_part}"


def hash_api_key(api_key: str) -> str:
    """
    Hash an API key for storage.
    
    Args:
        api_key: Plain text API key
        
    Returns:
        SHA256 hash of the key
    """
    return hashlib.sha256(api_key.encode()).hexdigest()


def verify_api_key_hash(api_key: str, hashed: str) -> bool:
    """
    Verify an API key against its hash (timing-safe).
    
    Args:
        api_key: Plain text API key
        hashed: Stored hash
        
    Returns:
        True if matches
    """
    computed = hash_api_key(api_key)
    return hmac.compare_digest(computed, hashed)


class CredentialEncryption:
    """Encrypt/decrypt sensitive credentials."""
    
    def __init__(self, key: str | None = None) -> None:
        """
        Initialize with encryption key.
        
        Args:
            key: Fernet-compatible key. If None, uses settings.
        """
        encryption_key = key or settings.encryption_key
        if not encryption_key:
            # Generate a key for development (not secure for production)
            encryption_key = Fernet.generate_key().decode()
        
        # Ensure key is properly formatted
        if len(encryption_key) == 32:
            # If 32 bytes, encode to base64
            import base64
            encryption_key = base64.urlsafe_b64encode(encryption_key.encode()).decode()
        
        self.cipher = Fernet(encryption_key.encode())
    
    def encrypt(self, value: str) -> str:
        """
        Encrypt a value.
        
        Args:
            value: Plain text value
            
        Returns:
            Encrypted string with 'enc:' prefix
        """
        encrypted = self.cipher.encrypt(value.encode())
        return f"enc:{encrypted.decode()}"
    
    def decrypt(self, value: str) -> str:
        """
        Decrypt a value.
        
        Args:
            value: Encrypted value (with or without 'enc:' prefix)
            
        Returns:
            Decrypted plain text
        """
        if value.startswith("enc:"):
            encrypted = value[4:].encode()
        else:
            # Not encrypted, return as-is
            return value
        
        return self.cipher.decrypt(encrypted).decode()
    
    def is_encrypted(self, value: str) -> bool:
        """Check if a value is encrypted."""
        return value.startswith("enc:")


def generate_webhook_signature(payload: bytes, secret: str) -> str:
    """
    Generate HMAC signature for webhook payload.
    
    Args:
        payload: Request body bytes
        secret: Webhook secret
        
    Returns:
        Signature string
    """
    signature = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()
    return f"sha256={signature}"


def verify_webhook_signature(
    payload: bytes,
    signature: str,
    secret: str,
) -> bool:
    """
    Verify webhook signature.
    
    Args:
        payload: Request body bytes
        signature: Received signature header
        secret: Webhook secret
        
    Returns:
        True if valid
    """
    expected = generate_webhook_signature(payload, secret)
    return hmac.compare_digest(expected, signature)


def generate_trace_id() -> str:
    """Generate a unique trace ID for request tracking."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    random_part = secrets.token_hex(8)
    return f"trc_{timestamp}_{random_part}"


def generate_request_id() -> str:
    """Generate a unique request ID."""
    return f"req_{secrets.token_hex(12)}"
