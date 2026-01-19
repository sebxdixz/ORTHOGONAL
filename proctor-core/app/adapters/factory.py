"""Connector Factory for ERP adapters."""

from typing import Type

import structlog

from app.adapters.base import BaseERPConnector
from app.models.tenant import ERPConfig, ERPType


logger = structlog.get_logger(__name__)


class ConnectorFactory:
    """
    Factory for instantiating ERP connectors.
    
    Uses the Factory Pattern to create the appropriate connector
    based on the tenant's ERP type configuration.
    
    Usage:
        config = tenant.erp
        async with ConnectorFactory.get_connector(config) as connector:
            po = await connector.get_purchase_order("PO-123")
    """
    
    _registry: dict[ERPType, Type[BaseERPConnector]] = {}
    
    @classmethod
    def register(cls, erp_type: ERPType):
        """
        Decorator to register a connector class.
        
        Usage:
            @ConnectorFactory.register(ERPType.SAP_B1)
            class SAPConnector(BaseERPConnector):
                ...
        """
        def decorator(connector_class: Type[BaseERPConnector]):
            cls._registry[erp_type] = connector_class
            logger.debug("connector_registered", erp_type=erp_type.value)
            return connector_class
        return decorator
    
    @classmethod
    def register_connector(
        cls,
        erp_type: ERPType,
        connector_class: Type[BaseERPConnector],
    ) -> None:
        """
        Register a connector class for an ERP type.
        
        Args:
            erp_type: ERP type enum
            connector_class: Connector class to register
        """
        cls._registry[erp_type] = connector_class
        logger.info("connector_registered", erp_type=erp_type.value)
    
    @classmethod
    def get_connector(cls, config: ERPConfig) -> BaseERPConnector:
        """
        Get an instance of the appropriate connector.
        
        Args:
            config: ERPConfig with type and credentials
            
        Returns:
            Unconnected BaseERPConnector instance
            
        Raises:
            ValueError: If ERP type is not supported
        """
        # Lazy import to avoid circular imports
        cls._ensure_default_connectors()
        
        connector_class = cls._registry.get(config.erp_type)
        
        if connector_class is None:
            raise ValueError(
                f"ERP type '{config.erp_type.value}' is not supported. "
                f"Available: {[t.value for t in cls._registry.keys()]}"
            )
        
        logger.debug(
            "connector_instantiated",
            erp_type=config.erp_type.value,
            connector_class=connector_class.__name__,
        )
        
        return connector_class(config)
    
    @classmethod
    def get_supported_types(cls) -> list[ERPType]:
        """Get list of supported ERP types."""
        cls._ensure_default_connectors()
        return list(cls._registry.keys())
    
    @classmethod
    def is_supported(cls, erp_type: ERPType) -> bool:
        """Check if an ERP type is supported."""
        cls._ensure_default_connectors()
        return erp_type in cls._registry
    
    @classmethod
    def _ensure_default_connectors(cls) -> None:
        """Ensure default connectors are registered."""
        if cls._registry:
            return
        
        # Register mock connector
        from app.adapters.mock import MockERPConnector
        cls._registry[ERPType.MOCK] = MockERPConnector
        
        # Future: Register real connectors
        # from app.adapters.sap_b1 import SAPBusinessOneConnector
        # cls._registry[ERPType.SAP_B1] = SAPBusinessOneConnector


# Pre-register mock connector
def _register_defaults():
    """Register default connectors on module load."""
    from app.adapters.mock import MockERPConnector
    ConnectorFactory._registry[ERPType.MOCK] = MockERPConnector


_register_defaults()
