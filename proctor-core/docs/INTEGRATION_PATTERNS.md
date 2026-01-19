# PROCTOR Integration Patterns

> **Arquitectura Hexagonal (Ports & Adapters)** para Multi-Tenancy  
> *Versión: 1.0.0*

---

## Visión General

Este documento define los patrones de integración que permiten a PROCTOR ser **agnóstico al ERP** del cliente. La arquitectura sigue el principio de **Inversión de Dependencias**: el core del agente no conoce implementaciones concretas de ERP, solo interfaces.

```
┌─────────────────────────────────────────────────────────────────────┐
│                        PROCTOR API Gateway                          │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐          │
│  │   Request    │───▶│   Tenant     │───▶│   Config     │          │
│  │   + API Key  │    │   Resolver   │    │   Injector   │          │
│  └──────────────┘    └──────────────┘    └──────────────┘          │
│                                                 │                   │
│                                                 ▼                   │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                    PROCTOR AGENT CORE                        │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐         │   │
│  │  │ Ingest  │─▶│   OCR   │─▶│Reasoning│─▶│ Action  │─▶ ...   │   │
│  │  └─────────┘  └─────────┘  └────┬────┘  └─────────┘         │   │
│  │                                 │                            │   │
│  │                                 │ needs PO data              │   │
│  │                                 ▼                            │   │
│  │                    ┌────────────────────┐                    │   │
│  │                    │  BaseERPConnector  │ ◀── PORT (Interface)│   │
│  │                    └────────────────────┘                    │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                    │                                │
│                                    │                                │
│              ┌─────────────────────┼─────────────────────┐         │
│              │                     │                     │         │
│              ▼                     ▼                     ▼         │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐  │
│  │  SAPConnector    │  │ SoftlandConnector│  │  OdooConnector   │  │
│  │    (Adapter)     │  │    (Adapter)     │  │    (Adapter)     │  │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘  │
│              │                     │                     │         │
└──────────────┼─────────────────────┼─────────────────────┼─────────┘
               ▼                     ▼                     ▼
        ┌──────────┐          ┌──────────┐          ┌──────────┐
        │  SAP B1  │          │ Softland │          │   Odoo   │
        │   API    │          │   API    │          │   API    │
        └──────────┘          └──────────┘          └──────────┘
```

---

## 1. TenantConfig Schema

El `TenantConfig` es el objeto que contiene TODA la configuración específica de un cliente. Se almacena en la base de datos y se carga dinámicamente por API Key.

### 1.1 Modelo Pydantic

```python
from decimal import Decimal
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, SecretStr


class ERPType(str, Enum):
    """Tipos de ERP soportados."""
    SAP_B1 = "sap_b1"
    SAP_S4 = "sap_s4"
    SOFTLAND = "softland"
    ODOO = "odoo"
    DYNAMICS_365 = "dynamics_365"
    NETSUITE = "netsuite"
    MOCK = "mock"  # Para testing


class ERPCredentials(BaseModel):
    """Credenciales para conectar al ERP."""
    
    model_config = {"extra": "allow"}  # Permite campos específicos por ERP
    
    # Campos comunes
    username: str | None = None
    password: SecretStr | None = None
    api_key: SecretStr | None = None
    
    # SAP específico
    company_db: str | None = None
    
    # OAuth específico
    client_id: str | None = None
    client_secret: SecretStr | None = None
    token_url: HttpUrl | None = None


class ThresholdConfig(BaseModel):
    """Umbrales de tolerancia para discrepancias."""
    
    discrepancy_percentage: float = Field(
        default=0.05,
        ge=0.0,
        le=1.0,
        description="Porcentaje de diferencia para marcar como discrepancia (0.05 = 5%)"
    )
    
    auto_approve_limit: Decimal = Field(
        default=Decimal("1000.00"),
        ge=0,
        description="Monto máximo USD para auto-aprobación sin revisión humana"
    )
    
    critical_threshold: Decimal = Field(
        default=Decimal("10000.00"),
        ge=0,
        description="Monto que dispara alerta crítica"
    )
    
    max_line_item_variance: float = Field(
        default=0.10,
        ge=0.0,
        le=1.0,
        description="Varianza máxima por línea antes de flag"
    )


class NotificationConfig(BaseModel):
    """Configuración de notificaciones."""
    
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
    """Configuración de conexión al ERP."""
    
    erp_type: ERPType
    base_url: HttpUrl
    credentials: ERPCredentials
    
    # Configuración de conexión
    timeout_seconds: int = Field(default=30, ge=5, le=120)
    retry_attempts: int = Field(default=3, ge=0, le=10)
    verify_ssl: bool = True
    
    # Mapeo de campos (ERP → PROCTOR)
    field_mappings: dict[str, str] = Field(
        default_factory=dict,
        description="Mapeo de nombres de campo del ERP a nombres PROCTOR"
    )


class TenantConfig(BaseModel):
    """
    Configuración completa de un Tenant.
    
    Este objeto se carga desde la DB y se inyecta en el State de LangGraph.
    """
    
    # Identificación
    tenant_id: str
    tenant_name: str
    tenant_slug: str
    
    # Estado
    is_active: bool = True
    plan: Literal["free", "pro", "enterprise"] = "pro"
    
    # Configuración de ERP
    erp: ERPConfig
    
    # Umbrales
    thresholds: ThresholdConfig = Field(default_factory=ThresholdConfig)
    
    # Notificaciones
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
    
    # Metadata
    metadata: dict[str, str] = Field(default_factory=dict)
```

