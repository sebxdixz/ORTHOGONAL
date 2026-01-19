"""Tenant service for resolving and managing tenants."""

from typing import Any

import structlog

from app.models.tenant import TenantConfig, ERPConfig, ERPType, ThresholdConfig, NotificationConfig
from app.core.security import hash_api_key, generate_api_key, CredentialEncryption


logger = structlog.get_logger(__name__)


# In-memory tenant store for development/testing
# In production, this would be replaced with database queries
_MOCK_TENANTS: dict[str, dict[str, Any]] = {
    "pk_live_demo_tenant_key_12345": {
        "tenant_id": "tnt_demo001",
        "tenant_name": "Demo Corporation",
        "tenant_slug": "demo-corp",
        "is_active": True,
        "plan": "pro",
        "erp": {
            "erp_type": "mock",
            "base_url": "https://erp.demo.com/api",
            "credentials": {},
            "timeout_seconds": 30,
            "retry_attempts": 3,
            "verify_ssl": True,
            "field_mappings": {},
        },
        "thresholds": {
            "discrepancy_percentage": 0.05,
            "auto_approve_limit": "5000.00",
            "critical_threshold": "50000.00",
            "max_line_item_variance": 0.10,
        },
        "notifications": {
            "email_on_approval_required": True,
            "email_recipients": ["ops@demo.com"],
            "webhook_enabled": False,
        },
        "features": {
            "human_in_the_loop": True,
            "auto_claim_on_critical": False,
            "ocr_enhanced": True,
            "llm_reasoning": True,
        },
    },
    "pk_test_demo_tenant_key_12345": {
        "tenant_id": "tnt_demo001",
        "tenant_name": "Demo Corporation",
        "tenant_slug": "demo-corp",
        "is_active": True,
        "plan": "pro",
        "erp": {
            "erp_type": "mock",
            "base_url": "https://erp.demo.com/api",
            "credentials": {},
        },
        "thresholds": {},
        "notifications": {},
        "features": {},
    },
}


