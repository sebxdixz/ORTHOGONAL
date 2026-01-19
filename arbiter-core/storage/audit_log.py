"""
ARBITER Audit Log Repository
Persistencia de logs de rechazo y auditoría.
"""

import json
from decimal import Decimal
from datetime import datetime, timedelta
from typing import Optional, List
import logging

from sqlalchemy import desc
from sqlalchemy.orm import Session

from core.schemas import RejectionLog
from .database import RejectionLogModel, get_db_session

logger = logging.getLogger(__name__)


class AuditLogRepository:
    """
    Repositorio para logs de auditoría.
    Cumple con Hard Constraint #3: Trazabilidad.
    """

    def __init__(self, session: Optional[Session] = None):
        """
        Args:
            session: Sesión de SQLAlchemy (None = crear nueva).
        """
        self._session = session

    def save(self, log: RejectionLog) -> None:
        """
        Guarda un log de rechazo.
        
        Los logs son inmutables una vez guardados.
        """
        with get_db_session() as session:
            model = RejectionLogModel(
                log_id=log.log_id,
                user_id=log.user_id,
                user_name=log.user_name,
                user_email=log.user_email,
                timestamp=log.timestamp,
                sku=log.sku,
                attempted_price=log.attempted_price,
                current_price=log.current_price,
                cost=log.cost,
                reason_for_rejection=log.reason_for_rejection,
                rejection_code=log.rejection_code,
                validation_results=json.dumps(
                    log.validation_results,
                    default=self._json_serializer
                ),
                source_file=log.source_file,
                batch_id=log.batch_id,
                ip_address=log.ip_address,
            )
            session.add(model)
            session.commit()
            logger.info(f"Log de rechazo guardado: {log.log_id}")

    def get_by_id(self, log_id: str) -> Optional[RejectionLog]:
        """Obtiene un log por su ID."""
        with get_db_session() as session:
            result = session.query(RejectionLogModel).filter(
                RejectionLogModel.log_id == log_id,
            ).first()
            
            if not result:
                return None
            
            return self._model_to_schema(result)

    def get_by_user(
        self,
        user_id: str,
        days: int = 30,
        limit: int = 100,
    ) -> List[RejectionLog]:
        """
        Obtiene logs de rechazo de un usuario.
        
        Args:
            user_id: ID del usuario.
            days: Días hacia atrás.
            limit: Máximo de resultados.
            
        Returns:
            Lista de RejectionLog ordenada por fecha descendente.
        """
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        with get_db_session() as session:
            results = session.query(RejectionLogModel).filter(
                RejectionLogModel.user_id == user_id,
                RejectionLogModel.timestamp >= cutoff,
            ).order_by(desc(RejectionLogModel.timestamp)).limit(limit).all()
            
            return [self._model_to_schema(r) for r in results]

    def get_by_sku(
        self,
        sku: str,
        days: int = 90,
        limit: int = 100,
    ) -> List[RejectionLog]:
        """
        Obtiene logs de rechazo de un SKU.
        
        Args:
            sku: Código del producto.
            days: Días hacia atrás.
            limit: Máximo de resultados.
        """
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        with get_db_session() as session:
            results = session.query(RejectionLogModel).filter(
                RejectionLogModel.sku == sku.upper(),
                RejectionLogModel.timestamp >= cutoff,
            ).order_by(desc(RejectionLogModel.timestamp)).limit(limit).all()
            
            return [self._model_to_schema(r) for r in results]

    def get_by_date_range(
        self,
        start: datetime,
        end: datetime,
        limit: int = 1000,
    ) -> List[RejectionLog]:
        """
        Obtiene logs en un rango de fechas.
        
        Args:
            start: Fecha inicio (inclusive).
            end: Fecha fin (inclusive).
            limit: Máximo de resultados.
        """
        with get_db_session() as session:
            results = session.query(RejectionLogModel).filter(
                RejectionLogModel.timestamp >= start,
                RejectionLogModel.timestamp <= end,
            ).order_by(desc(RejectionLogModel.timestamp)).limit(limit).all()
            
            return [self._model_to_schema(r) for r in results]

    def get_by_rejection_code(
        self,
        code: str,
        days: int = 30,
        limit: int = 100,
    ) -> List[RejectionLog]:
        """Obtiene logs filtrados por código de rechazo."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        with get_db_session() as session:
            results = session.query(RejectionLogModel).filter(
                RejectionLogModel.rejection_code == code,
                RejectionLogModel.timestamp >= cutoff,
            ).order_by(desc(RejectionLogModel.timestamp)).limit(limit).all()
            
            return [self._model_to_schema(r) for r in results]

    def get_by_batch(self, batch_id: str) -> List[RejectionLog]:
        """Obtiene todos los logs de un batch."""
        with get_db_session() as session:
            results = session.query(RejectionLogModel).filter(
                RejectionLogModel.batch_id == batch_id,
            ).order_by(desc(RejectionLogModel.timestamp)).all()
            
            return [self._model_to_schema(r) for r in results]

    def get_stats(self, days: int = 30) -> dict:
        """
        Obtiene estadísticas de rechazos.
        
        Returns:
            Dict con conteos por código, usuario, etc.
        """
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        with get_db_session() as session:
            # Total de rechazos
            total = session.query(RejectionLogModel).filter(
                RejectionLogModel.timestamp >= cutoff,
            ).count()
            
            # Por código de rechazo
            by_code = {}
            code_results = session.query(
                RejectionLogModel.rejection_code,
            ).filter(
                RejectionLogModel.timestamp >= cutoff,
            ).all()
            
            for (code,) in code_results:
                by_code[code] = by_code.get(code, 0) + 1
            
            # Top 10 usuarios con más rechazos
            user_counts = {}
            user_results = session.query(
                RejectionLogModel.user_id,
            ).filter(
                RejectionLogModel.timestamp >= cutoff,
            ).all()
            
            for (user_id,) in user_results:
                user_counts[user_id] = user_counts.get(user_id, 0) + 1
            
            top_users = sorted(
                user_counts.items(),
                key=lambda x: x[1],
                reverse=True
            )[:10]
            
            return {
                "period_days": days,
                "total_rejections": total,
                "by_rejection_code": by_code,
                "top_users": dict(top_users),
            }

    def _model_to_schema(self, model: RejectionLogModel) -> RejectionLog:
        """Convierte modelo ORM a schema Pydantic."""
        validation_results = {}
        if model.validation_results:
            try:
                validation_results = json.loads(model.validation_results)
            except json.JSONDecodeError:
                pass
        
        return RejectionLog(
            log_id=model.log_id,
            user_id=model.user_id,
            user_name=model.user_name,
            user_email=model.user_email,
            timestamp=model.timestamp,
            sku=model.sku,
            attempted_price=Decimal(str(model.attempted_price)),
            current_price=Decimal(str(model.current_price)),
            cost=Decimal(str(model.cost)),
            reason_for_rejection=model.reason_for_rejection,
            rejection_code=model.rejection_code,
            validation_results=validation_results,
            source_file=model.source_file,
            batch_id=model.batch_id,
            ip_address=model.ip_address,
        )

    def _json_serializer(self, obj):
        """Serializador JSON para tipos especiales."""
        if isinstance(obj, Decimal):
            return float(obj)
        if isinstance(obj, datetime):
            return obj.isoformat()
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
