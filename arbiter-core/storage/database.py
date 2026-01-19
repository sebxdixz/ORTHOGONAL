"""
ARBITER Database
Configuración de base de datos y conexión.
"""

from contextlib import contextmanager
from typing import Generator
import logging

from sqlalchemy import create_engine, Column, String, Numeric, DateTime, Boolean, Text, Integer
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

from core.config import settings

logger = logging.getLogger(__name__)

# Base para modelos ORM
Base = declarative_base()

# Engine global
_engine = None
_SessionLocal = None


def get_engine():
    """Obtiene o crea el engine de SQLAlchemy."""
    global _engine
    if _engine is None:
        _engine = create_engine(
            settings.DATABASE_URL,
            echo=settings.DEBUG,
            pool_pre_ping=True,
        )
    return _engine


def get_session_local():
    """Obtiene la clase de sesión."""
    global _SessionLocal
    if _SessionLocal is None:
        engine = get_engine()
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return _SessionLocal


def init_db() -> None:
    """Inicializa la base de datos creando todas las tablas."""
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    logger.info("Base de datos inicializada")


def get_db() -> Generator[Session, None, None]:
    """
    Dependency para obtener sesión de base de datos.
    Uso con FastAPI o como context manager.
    """
    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """Context manager para sesión de base de datos."""
    SessionLocal = get_session_local()
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ============================================================
# MODELOS ORM
# ============================================================

class PriceHistoryModel(Base):
    """Modelo ORM para historial de precios."""
    __tablename__ = "price_history"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    sku = Column(String(50), nullable=False, index=True)
    price = Column(Numeric(15, 2), nullable=False)
    cost = Column(Numeric(15, 2), nullable=False)
    currency = Column(String(3), default="CLP")
    source = Column(String(20), nullable=False)  # ERP, WEB, POS, MANUAL
    recorded_at = Column(DateTime, nullable=False, index=True)


class RejectionLogModel(Base):
    """Modelo ORM para logs de rechazo."""
    __tablename__ = "rejection_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    log_id = Column(String(50), unique=True, nullable=False, index=True)
    
    user_id = Column(String(50), nullable=False, index=True)
    user_name = Column(String(100))
    user_email = Column(String(100))
    
    timestamp = Column(DateTime, nullable=False, index=True)
    
    sku = Column(String(50), nullable=False, index=True)
    attempted_price = Column(Numeric(15, 2), nullable=False)
    current_price = Column(Numeric(15, 2), nullable=False)
    cost = Column(Numeric(15, 2), nullable=False)
    
    reason_for_rejection = Column(Text, nullable=False)
    rejection_code = Column(String(20), nullable=False, index=True)
    
    validation_results = Column(Text)  # JSON serializado
    
    source_file = Column(String(255))
    batch_id = Column(String(50), index=True)
    ip_address = Column(String(50))


class PromoRuleModel(Base):
    """Modelo ORM para reglas de promoción."""
    __tablename__ = "promo_rules"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    rule_id = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    
    type = Column(String(20), nullable=False)  # PERCENTAGE, FIXED, etc.
    value = Column(Numeric(10, 2), nullable=False)
    
    conditions = Column(Text)  # JSON serializado
    
    stackable = Column(Boolean, default=False)
    priority = Column(Integer, default=0)
    applies_to = Column(String(20), default="ITEM")
    
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, nullable=False)
    created_by = Column(String(50), nullable=False)
    updated_at = Column(DateTime)


class AlertLogModel(Base):
    """Modelo ORM para logs de alertas."""
    __tablename__ = "alert_logs"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    alert_id = Column(String(50), unique=True, nullable=False, index=True)
    
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(20), nullable=False, index=True)
    source = Column(String(50), nullable=False)
    
    channels = Column(String(100))  # Comma-separated
    metadata = Column(Text)  # JSON
    
    created_at = Column(DateTime, nullable=False, index=True)
    sent_at = Column(DateTime)
    acknowledged_at = Column(DateTime)
    acknowledged_by = Column(String(50))


class ConsistencyCheckModel(Base):
    """Modelo ORM para checks de consistencia."""
    __tablename__ = "consistency_checks"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    check_id = Column(String(50), unique=True, nullable=False, index=True)
    
    sku = Column(String(50), nullable=False, index=True)
    
    erp_price = Column(Numeric(15, 2))
    web_price = Column(Numeric(15, 2))
    pos_price = Column(Numeric(15, 2))
    
    has_discrepancy = Column(Boolean, default=False, index=True)
    discrepancy_type = Column(String(50))
    delta = Column(Numeric(15, 2))
    delta_percentage = Column(Numeric(5, 2))
    
    checked_at = Column(DateTime, nullable=False, index=True)
    resolved_at = Column(DateTime)
    resolution_notes = Column(Text)
