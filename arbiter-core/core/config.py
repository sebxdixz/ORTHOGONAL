"""
ARBITER Configuration
Variables de entorno, constantes de negocio y configuración de alertas.
"""

from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
from decimal import Decimal


class Settings(BaseSettings):
    """Configuración global de ARBITER."""
    
    # === Aplicación ===
    APP_NAME: str = "ARBITER"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # === Base de Datos ===
    DATABASE_URL: str = Field(
        default="sqlite:///./arbiter.db",
        description="URL de conexión a la base de datos"
    )
    
    # === ERP Connection ===
    ERP_API_URL: Optional[str] = None
    ERP_API_KEY: Optional[str] = None
    ERP_TIMEOUT_SECONDS: int = 30
    
    # === Web Scraping ===
    WEB_BASE_URL: Optional[str] = None
    SCRAPER_HEADLESS: bool = True
    SCRAPER_TIMEOUT_MS: int = 30000
    
    # === POS Connection ===
    POS_API_URL: Optional[str] = None
    POS_API_KEY: Optional[str] = None
    
    # === Notificaciones ===
    SLACK_WEBHOOK_URL: Optional[str] = None
    TEAMS_WEBHOOK_URL: Optional[str] = None
    EMAIL_SMTP_HOST: Optional[str] = None
    EMAIL_SMTP_PORT: int = 587
    EMAIL_FROM: Optional[str] = None
    EMAIL_PASSWORD: Optional[str] = None
    
    # === Auditoría ===
    ANOMALY_THRESHOLD_SIGMA: float = 3.0
    REVIEW_THRESHOLD_SIGMA: float = 2.0
    PRICE_TOLERANCE_PERCENT: float = 0.001  # 0.1%
    HISTORICAL_DAYS: int = 180  # 6 meses
    
    # === Chaos Monkey ===
    CHAOS_SIMULATIONS: int = 100
    CHAOS_MAX_ITEMS_PER_CART: int = 10
    CHAOS_MAX_COUPONS: int = 3
    
    # === Consistency Monitor ===
    MONITOR_INTERVAL_MINUTES: int = 10
    TOP_SKU_CHECK_MINUTES: int = 5
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# Instancia global de configuración
settings = Settings()


# === Constantes de Negocio ===

CATEGORY_MARGINS: dict[str, Decimal] = {
    "electronica": Decimal("0.08"),      # 8%
    "alimentos": Decimal("0.15"),        # 15%
    "vestuario": Decimal("0.35"),        # 35%
    "hogar": Decimal("0.20"),            # 20%
    "deportes": Decimal("0.25"),         # 25%
    "belleza": Decimal("0.40"),          # 40%
    "farmacia": Decimal("0.12"),         # 12%
    "juguetes": Decimal("0.30"),         # 30%
    "libreria": Decimal("0.18"),         # 18%
    "default": Decimal("0.10"),          # 10%
}


# Códigos de rechazo estandarizados
REJECTION_CODES = {
    "MARGIN_001": "Margen inferior al mínimo requerido",
    "MARGIN_002": "Precio inferior al costo sin flag de liquidación",
    "ANOMALY_001": "Precio anómalo vs histórico (>3σ)",
    "ANOMALY_002": "Precio requiere revisión (2-3σ)",
    "CURRENCY_001": "Error de orden de magnitud detectado",
    "CURRENCY_002": "Precio sospechosamente bajo para la categoría",
    "CURRENCY_003": "Precio sospechosamente alto para la categoría",
    "CONSISTENCY_001": "Discrepancia Web vs ERP",
    "CONSISTENCY_002": "Discrepancia POS vs ERP",
    "PROMO_001": "Promoción genera margen negativo",
    "PROMO_002": "Combinación de descuentos excede límite",
}


# Severidad de alertas y canales
ALERT_ROUTING = {
    "CRITICAL": {
        "channels": ["slack", "email", "sms"],
        "sla_minutes": 5,
        "escalate_after_minutes": 15,
    },
    "HIGH": {
        "channels": ["slack", "email"],
        "sla_minutes": 30,
        "escalate_after_minutes": 60,
    },
    "MEDIUM": {
        "channels": ["email"],
        "sla_minutes": 120,
        "escalate_after_minutes": 240,
    },
    "LOW": {
        "channels": ["email"],
        "sla_minutes": 480,
        "escalate_after_minutes": None,
    },
}


# Límites de magnitud por categoría (en CLP)
MAGNITUDE_LIMITS = {
    "electronica": {"min": 10000, "max": 50000000},      # $10K - $50M
    "alimentos": {"min": 100, "max": 500000},            # $100 - $500K
    "vestuario": {"min": 1000, "max": 5000000},          # $1K - $5M
    "hogar": {"min": 1000, "max": 10000000},             # $1K - $10M
    "deportes": {"min": 1000, "max": 10000000},          # $1K - $10M
    "belleza": {"min": 500, "max": 1000000},             # $500 - $1M
    "farmacia": {"min": 500, "max": 500000},             # $500 - $500K
    "juguetes": {"min": 500, "max": 2000000},            # $500 - $2M
    "libreria": {"min": 500, "max": 500000},             # $500 - $500K
    "default": {"min": 100, "max": 10000000},            # $100 - $10M
}
