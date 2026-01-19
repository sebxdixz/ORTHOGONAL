"""Factory for creating storage service instances."""

from typing import Literal

import structlog

from app.core.config import settings
from app.services.storage.base import BaseStorageService


logger = structlog.get_logger(__name__)

StorageProvider = Literal["supabase", "s3", "local"]


class StorageFactory:
    """
    Factory for instantiating storage services.
    
    Usage:
        storage = StorageFactory.get_service()
        result = await storage.upload(content, path)
    """
    
    _instance: BaseStorageService | None = None
    
    @classmethod
    def get_service(
        cls,
        provider: StorageProvider | None = None,
        bucket: str | None = None,
    ) -> BaseStorageService:
        """
        Get a storage service instance.
        
        Args:
            provider: Storage provider (defaults to settings)
            bucket: Bucket name (defaults to settings)
            
        Returns:
            Configured BaseStorageService instance
        """
        provider = provider or getattr(settings, 'storage_provider', 'local')
        bucket = bucket or getattr(settings, 'storage_bucket', 'proctor-documents')
        
        logger.debug("creating_storage_service", provider=provider, bucket=bucket)
        
        if provider == "supabase":
            return cls._create_supabase(bucket)
        elif provider == "s3":
            return cls._create_s3(bucket)
        elif provider == "local":
            return cls._create_local(bucket)
        else:
            raise ValueError(f"Unknown storage provider: {provider}")
    
    @classmethod
    def _create_supabase(cls, bucket: str) -> BaseStorageService:
        """Create Supabase storage service."""
        from app.services.storage.supabase import SupabaseStorageService
        
        supabase_url = getattr(settings, 'supabase_url', None)
        supabase_key = getattr(settings, 'supabase_key', None)
        
        if not supabase_url or not supabase_key:
            raise ValueError(
                "Supabase storage requires SUPABASE_URL and SUPABASE_KEY"
            )
        
        # Handle SecretStr
        if hasattr(supabase_key, 'get_secret_value'):
            supabase_key = supabase_key.get_secret_value()
        
        return SupabaseStorageService(
            bucket=bucket,
            supabase_url=str(supabase_url),
            supabase_key=supabase_key,
        )
    
    @classmethod
    def _create_s3(cls, bucket: str) -> BaseStorageService:
        """Create S3 storage service."""
        from app.services.storage.s3 import S3StorageService
        
        access_key = getattr(settings, 'aws_access_key', None)
        secret_key = getattr(settings, 'aws_secret_key', None)
        region = getattr(settings, 'aws_region', 'us-east-1')
        
        if not access_key or not secret_key:
            raise ValueError(
                "S3 storage requires AWS_ACCESS_KEY and AWS_SECRET_KEY"
            )
        
        # Handle SecretStr
        if hasattr(access_key, 'get_secret_value'):
            access_key = access_key.get_secret_value()
        if hasattr(secret_key, 'get_secret_value'):
            secret_key = secret_key.get_secret_value()
        
        return S3StorageService(
            bucket=bucket,
            access_key=access_key,
            secret_key=secret_key,
            region=region,
        )
    
    @classmethod
    def _create_local(cls, bucket: str) -> BaseStorageService:
        """Create local storage service."""
        from app.services.storage.local import LocalStorageService
        
        base_path = getattr(settings, 'storage_local_path', './storage')
        base_url = getattr(settings, 'storage_local_url', 'http://localhost:8000/storage')
        
        return LocalStorageService(
            bucket=bucket,
            base_path=base_path,
            base_url=base_url,
        )
    
    @classmethod
    def get_default(cls) -> BaseStorageService:
        """Get or create the default singleton instance."""
        if cls._instance is None:
            cls._instance = cls.get_service()
        return cls._instance