### 1.2 Ejemplo de Configuración en DB (JSON)

```json
{
  "tenant_id": "tnt_acme123",
  "tenant_name": "Acme Corporation",
  "tenant_slug": "acme-corp",
  "is_active": true,
  "plan": "enterprise",
  "erp": {
    "erp_type": "sap_b1",
    "base_url": "https://sap.acme.com/b1s/v1",
    "credentials": {
      "company_db": "ACME_PROD",
      "username": "proctor_api",
      "password": "encrypted:xxxx"
    },
    "timeout_seconds": 30,
    "retry_attempts": 3,
    "field_mappings": {
      "DocNum": "po_number",
      "CardCode": "vendor_id",
      "CardName": "vendor_name"
    }
  },
  "thresholds": {
    "discrepancy_percentage": 0.03,
    "auto_approve_limit": 5000.00,
    "critical_threshold": 50000.00
  },
  "notifications": {
    "email_on_approval_required": true,
    "email_recipients": ["purchasing@acme.com", "cfo@acme.com"],
    "webhook_enabled": true,
    "webhook_url": "https://acme.com/webhooks/proctor"
  },
  "features": {
    "human_in_the_loop": true,
    "auto_claim_on_critical": true
  }
}
```

---

## 2. BaseERPConnector (Abstract Interface)

El `BaseERPConnector` define el **contrato** que todos los adaptadores de ERP deben cumplir. Es el **Puerto** en la arquitectura hexagonal.

### 2.1 Interface Definition

