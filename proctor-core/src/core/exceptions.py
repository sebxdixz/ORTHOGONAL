"""Custom exceptions for PROCTOR agent."""

from typing import Any


class ProctorError(Exception):
    """Base exception for all PROCTOR errors."""

    def __init__(
        self,
        message: str,
        code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or "PROCTOR_ERROR"
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        """Convert exception to dictionary for logging/serialization."""
        return {
            "error_type": self.__class__.__name__,
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }


class ValidationError(ProctorError):
    """Raised when input data fails Pydantic validation."""

    def __init__(
        self,
        message: str,
        field: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code="VALIDATION_ERROR", details=details)
        self.field = field


class ERPConnectionError(ProctorError):
    """Raised when connection to ERP system fails."""

    def __init__(
        self,
        message: str,
        endpoint: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code="ERP_CONNECTION_ERROR", details=details)
        self.endpoint = endpoint


class OCRExtractionError(ProctorError):
    """Raised when OCR extraction fails or returns invalid data."""

    def __init__(
        self,
        message: str,
        document_type: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code="OCR_EXTRACTION_ERROR", details=details)
        self.document_type = document_type


class InsufficientDataError(ProctorError):
    """Raised when required data is missing for processing."""

    def __init__(
        self,
        message: str,
        missing_fields: list[str] | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code="INSUFFICIENT_DATA", details=details)
        self.missing_fields = missing_fields or []


class HumanApprovalRequired(ProctorError):
    """Raised when human approval is needed to continue."""

    def __init__(
        self,
        message: str,
        discrepancy_count: int = 0,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code="HUMAN_APPROVAL_REQUIRED", details=details)
        self.discrepancy_count = discrepancy_count


class ActionExecutionError(ProctorError):
    """Raised when an action fails to execute."""

    def __init__(
        self,
        message: str,
        action_type: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message, code="ACTION_EXECUTION_ERROR", details=details)
        self.action_type = action_type
