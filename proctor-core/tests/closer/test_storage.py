"""Tests for storage services."""

import pytest
from pathlib import Path

from app.services.storage.local import LocalStorageService
from app.services.storage.factory import StorageFactory


class TestLocalStorageService:
    """Tests for LocalStorageService."""
    
    @pytest.fixture
    def storage(self, tmp_path):
        """Create local storage service."""
        return LocalStorageService(
            bucket="test-bucket",
            base_path=tmp_path,
            base_url="http://localhost:8000/storage",
        )
    
    @pytest.mark.asyncio
    async def test_upload(self, storage):
        """Test file upload."""
        content = b"Hello, World!"
        
        result = await storage.upload(
            content=content,
            path="test/hello.txt",
            mime_type="text/plain",
        )
        
        assert result.storage_path == "test/hello.txt"
        assert result.file_size == len(content)
        assert len(result.file_hash) == 64
        assert "localhost" in result.storage_url
    
    @pytest.mark.asyncio
    async def test_download(self, storage):
        """Test file download."""
        content = b"Test content for download"
        
        await storage.upload(content=content, path="download_test.txt")
        
        downloaded = await storage.download("download_test.txt")
        
        assert downloaded == content
    
    @pytest.mark.asyncio
    async def test_exists(self, storage):
        """Test file existence check."""
        assert await storage.exists("nonexistent.txt") is False
        
        await storage.upload(content=b"test", path="exists_test.txt")
        
        assert await storage.exists("exists_test.txt") is True
    
    @pytest.mark.asyncio
    async def test_delete(self, storage):
        """Test file deletion."""
        await storage.upload(content=b"to delete", path="delete_test.txt")
        
        assert await storage.exists("delete_test.txt") is True
        
        result = await storage.delete("delete_test.txt")
        
        assert result is True
        assert await storage.exists("delete_test.txt") is False
    
    @pytest.mark.asyncio
    async def test_get_signed_url(self, storage):
        """Test signed URL generation."""
        await storage.upload(content=b"test", path="signed_test.txt")
        
        result = await storage.get_signed_url("signed_test.txt", expires_in_seconds=3600)
        
        assert "localhost" in result.url
        assert result.expires_at is not None
    
    def test_build_path(self, storage):
        """Test path building convention."""
        path = storage.build_path(
            tenant_slug="acme-corp",
            document_type="invoices",
            year=2026,
            month=1,
            filename="INV-001.pdf",
        )
        
        assert path == "acme-corp/documents/invoices/2026/01/INV-001.pdf"
    
    def test_build_report_path(self, storage):
        """Test report path building."""
        path = storage.build_report_path(
            tenant_slug="acme-corp",
            year=2026,
            month=1,
            filename="monthly_close.pdf",
        )
        
        assert path == "acme-corp/reports/2026/01/monthly_close.pdf"


class TestStorageFactory:
    """Tests for StorageFactory."""
    
    def test_get_local_service(self, monkeypatch):
        """Test getting local storage service."""
        from app.core import config
        monkeypatch.setattr(config.settings, 'storage_provider', 'local', raising=False)
        
        service = StorageFactory.get_service(provider="local")
        
        assert isinstance(service, LocalStorageService)
    
    def test_unknown_provider_raises(self):
        """Test that unknown provider raises ValueError."""
        with pytest.raises(ValueError, match="Unknown storage provider"):
            StorageFactory.get_service(provider="unknown_provider")