```python
from abc import ABC, abstractmethod
from typing import Any

from src.models.purchase_order import PurchaseOrderModel
from src.models.invoice import InvoiceModel


class BaseERPConnector(ABC):
    """
    Abstract Base Class para conectores de ERP.
    
    Todos los adaptadores concretos (SAP, Softland, Odoo, etc.) 
    DEBEN implementar estos métodos.
    """
    
    def __init__(self, config: "ERPConfig") -> None:
        """
        Inicializar conector con configuración.
        
        Args:
            config: ERPConfig con URL, credenciales, timeouts, etc.
        """
        self.config = config
        self._session: Any = None
    
    @abstractmethod
    async def connect(self) -> None:
        """
        Establecer conexión con el ERP.
        
        Puede incluir autenticación, obtención de tokens, etc.
        
        Raises:
            ERPConnectionError: Si no se puede conectar
        """
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Cerrar conexión con el ERP."""
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """
        Verificar que la conexión al ERP está funcionando.
        
        Returns:
            True si el ERP responde correctamente
        """
        pass
    
    # ==================== PURCHASE ORDERS ====================
    
    @abstractmethod
    async def get_purchase_order(
        self, 
        po_number: str
    ) -> PurchaseOrderModel | None:
        """
        Obtener una Orden de Compra por su número.
        
        Args:
            po_number: Número/ID de la orden de compra
            
        Returns:
            PurchaseOrderModel si existe, None si no se encuentra
            
        Raises:
            ERPConnectionError: Si hay error de conexión
            ValidationError: Si los datos del ERP no son válidos
        """
        pass
    
    @abstractmethod
    async def search_purchase_orders(
        self,
        vendor_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        status: str | None = None,
        limit: int = 100,
    ) -> list[PurchaseOrderModel]:
        """
        Buscar órdenes de compra con filtros.
        
        Args:
            vendor_id: Filtrar por proveedor
            date_from: Fecha inicio (ISO format)
            date_to: Fecha fin (ISO format)
            status: Estado de la PO
            limit: Máximo de resultados
            
        Returns:
            Lista de PurchaseOrderModel
        """
        pass
    
    @abstractmethod
    async def update_purchase_order_status(
        self,
        po_number: str,
        new_status: str,
        notes: str | None = None,
    ) -> bool:
        """
        Actualizar el estado de una Orden de Compra.
        
        Args:
            po_number: Número de la PO
            new_status: Nuevo estado
            notes: Notas opcionales
            
        Returns:
            True si se actualizó correctamente
        """
        pass
    
    # ==================== INVOICES ====================
    
    @abstractmethod
    async def get_invoice(
        self,
        invoice_number: str
    ) -> InvoiceModel | None:
        """
        Obtener una factura existente del ERP.
        
        Args:
            invoice_number: Número de factura
            
        Returns:
            InvoiceModel si existe
        """
        pass
    
    @abstractmethod
    async def create_invoice(
        self,
        invoice: InvoiceModel,
        po_reference: str | None = None,
    ) -> str:
        """
        Crear/registrar una factura en el ERP.
        
        Args:
            invoice: Datos de la factura
            po_reference: Referencia a la PO (para linking)
            
        Returns:
            ID/número de la factura creada en el ERP
        """
        pass
    
    @abstractmethod
    async def check_duplicate_invoice(
        self,
        invoice_number: str,
        vendor_id: str,
    ) -> bool:
        """
        Verificar si una factura ya existe (detección de duplicados).
        
        Args:
            invoice_number: Número de factura
            vendor_id: ID del proveedor
            
        Returns:
            True si ya existe una factura con ese número/proveedor
        """
        pass
    
    # ==================== VENDORS ====================
    
    @abstractmethod
    async def get_vendor(
        self,
        vendor_id: str
    ) -> dict[str, Any] | None:
        """
        Obtener información de un proveedor.
        
        Args:
            vendor_id: ID del proveedor
            
        Returns:
            Dict con datos del proveedor
        """
        pass
    
    # ==================== CONTEXT MANAGER ====================
    
    async def __aenter__(self) -> "BaseERPConnector":
        """Async context manager entry."""
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.disconnect()
```

### 2.2 Ejemplo: SAP Business One Adapter

