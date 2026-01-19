"""
ARBITER Price History Repository
Persistencia y consulta de historial de precios.
"""

from decimal import Decimal
from datetime import datetime, timedelta
from typing import Optional, List
import logging

from sqlalchemy import func, desc
from sqlalchemy.orm import Session

from core.schemas import PriceHistory, PriceStats
from .database import PriceHistoryModel, get_db_session

logger = logging.getLogger(__name__)


class PriceHistoryRepository:
    """
    Repositorio para historial de precios.
    Proporciona operaciones CRUD y cálculos estadísticos.
    """

    def __init__(self, session: Optional[Session] = None):
        """
        Args:
            session: Sesión de SQLAlchemy (None = crear nueva).
        """
        self._session = session

    def save(self, record: PriceHistory) -> None:
        """Guarda un registro de precio en el historial."""
        with get_db_session() as session:
            model = PriceHistoryModel(
                sku=record.sku,
                price=record.price,
                cost=record.cost,
                source=record.source,
                recorded_at=record.recorded_at,
            )
            session.add(model)
            session.commit()
            logger.debug(f"Precio guardado para SKU {record.sku}")

    def save_batch(self, records: List[PriceHistory]) -> None:
        """Guarda múltiples registros de precio."""
        with get_db_session() as session:
            models = [
                PriceHistoryModel(
                    sku=r.sku,
                    price=r.price,
                    cost=r.cost,
                    source=r.source,
                    recorded_at=r.recorded_at,
                )
                for r in records
            ]
            session.add_all(models)
            session.commit()
            logger.info(f"Guardados {len(records)} registros de precio")

    def get_history(
        self,
        sku: str,
        days: int = 180,
        source: Optional[str] = None,
    ) -> List[PriceHistory]:
        """
        Obtiene el historial de precios de un SKU.
        
        Args:
            sku: Código del producto.
            days: Días hacia atrás (default: 180 = 6 meses).
            source: Filtrar por origen (ERP, WEB, POS, MANUAL).
            
        Returns:
            Lista de PriceHistory ordenada por fecha descendente.
        """
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        with get_db_session() as session:
            query = session.query(PriceHistoryModel).filter(
                PriceHistoryModel.sku == sku,
                PriceHistoryModel.recorded_at >= cutoff,
            )
            
            if source:
                query = query.filter(PriceHistoryModel.source == source)
            
            query = query.order_by(desc(PriceHistoryModel.recorded_at))
            
            results = query.all()
            
            return [
                PriceHistory(
                    sku=r.sku,
                    price=Decimal(str(r.price)),
                    cost=Decimal(str(r.cost)),
                    source=r.source,
                    recorded_at=r.recorded_at,
                )
                for r in results
            ]

    def get_stats(self, sku: str, days: int = 180) -> Optional[PriceStats]:
        """
        Calcula estadísticas del historial de precios.
        
        Args:
            sku: Código del producto.
            days: Días hacia atrás para el cálculo.
            
        Returns:
            PriceStats con media, desviación estándar, etc.
        """
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        with get_db_session() as session:
            # Consulta de estadísticas
            result = session.query(
                func.avg(PriceHistoryModel.price).label('mean'),
                func.stddev(PriceHistoryModel.price).label('std_dev'),
                func.min(PriceHistoryModel.price).label('min_price'),
                func.max(PriceHistoryModel.price).label('max_price'),
                func.count(PriceHistoryModel.id).label('sample_count'),
            ).filter(
                PriceHistoryModel.sku == sku,
                PriceHistoryModel.recorded_at >= cutoff,
            ).first()
            
            if not result or result.sample_count == 0:
                return None
            
            # Calcular mediana (requiere consulta adicional)
            median = self._calculate_median(session, sku, cutoff)
            
            return PriceStats(
                sku=sku,
                period_days=days,
                mean=Decimal(str(result.mean or 0)),
                std_dev=Decimal(str(result.std_dev or 0)),
                min_price=Decimal(str(result.min_price or 0)),
                max_price=Decimal(str(result.max_price or 0)),
                median=median,
                sample_count=result.sample_count,
                last_updated=datetime.utcnow(),
            )

    def _calculate_median(
        self,
        session: Session,
        sku: str,
        cutoff: datetime,
    ) -> Decimal:
        """Calcula la mediana de precios."""
        prices = session.query(PriceHistoryModel.price).filter(
            PriceHistoryModel.sku == sku,
            PriceHistoryModel.recorded_at >= cutoff,
        ).order_by(PriceHistoryModel.price).all()
        
        if not prices:
            return Decimal("0")
        
        n = len(prices)
        mid = n // 2
        
        if n % 2 == 0:
            median = (Decimal(str(prices[mid - 1][0])) + Decimal(str(prices[mid][0]))) / 2
        else:
            median = Decimal(str(prices[mid][0]))
        
        return median

    def get_latest_price(self, sku: str) -> Optional[PriceHistory]:
        """Obtiene el precio más reciente de un SKU."""
        with get_db_session() as session:
            result = session.query(PriceHistoryModel).filter(
                PriceHistoryModel.sku == sku,
            ).order_by(desc(PriceHistoryModel.recorded_at)).first()
            
            if not result:
                return None
            
            return PriceHistory(
                sku=result.sku,
                price=Decimal(str(result.price)),
                cost=Decimal(str(result.cost)),
                source=result.source,
                recorded_at=result.recorded_at,
            )

    def get_price_changes(
        self,
        sku: str,
        days: int = 30,
        min_change_percent: float = 0.05,
    ) -> List[dict]:
        """
        Detecta cambios significativos de precio.
        
        Args:
            sku: Código del producto.
            days: Días hacia atrás.
            min_change_percent: Cambio mínimo para reportar (0.05 = 5%).
            
        Returns:
            Lista de cambios detectados.
        """
        history = self.get_history(sku, days)
        
        if len(history) < 2:
            return []
        
        changes = []
        
        for i in range(1, len(history)):
            prev = history[i]
            curr = history[i - 1]
            
            if prev.price == 0:
                continue
            
            change = (curr.price - prev.price) / prev.price
            
            if abs(change) >= Decimal(str(min_change_percent)):
                changes.append({
                    "sku": sku,
                    "from_price": prev.price,
                    "to_price": curr.price,
                    "change_percent": float(change * 100),
                    "from_date": prev.recorded_at,
                    "to_date": curr.recorded_at,
                })
        
        return changes

    def cleanup_old_records(self, days_to_keep: int = 365) -> int:
        """
        Elimina registros antiguos.
        
        Args:
            days_to_keep: Días de historial a mantener.
            
        Returns:
            Número de registros eliminados.
        """
        cutoff = datetime.utcnow() - timedelta(days=days_to_keep)
        
        with get_db_session() as session:
            deleted = session.query(PriceHistoryModel).filter(
                PriceHistoryModel.recorded_at < cutoff,
            ).delete()
            session.commit()
            
            logger.info(f"Eliminados {deleted} registros de historial antiguos")
            return deleted