class TenantService:
    """
    Service for tenant operations.
    
    Handles:
    - Resolving tenant by API key
    - Creating new tenants
    - Updating tenant configuration
    - Credential decryption
    """
    
    def __init__(self, db_session=None, encryption: CredentialEncryption | None = None):
        """
        Initialize tenant service.
        
        Args:
            db_session: Database session (optional for testing)
            encryption: Credential encryption handler
        """
        self.db = db_session
        self.encryption = encryption or CredentialEncryption()
    
    async def get_by_api_key(self, api_key: str) -> TenantConfig | None:
        """
        Resolve tenant configuration by API key.
        
        Args:
            api_key: The API key from request header
            
        Returns:
            TenantConfig if found and valid, None otherwise
        """
        logger.debug("resolving_tenant", api_key_prefix=api_key[:15] + "...")
        
        # For development: check mock tenants
        if api_key in _MOCK_TENANTS:
            data = _MOCK_TENANTS[api_key]
            return self._build_tenant_config(data)
        
        # In production: query database
        if self.db:
            # TODO: Implement database query
            # key_hash = hash_api_key(api_key)
            # row = await self.db.execute(
            #     "SELECT * FROM tenants WHERE api_key_live_hash = $1 OR api_key_test_hash = $1",
            #     key_hash
            # )
            pass
        
        logger.warning("tenant_not_found", api_key_prefix=api_key[:15] + "...")
        return None
    
    async def get_by_id(self, tenant_id: str) -> TenantConfig | None:
        """
        Get tenant by ID.
        
        Args:
            tenant_id: Tenant ID
            
        Returns:
            TenantConfig if found
        """
        # Search mock tenants
        for data in _MOCK_TENANTS.values():
            if data.get("tenant_id") == tenant_id:
                return self._build_tenant_config(data)
        
        return None
    
    async def create_tenant(
        self,
        name: str,
        slug: str,
        contact_email: str,
        config: dict,
        plan: str = "pro",
    ) -> tuple[TenantConfig, dict[str, str]]:
        """
        Create a new tenant.
        
        Args:
            name: Tenant display name
            slug: URL-safe slug
            contact_email: Contact email
            config: Configuration dict
            plan: Subscription plan
            
        Returns:
            Tuple of (TenantConfig, api_keys dict)
        """
        import uuid
        
        tenant_id = f"tnt_{uuid.uuid4().hex[:12]}"
        api_key_live = generate_api_key("pk_live")
        api_key_test = generate_api_key("pk_test")
        
        tenant_data = {
            "tenant_id": tenant_id,
            "tenant_name": name,
            "tenant_slug": slug,
            "is_active": True,
            "plan": plan,
            **config,
        }
        
        # Store in mock (in production: insert to DB)
        _MOCK_TENANTS[api_key_live] = tenant_data
        _MOCK_TENANTS[api_key_test] = tenant_data
        
        logger.info(
            "tenant_created",
            tenant_id=tenant_id,
            slug=slug,
            plan=plan,
        )
        
        tenant_config = self._build_tenant_config(tenant_data)
        
        return tenant_config, {
            "live": api_key_live,
            "test": api_key_test,
        }
    
    async def update_tenant(
        self,
        tenant_id: str,
        updates: dict,
    ) -> TenantConfig | None:
        """
        Update tenant configuration.
        
        Args:
            tenant_id: Tenant ID
            updates: Fields to update
            
        Returns:
            Updated TenantConfig
        """
        # Find and update in mock
        for api_key, data in _MOCK_TENANTS.items():
            if data.get("tenant_id") == tenant_id:
                data.update(updates)
                logger.info("tenant_updated", tenant_id=tenant_id)
                return self._build_tenant_config(data)
        
        return None
    
    async def deactivate_tenant(self, tenant_id: str) -> bool:
        """
        Deactivate a tenant (soft delete).
        
        Args:
            tenant_id: Tenant ID
            
        Returns:
            True if deactivated
        """
        for data in _MOCK_TENANTS.values():
            if data.get("tenant_id") == tenant_id:
                data["is_active"] = False
                logger.info("tenant_deactivated", tenant_id=tenant_id)
                return True
        
        return False
    
    def _build_tenant_config(self, data: dict) -> TenantConfig:
        """Build TenantConfig from raw data."""
        from decimal import Decimal
        
        # Build ERP config
        erp_data = data.get("erp", {})
        erp_config = ERPConfig(
            erp_type=ERPType(erp_data.get("erp_type", "mock")),
            base_url=erp_data.get("base_url", "https://mock.erp.local"),
            credentials=erp_data.get("credentials", {}),
            timeout_seconds=erp_data.get("timeout_seconds", 30),
            retry_attempts=erp_data.get("retry_attempts", 3),
            verify_ssl=erp_data.get("verify_ssl", True),
            field_mappings=erp_data.get("field_mappings", {}),
        )
        
        # Build thresholds
        thresh_data = data.get("thresholds", {})
        thresholds = ThresholdConfig(
            discrepancy_percentage=thresh_data.get("discrepancy_percentage", 0.05),
            auto_approve_limit=Decimal(str(thresh_data.get("auto_approve_limit", "1000.00"))),
            critical_threshold=Decimal(str(thresh_data.get("critical_threshold", "10000.00"))),
            max_line_item_variance=thresh_data.get("max_line_item_variance", 0.10),
        )
        
        # Build notifications
        notif_data = data.get("notifications", {})
        notifications = NotificationConfig(**notif_data) if notif_data else NotificationConfig()
        
        return TenantConfig(
            tenant_id=data["tenant_id"],
            tenant_name=data["tenant_name"],
            tenant_slug=data["tenant_slug"],
            is_active=data.get("is_active", True),
            plan=data.get("plan", "pro"),
            erp=erp_config,
            thresholds=thresholds,
            notifications=notifications,
            features=data.get("features", {}),
            metadata=data.get("metadata", {}),
        )
