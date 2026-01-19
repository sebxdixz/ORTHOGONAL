"""Storage services for document management."""

from app.services.storage.base import BaseStorageService
from app.services.storage.factory import StorageFactory

__all__ = [
    "BaseStorageService",
    "StorageFactory",
]