```python
import httpx
from typing import Any

from src.adapters.base import BaseERPConnector, ERPConfig
from src.models.purchase_order import PurchaseOrderModel, PurchaseOrderLineItem
from src.core.exceptions import ERPConnectionError


class SAPBusinessOneConnector(BaseERPConnector):
    """Conector para SAP Business One Service Layer."""
    
    def __init__(self, config: ERPConfig) -> None:
        super().__init__(config)
        self._session_id: str | None = None
        self._client: httpx.AsyncClient | None = None
    
    async def connect(self) -> None:
        """Autenticar con SAP B1 Service Layer."""
        self._client = httpx.AsyncClient(
            base_url=str(self.config.base_url),
            timeout=self.config.timeout_seconds,
            verify=self.config.verify_ssl,
        )
        
        # SAP B1 Login
        login_payload = {
            "CompanyDB": self.config.credentials.company_db,
            "UserName": self.config.credentials.username,
            "Password": self.config.credentials.password.get_secret_value(),
        }
        
        try:
            response = await self._client.post("/Login", json=login_payload)
            response.raise_for_status()
            self._session_id = response.json().get("SessionId")
        except httpx.HTTPError as e:
            raise ERPConnectionError(
                message=f"SAP B1 Login failed: {e}",
                endpoint="/Login",
            )
    
    async def disconnect(self) -> None:
        """Logout de SAP B1."""
        if self._client and self._session_id:
            try:
                await self._client.post("/Logout")
            finally:
                await self._client.aclose()
                self._client = None
                self._session_id = None
    
    async def health_check(self) -> bool:
        """Verificar sesión activa."""
        if not self._client or not self._session_id:
            return False
        try:
            response = await self._client.get("/CompanyService_GetCompanyInfo")
            return response.status_code == 200
        except httpx.HTTPError:
            return False
    
    async def get_purchase_order(
        self, 
        po_number: str
    ) -> PurchaseOrderModel | None:
        """Obtener PO de SAP B1."""
        if not self._client:
            raise ERPConnectionError("Not connected to SAP B1")
        
        try:
            # SAP B1 usa DocEntry o DocNum
            response = await self._client.get(
                f"/PurchaseOrders",
                params={"$filter": f"DocNum eq {po_number}"}
            )
            response.raise_for_status()
            data = response.json()
            
            if not data.get("value"):
                return None
            
            sap_po = data["value"][0]
            return self._map_sap_po_to_model(sap_po)
            
        except httpx.HTTPError as e:
            raise ERPConnectionError(
                message=f"Error fetching PO: {e}",
                endpoint=f"/PurchaseOrders/{po_number}",
            )
    
    def _map_sap_po_to_model(self, sap_data: dict) -> PurchaseOrderModel:
        """Mapear respuesta SAP a modelo PROCTOR."""
        mappings = self.config.field_mappings
        
        line_items = [
            PurchaseOrderLineItem(
                sku=line.get("ItemCode", ""),
                description=line.get("ItemDescription", ""),
                quantity_ordered=int(line.get("Quantity", 0)),
                quantity_received=int(line.get("ReceivedQuantity", 0)),
                unit_price=Decimal(str(line.get("Price", 0))),
            )
            for line in sap_data.get("DocumentLines", [])
        ]
        
        return PurchaseOrderModel(
            po_number=str(sap_data.get(mappings.get("DocNum", "DocNum"))),
            vendor_id=sap_data.get(mappings.get("CardCode", "CardCode"), ""),
            vendor_name=sap_data.get(mappings.get("CardName", "CardName"), ""),
            # ... resto de campos
            line_items=line_items,
            total_amount=Decimal(str(sap_data.get("DocTotal", 0))),
        )
    
    # ... implementar resto de métodos abstractos
```

---

## 3. ConnectorFactory Pattern

El `ConnectorFactory` implementa el **patrón Factory** para instanciar el conector correcto según el tipo de ERP configurado en el Tenant.

### 3.1 Factory Implementation

```python
from typing import Type

from src.adapters.base import BaseERPConnector, ERPConfig, ERPType
from src.adapters.sap_b1 import SAPBusinessOneConnector
from src.adapters.sap_s4 import SAPS4HANAConnector
from src.adapters.softland import SoftlandConnector
from src.adapters.odoo import OdooConnector
from src.adapters.dynamics import Dynamics365Connector
from src.adapters.netsuite import NetSuiteConnector
from src.adapters.mock import MockERPConnector


class ConnectorFactory:
    """
    Factory para instanciar conectores de ERP.
    
    Uso:
        config = tenant.erp
        async with ConnectorFactory.get_connector(config) as connector:
            po = await connector.get_purchase_order("PO-123")
    """
    
    _registry: dict[ERPType, Type[BaseERPConnector]] = {
        ERPType.SAP_B1: SAPBusinessOneConnector,
        ERPType.SAP_S4: SAPS4HANAConnector,
        ERPType.SOFTLAND: SoftlandConnector,
        ERPType.ODOO: OdooConnector,
        ERPType.DYNAMICS_365: Dynamics365Connector,
        ERPType.NETSUITE: NetSuiteConnector,
        ERPType.MOCK: MockERPConnector,
    }
    
    @classmethod
    def get_connector(cls, config: ERPConfig) -> BaseERPConnector:
        """
        Obtener instancia del conector apropiado.
        
        Args:
            config: ERPConfig con el tipo de ERP y credenciales
            
        Returns:
            Instancia de BaseERPConnector (sin conectar)
            
        Raises:
            ValueError: Si el tipo de ERP no está soportado
        """
        connector_class = cls._registry.get(config.erp_type)
        
        if connector_class is None:
            raise ValueError(
                f"ERP type '{config.erp_type}' is not supported. "
                f"Available: {list(cls._registry.keys())}"
            )
        
        return connector_class(config)
    
    @classmethod
    def register_connector(
        cls, 
        erp_type: ERPType, 
        connector_class: Type[BaseERPConnector]
    ) -> None:
        """
        Registrar un nuevo tipo de conector.
        
        Permite extender la factory con conectores custom.
        
        Args:
            erp_type: Tipo de ERP
            connector_class: Clase del conector
        """
        cls._registry[erp_type] = connector_class
    
    @classmethod
    def get_supported_types(cls) -> list[ERPType]:
        """Listar tipos de ERP soportados."""
        return list(cls._registry.keys())
```

