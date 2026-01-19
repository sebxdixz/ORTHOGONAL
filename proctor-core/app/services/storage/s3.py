"""AWS S3 Storage implementation."""

import hashlib
from datetime import datetime, timezone, timedelta
from typing import BinaryIO

import structlog

from app.services.storage.base import BaseStorageService, UploadResult, SignedURLResult


logger = structlog.get_logger(__name__)


class S3StorageService(BaseStorageService):
    """
    Storage service using AWS S3.
    
    Requires:
        - AWS_ACCESS_KEY_ID
        - AWS_SECRET_ACCESS_KEY
        - AWS_REGION
    """
    
    def __init__(
        self,
        bucket: str,
        access_key: str,
        secret_key: str,
        region: str = "us-east-1",
        endpoint_url: str | None = None,
    ):
        """
        Initialize S3 storage.
        
        Args:
            bucket: Default bucket name
            access_key: AWS access key ID
            secret_key: AWS secret access key
            region: AWS region
            endpoint_url: Optional custom endpoint (for S3-compatible services)
        """
        super().__init__(bucket)
        self.access_key = access_key
        self.secret_key = secret_key
        self.region = region
        self.endpoint_url = endpoint_url
        self._client = None
    
    @property
    def client(self):
        """Lazy initialization of boto3 client."""
        if self._client is None:
            try:
                import boto3
                self._client = boto3.client(
                    's3',
                    aws_access_key_id=self.access_key,
                    aws_secret_access_key=self.secret_key,
                    region_name=self.region,
                    endpoint_url=self.endpoint_url,
                )
            except ImportError:
                raise ImportError("boto3 package required: pip install boto3")
        return self._client
    
    async def upload(
        self,
        content: bytes | BinaryIO,
        path: str,
        mime_type: str = "application/octet-stream",
        bucket: str | None = None,
    ) -> UploadResult:
        """Upload file to S3."""
        target_bucket = bucket or self.bucket
        
        # Get bytes if file-like object
        if hasattr(content, 'read'):
            content = content.read()
        
        # Calculate hash
        file_hash = hashlib.sha256(content).hexdigest()
        file_size = len(content)
        
        logger.info(
            "uploading_to_s3",
            bucket=target_bucket,
            path=path,
            size=file_size,
        )
        
        try:
            import io
            self.client.upload_fileobj(
                io.BytesIO(content),
                target_bucket,
                path,
                ExtraArgs={'ContentType': mime_type}
            )
            
            # Build URL
            if self.endpoint_url:
                storage_url = f"{self.endpoint_url}/{target_bucket}/{path}"
            else:
                storage_url = f"https://{target_bucket}.s3.{self.region}.amazonaws.com/{path}"
            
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
        """Download file from S3."""
        target_bucket = bucket or self.bucket
        
        try:
            import io
            buffer = io.BytesIO()
            self.client.download_fileobj(target_bucket, path, buffer)
            buffer.seek(0)
            return buffer.read()
        except Exception as e:
            logger.exception("download_failed", path=path, error=str(e))
            raise
    
    async def get_signed_url(
        self,
        path: str,
        expires_in_seconds: int = 3600,
        bucket: str | None = None,
    ) -> SignedURLResult:
        """Generate presigned URL for temporary access."""
        target_bucket = bucket or self.bucket
        
        try:
            url = self.client.generate_presigned_url(
                'get_object',
                Params={'Bucket': target_bucket, 'Key': path},
                ExpiresIn=expires_in_seconds,
            )
            
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in_seconds)
            
            return SignedURLResult(
                url=url,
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
        """Delete file from S3."""
        target_bucket = bucket or self.bucket
        
        try:
            self.client.delete_object(Bucket=target_bucket, Key=path)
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
        """Check if file exists in S3."""
        target_bucket = bucket or self.bucket
        
        try:
            self.client.head_object(Bucket=target_bucket, Key=path)
            return True
        except self.client.exceptions.ClientError:
            return False
        except Exception:
            return False
