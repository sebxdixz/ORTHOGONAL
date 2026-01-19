"""Local filesystem storage implementation (for development/testing)."""

import hashlib
import shutil
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import BinaryIO

import structlog

from app.services.storage.base import BaseStorageService, UploadResult, SignedURLResult


logger = structlog.get_logger(__name__)


class LocalStorageService(BaseStorageService):
    """
    Local filesystem storage for development and testing.
    
    Files are stored in a local directory structure.
    Signed URLs are just file:// URLs (not secure, for dev only).
    """
    
    def __init__(
        self,
        bucket: str,
        base_path: str | Path = "./storage",
        base_url: str = "http://localhost:8000/storage",
    ):
        """
        Initialize local storage.
        
        Args:
            bucket: Bucket name (becomes a subdirectory)
            base_path: Base directory for storage
            base_url: Base URL for serving files
        """
        super().__init__(bucket)
        self.base_path = Path(base_path)
        self.base_url = base_url.rstrip('/')
        
        # Ensure base directory exists
        (self.base_path / bucket).mkdir(parents=True, exist_ok=True)
    
    def _get_full_path(self, path: str, bucket: str | None = None) -> Path:
        """Get full filesystem path."""
        target_bucket = bucket or self.bucket
        return self.base_path / target_bucket / path
    
    async def upload(
        self,
        content: bytes | BinaryIO,
        path: str,
        mime_type: str = "application/octet-stream",
        bucket: str | None = None,
    ) -> UploadResult:
        """Upload file to local storage."""
        target_bucket = bucket or self.bucket
        
        # Get bytes if file-like object
        if hasattr(content, 'read'):
            content = content.read()
        
        # Calculate hash
        file_hash = hashlib.sha256(content).hexdigest()
        file_size = len(content)
        
        full_path = self._get_full_path(path, target_bucket)
        
        logger.info(
            "uploading_to_local",
            path=str(full_path),
            size=file_size,
        )
        
        try:
            # Create parent directories
            full_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Write file
            full_path.write_bytes(content)
            
            # Build URL
            storage_url = f"{self.base_url}/{target_bucket}/{path}"
            
            logger.info("upload_successful", path=path, hash=file_hash[:16])
            
            return UploadResult(
                storage_path=path,
                storage_url=storage_url,
                file_hash=file_hash,
                file_size=file_size,
                mime_type=mime_type,
                uploaded_at=datetime.now(timezone.utc),
            )
            
        except Exception as e:
            logger.exception("upload_failed", path=path, error=str(e))
            raise
    
    async def download(
        self,
        path: str,
        bucket: str | None = None,
    ) -> bytes:
        """Download file from local storage."""
        full_path = self._get_full_path(path, bucket)
        
        try:
            return full_path.read_bytes()
        except Exception as e:
            logger.exception("download_failed", path=path, error=str(e))
            raise
    
    async def get_signed_url(
        self,
        path: str,
        expires_in_seconds: int = 3600,
        bucket: str | None = None,
    ) -> SignedURLResult:
        """
        Generate 'signed' URL for local files.
        
        Note: In local mode, this just returns the regular URL.
        There's no actual signing - this is for dev/testing only.
        """
        target_bucket = bucket or self.bucket
        url = f"{self.base_url}/{target_bucket}/{path}"
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in_seconds)
        
        return SignedURLResult(
            url=url,
            expires_at=expires_at,
        )
    
    async def delete(
        self,
        path: str,
        bucket: str | None = None,
    ) -> bool:
        """Delete file from local storage."""
        full_path = self._get_full_path(path, bucket)
        
        try:
            if full_path.exists():
                full_path.unlink()
                logger.info("file_deleted", path=path)
                return True
            return False
        except Exception as e:
            logger.exception("delete_failed", path=path, error=str(e))
            return False
    
    async def exists(
        self,
        path: str,
        bucket: str | None = None,
    ) -> bool:
        """Check if file exists in local storage."""
        full_path = self._get_full_path(path, bucket)
        return full_path.exists()
