"""Tenant configuration models."""

from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, SecretStr


class ERPType(str, Enum):
    """Supported ERP types."""
    
    SAP_B1 = "sap_b1"
    SAP_S4 = "sap_s4"
    SOFTLAND = "softland"
    ODOO = "odoo"
    DYNAMICS_365 = "dynamics_365"
    NETSUITE = "netsuite"
    MOCK = "mock"


class ERPCredentials(BaseModel):
    """ERP connection credentials."""
    
    model_config = {"extra": "allow"}
    
    # Common fields
    username: str | None = None
    password: SecretStr | None = None
    api_key: SecretStr | None = None
    
    # SAP specific
    company_db: str | None = None
    
    # OAuth specific
    client_id: str | None = None
    client_secret: SecretStr | None = None
    token_url: HttpUrl | None = None


class ThresholdConfig(BaseModel):
    """Discrepancy threshold configuration."""
    
    discrepancy_percentage: float = Field(
        default=0.05,
        ge=0.0,
        le=1.0,
        description="Percentage difference to flag as discrepancy (0.05 = 5%)"
    )
    
    auto_approve_limit: Decimal = Field(
        default=Decimal("1000.00"),
        ge=0,
        description="Maximum amount for auto-approval without human review"
    )
    
    critical_threshold: Decimal = Field(
        default=Decimal("10000.00"),
        ge=0,
        description="Amount that triggers critical alert"
    )
    
    max_line_item_variance: float = Field(
        default=0.10,
        ge=0.0,
        le=1.0,
        description="Maximum variance per line item before flag"
    )


class NotificationConfig(BaseModel):
    """Notification settings."""
    
    email_on_approval_required: bool = True
    email_on_auto_approved: bool = False
    email_on_rejected: bool = True
    email_recipients: list[str] = Field(default_factory=list)
    
    webhook_enabled: bool = False
    webhook_url: HttpUrl | None = None
    webhook_secret: SecretStr | None = None
    
    slack_enabled: bool = False
    slack_webhook_url: HttpUrl | None = None


class ERPConfig(BaseModel):
    """ERP connection configuration."""
    
    erp_type: ERPType
    base_url: HttpUrl
    credentials: ERPCredentials = Field(default_factory=ERPCredentials)
    
    # Connection settings
    timeout_seconds: int = Field(default=30, ge=5, le=120)
    retry_attempts: int = Field(default=3, ge=0, le=10)
    verify_ssl: bool = True
    
    # Field mappings (ERP field name → PROCTOR field name)
    field_mappings: dict[str, str] = Field(default_factory=dict)


class TenantConfig(BaseModel):
    """
    Complete tenant configuration.
    
    Loaded from database and injected into PROCTOR agent context.
    """
    
    # Identification
    tenant_id: str
    tenant_name: str
    tenant_slug: str
    
    # Status
    is_active: bool = True
    plan: Literal["free", "pro", "enterprise"] = "pro"
    
    # ERP Configuration
    erp: ERPConfig
    
    # Thresholds
    thresholds: ThresholdConfig = Field(default_factory=ThresholdConfig)
    
    # Notifications
    notifications: NotificationConfig = Field(default_factory=NotificationConfig)
    
    # Feature flags
    features: dict[str, bool] = Field(
        default_factory=lambda: {
            "human_in_the_loop": True,
            "auto_claim_on_critical": False,
            "ocr_enhanced": True,
            "llm_reasoning": True,
        }
    )
    
    # Custom metadata
    metadata: dict[str, str] = Field(default_factory=dict)
    
    def get_feature(self, feature_name: str, default: bool = False) -> bool:
        """Get a feature flag value."""
        return self.features.get(feature_name, default)


class TenantInDB(BaseModel):
    """Tenant as stored in database."""
    
    id: str
    name: str
    slug: str
    api_key_live_hash: str
    api_key_test_hash: str | None = None
    config: dict  # JSON blob
    is_active: bool = True
    plan: Literal["free", "pro", "enterprise"] = "pro"
    created_at: str
    updated_at: str
