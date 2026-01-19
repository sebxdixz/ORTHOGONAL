"""Supabase Storage implementation."""

import hashlib
from datetime import datetime, timezone, timedelta
from typing import BinaryIO

import structlog

from app.services.storage.base import BaseStorageService, UploadResult, SignedURLResult


logger = structlog.get_logger(__name__)


class SupabaseStorageService(BaseStorageService):
    """
    Storage service using Supabase Storage.
    
    Requires:
        - SUPABASE_URL
        - SUPABASE_KEY (service role for uploads)
    """
    
    def __init__(
        self,
        bucket: str,
        supabase_url: str,
        supabase_key: str,
    ):
        """
        Initialize Supabase storage.
        
        Args:
            bucket: Default bucket name
            supabase_url: Supabase project URL
            supabase_key: Supabase service role key
        """
        super().__init__(bucket)
        self.supabase_url = supabase_url.rstrip('/')
        self.supabase_key = supabase_key
        self._client = None
    
    @property
    def client(self):
        """Lazy initialization of Supabase client."""
        if self._client is None:
            try:
                from supabase import create_client
                self._client = create_client(self.supabase_url, self.supabase_key)
            except ImportError:
                raise ImportError("supabase package required: pip install supabase")
        return self._client
    
    async def upload(
        self,
        content: bytes | BinaryIO,
        path: str,
        mime_type: str = "application/octet-stream",
        bucket: str | None = None,
    ) -> UploadResult:
        """Upload file to Supabase Storage."""
        target_bucket = bucket or self.bucket
        
        # Get bytes if file-like object
        if hasattr(content, 'read'):
            content = content.read()
        
        # Calculate hash
        file_hash = hashlib.sha256(content).hexdigest()
        file_size = len(content)
        
        logger.info(
            "uploading_to_supabase",
            bucket=target_bucket,
            path=path,
            size=file_size,
        )
        
        try:
            # Upload to Supabase
            result = self.client.storage.from_(target_bucket).upload(
                path=path,
                file=content,
                file_options={"content-type": mime_type}
            )
            
            # Build public URL
            storage_url = f"{self.supabase_url}/storage/v1/object/public/{target_bucket}/{path}"
            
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
        """Download file from Supabase Storage."""
        target_bucket = bucket or self.bucket
        
        try:
            result = self.client.storage.from_(target_bucket).download(path)
            return result
        except Exception as e:
            logger.exception("download_failed", path=path, error=str(e))
            raise
    
    async def get_signed_url(
        self,
        path: str,
        expires_in_seconds: int = 3600,
        bucket: str | None = None,
    ) -> SignedURLResult:
        """Generate signed URL for private access."""
        target_bucket = bucket or self.bucket
        
        try:
            result = self.client.storage.from_(target_bucket).create_signed_url(
                path=path,
                expires_in=expires_in_seconds,
            )
            
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in_seconds)
            
            return SignedURLResult(
                url=result['signedURL'],
                expires_at=expires_at,
            )
            
        except Exception as e:
            logger.exception("signed_url_failed", path=path, error=str(e))
            raise
    
    async def delete(
        self,
        path: str,
        bucket: str | None = None,
    ) -> bool:
        """Delete file from Supabase Storage."""
        target_bucket = bucket or self.bucket
        
        try:
            self.client.storage.from_(target_bucket).remove([path])
            logger.info("file_deleted", path=path)
            return True
        except Exception as e:
            logger.exception("delete_failed", path=path, error=str(e))
            return False
    
    async def exists(
        self,
        path: str,
        bucket: str | None = None,
    ) -> bool:
        """Check if file exists in Supabase Storage."""
        target_bucket = bucket or self.bucket
        
        try:
            # Try to get file info
            result = self.client.storage.from_(target_bucket).list(
                path=path.rsplit('/', 1)[0] if '/' in path else ''
            )
            filename = path.rsplit('/', 1)[-1]
            return any(f['name'] == filename for f in result)
        except Exception:
            return False