### 3.2 Uso en el Nodo de Reasoning

```python
from src.adapters.factory import ConnectorFactory
from src.agent.state import ProctorState


async def reasoning_node(state: ProctorState) -> ProctorState:
    """Nodo que compara Invoice vs PO."""
    
    # La config viene inyectada en el state
    tenant_config = state.get("tenant_config")
    
    if not tenant_config:
        # Fallback a Mock si no hay config (testing)
        from src.adapters.mock import MockERPConnector
        connector = MockERPConnector()
    else:
        # Usar Factory para obtener el conector correcto
        connector = ConnectorFactory.get_connector(tenant_config.erp)
    
    async with connector:
        po = await connector.get_purchase_order(
            state["invoice_data"]["po_reference"]
        )
        
        if po is None:
            # Manejar PO no encontrada
            ...
        
        # Comparar invoice vs PO
        discrepancies = compare_invoice_to_po(
            invoice=state["invoice_data"],
            po=po,
            thresholds=tenant_config.thresholds,
        )
    
    return ProctorState(
        **state,
        purchase_order_data=po.model_dump(),
        discrepancies=discrepancies,
    )
```

---

## 4. Context Injection Pattern

### 4.1 TenantContext Middleware

```python
from contextvars import ContextVar
from typing import Optional

from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware

from src.services.tenant_service import TenantService
from src.models.tenant import TenantConfig


# Context variable para acceder al tenant en cualquier parte del request
current_tenant: ContextVar[Optional[TenantConfig]] = ContextVar(
    "current_tenant", 
    default=None
)


class TenantMiddleware(BaseHTTPMiddleware):
    """
    Middleware que resuelve el Tenant por API Key
    y lo inyecta en el contexto del request.
    """
    
    def __init__(self, app, tenant_service: TenantService):
        super().__init__(app)
        self.tenant_service = tenant_service
        
        # Rutas que no requieren autenticación
        self.public_routes = {"/v1/health", "/docs", "/openapi.json"}
    
    async def dispatch(self, request: Request, call_next):
        # Skip auth para rutas públicas
        if request.url.path in self.public_routes:
            return await call_next(request)
        
        # Extraer API Key
        api_key = request.headers.get("X-API-Key")
        
        if not api_key:
            raise HTTPException(
                status_code=401,
                detail={"code": "MISSING_API_KEY", "message": "X-API-Key header required"}
            )
        
        # Resolver Tenant
        tenant = await self.tenant_service.get_tenant_by_api_key(api_key)
        
        if not tenant:
            raise HTTPException(
                status_code=401,
                detail={"code": "INVALID_API_KEY", "message": "API Key not found"}
            )
        
        if not tenant.is_active:
            raise HTTPException(
                status_code=403,
                detail={"code": "API_KEY_DISABLED", "message": "Tenant is disabled"}
            )
        
        # Inyectar en contexto
        token = current_tenant.set(tenant)
        
        try:
            # Agregar tenant al request state para acceso fácil
            request.state.tenant = tenant
            response = await call_next(request)
            return response
        finally:
            current_tenant.reset(token)


def get_current_tenant() -> TenantConfig:
    """
    Dependency para obtener el tenant actual.
    
    Uso en endpoints:
        @app.post("/v1/ingest")
        async def ingest(tenant: TenantConfig = Depends(get_current_tenant)):
            ...
    """
    tenant = current_tenant.get()
    if not tenant:
        raise HTTPException(status_code=401, detail="Tenant not resolved")
    return tenant
```

### 4.2 Inyección en LangGraph

