"""Abstract base class for storage services."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import BinaryIO

import structlog


logger = structlog.get_logger(__name__)


@dataclass
class UploadResult:
    """Result of a file upload operation."""
    
    storage_path: str
    storage_url: str
    file_hash: str
    file_size: int
    mime_type: str
    uploaded_at: datetime


@dataclass
class SignedURLResult:
    """Result of generating a signed URL."""
    
    url: str
    expires_at: datetime


class BaseStorageService(ABC):
    """
    Abstract base class for storage services.
    
    Implementations: SupabaseStorageService, S3StorageService, LocalStorageService
    """
    
    def __init__(self, bucket: str):
        """
        Initialize storage service.
        
        Args:
            bucket: Default bucket/container name
        """
        self.bucket = bucket
        self.logger = structlog.get_logger(__name__)
    
    @abstractmethod
    async def upload(
        self,
        content: bytes | BinaryIO,
        path: str,
        mime_type: str = "application/octet-stream",
        bucket: str | None = None,
    ) -> UploadResult:
        """
        Upload a file to storage.
        
        Args:
            content: File content as bytes or file-like object
            path: Destination path in storage
            mime_type: MIME type of the file
            bucket: Optional bucket override
            
        Returns:
            UploadResult with URL and metadata
        """
        pass
    
    @abstractmethod
    async def download(
        self,
        path: str,
        bucket: str | None = None,
    ) -> bytes:
        """
        Download a file from storage.
        
        Args:
            path: Path in storage
            bucket: Optional bucket override
            
        Returns:
            File content as bytes
        """
        pass
    
    @abstractmethod
    async def get_signed_url(
        self,
        path: str,
        expires_in_seconds: int = 3600,
        bucket: str | None = None,
    ) -> SignedURLResult:
        """
        Generate a signed/presigned URL for temporary access.
        
        Args:
            path: Path in storage
            expires_in_seconds: URL expiration time
            bucket: Optional bucket override
            
        Returns:
            SignedURLResult with URL and expiration
        """
        pass
    
    @abstractmethod
    async def delete(
        self,
        path: str,
        bucket: str | None = None,
    ) -> bool:
        """
        Delete a file from storage.
        
        Args:
            path: Path in storage
            bucket: Optional bucket override
            
        Returns:
            True if deleted successfully
        """
        pass
    
    @abstractmethod
    async def exists(
        self,
        path: str,
        bucket: str | None = None,
    ) -> bool:
        """
        Check if a file exists in storage.
        
        Args:
            path: Path in storage
            bucket: Optional bucket override
            
        Returns:
            True if exists
        """
        pass
    
    def build_path(
        self,
        tenant_slug: str,
        document_type: str,
        year: int,
        month: int,
        filename: str,
    ) -> str:
        """
        Build a storage path following convention.
        
        Convention:
            {tenant_slug}/documents/{document_type}/{year}/{month:02d}/{filename}
        
        Args:
            tenant_slug: Tenant identifier
            document_type: Type (invoices, purchase_orders, goods_receipts, reports)
            year: Year
            month: Month (1-12)
            filename: Filename with extension
            
        Returns:
            Full storage path
        """
        return f"{tenant_slug}/documents/{document_type}/{year}/{month:02d}/{filename}"
    
    def build_report_path(
        self,
        tenant_slug: str,
        year: int,
        month: int,
        filename: str,
    ) -> str:
        """
        Build a storage path for reports.
        
        Convention:
            {tenant_slug}/reports/{year}/{month:02d}/{filename}
        """
        return f"{tenant_slug}/reports/{year}/{month:02d}/{filename}"