```python
from langgraph.graph import StateGraph

from src.agent.state import ProctorState


def create_proctor_graph_with_config(tenant_config: TenantConfig) -> StateGraph:
    """
    Crear grafo PROCTOR con configuración del tenant inyectada.
    """
    
    def inject_config(state: ProctorState) -> ProctorState:
        """Nodo inicial que inyecta la configuración."""
        return ProctorState(
            **state,
            tenant_config=tenant_config.model_dump(),
            # Aplicar thresholds del tenant
            auto_approve_limit=tenant_config.thresholds.auto_approve_limit,
            discrepancy_threshold=tenant_config.thresholds.discrepancy_percentage,
        )
    
    graph = StateGraph(ProctorState)
    
    # El primer nodo inyecta la config
    graph.add_node("inject_config", inject_config)
    graph.add_node("ingest_node", ingest_node)
    # ... resto de nodos
    
    graph.set_entry_point("inject_config")
    graph.add_edge("inject_config", "ingest_node")
    # ... resto de edges
    
    return graph.compile()
```

---

## 5. Diagrama de Secuencia Completo

```
┌────────┐     ┌────────────┐     ┌────────────┐     ┌───────────┐     ┌─────────┐
│ Client │     │  FastAPI   │     │  Tenant    │     │  PROCTOR  │     │   ERP   │
│        │     │  Gateway   │     │  Service   │     │   Agent   │     │  (SAP)  │
└───┬────┘     └─────┬──────┘     └─────┬──────┘     └─────┬─────┘     └────┬────┘
    │                │                  │                  │                │
    │ POST /ingest   │                  │                  │                │
    │ + X-API-Key    │                  │                  │                │
    │───────────────▶│                  │                  │                │
    │                │                  │                  │                │
    │                │ get_by_api_key() │                  │                │
    │                │─────────────────▶│                  │                │
    │                │                  │                  │                │
    │                │   TenantConfig   │                  │                │
    │                │◀─────────────────│                  │                │
    │                │                  │                  │                │
    │                │ create_graph(config)                │                │
    │                │─────────────────────────────────────▶                │
    │                │                  │                  │                │
    │                │                  │    ConnectorFactory.get()         │
    │                │                  │                  │───────────────▶│
    │                │                  │                  │                │
    │                │                  │                  │  SAP Login     │
    │                │                  │                  │───────────────▶│
    │                │                  │                  │                │
    │                │                  │                  │  Session ID    │
    │                │                  │                  │◀───────────────│
    │                │                  │                  │                │
    │                │                  │                  │  GET /PO/123   │
    │                │                  │                  │───────────────▶│
    │                │                  │                  │                │
    │                │                  │                  │  PO Data       │
    │                │                  │                  │◀───────────────│
    │                │                  │                  │                │
    │                │            Process & Compare        │                │
    │                │◀────────────────────────────────────│                │
    │                │                  │                  │                │
    │   Response     │                  │                  │                │
    │◀───────────────│                  │                  │                │
    │                │                  │                  │                │
```

---

## 6. Consideraciones de Seguridad

### 6.1 Manejo de Credenciales

```python
from cryptography.fernet import Fernet
from pydantic import SecretStr


class CredentialManager:
    """Encripta/desencripta credenciales de ERP."""
    
    def __init__(self, encryption_key: str):
        self.cipher = Fernet(encryption_key.encode())
    
    def encrypt(self, value: str) -> str:
        """Encriptar valor para almacenar en DB."""
        encrypted = self.cipher.encrypt(value.encode())
        return f"enc:{encrypted.decode()}"
    
    def decrypt(self, value: str) -> str:
        """Desencriptar valor de DB."""
        if value.startswith("enc:"):
            encrypted = value[4:].encode()
            return self.cipher.decrypt(encrypted).decode()
        return value  # No encriptado
    
    def prepare_config(self, config: TenantConfig) -> TenantConfig:
        """Desencriptar credenciales antes de usar."""
        if config.erp.credentials.password:
            decrypted = self.decrypt(
                config.erp.credentials.password.get_secret_value()
            )
            config.erp.credentials.password = SecretStr(decrypted)
        return config
```

### 6.2 Logging Seguro

```python
# NUNCA loguear credenciales
logger.info(
    "erp_connection_attempt",
    tenant_id=tenant.tenant_id,
    erp_type=tenant.erp.erp_type,
    # NO incluir: credentials, api_keys, passwords
)
```

---

*Última actualización: 2026-01-19*
