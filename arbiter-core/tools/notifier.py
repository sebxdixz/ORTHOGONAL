"""
ARBITER Notifier
Sistema de notificaciones multi-canal (Slack, Email, Teams).
"""

from datetime import datetime
from typing import Optional
import logging
import httpx

from core.config import settings, ALERT_ROUTING
from core.schemas import AlertPayload, AlertChannel, LeakSeverity

logger = logging.getLogger(__name__)


class Notifier:
    """
    Sistema de notificaciones multi-canal.
    Soporta Slack, Email, Microsoft Teams y webhooks genéricos.
    """

    def __init__(
        self,
        slack_webhook: Optional[str] = None,
        teams_webhook: Optional[str] = None,
        email_config: Optional[dict] = None,
    ):
        self.slack_webhook = slack_webhook or settings.SLACK_WEBHOOK_URL
        self.teams_webhook = teams_webhook or settings.TEAMS_WEBHOOK_URL
        self.email_config = email_config or {
            "smtp_host": settings.EMAIL_SMTP_HOST,
            "smtp_port": settings.EMAIL_SMTP_PORT,
            "from_address": settings.EMAIL_FROM,
            "password": settings.EMAIL_PASSWORD,
        }
        
        # Rate limiting: máximo 1 alerta por SKU cada 5 minutos
        self._last_alerts: dict[str, datetime] = {}
        self._rate_limit_seconds = 300

    async def send(self, alert: AlertPayload) -> bool:
        """
        Envía una alerta por los canales especificados.
        
        Args:
            alert: Payload de la alerta.
            
        Returns:
            True si se envió al menos por un canal.
        """
        # Verificar rate limiting
        alert_key = f"{alert.source}:{alert.metadata.get('sku', 'unknown')}"
        if self._is_rate_limited(alert_key):
            logger.debug(f"Alerta {alert_key} limitada por rate limiting")
            return False
        
        success = False
        
        for channel in alert.channels:
            try:
                if channel == AlertChannel.SLACK:
                    await self.send_slack(alert)
                    success = True
                elif channel == AlertChannel.EMAIL:
                    await self.send_email(alert)
                    success = True
                elif channel == AlertChannel.TEAMS:
                    await self.send_teams(alert)
                    success = True
                elif channel == AlertChannel.WEBHOOK:
                    await self.send_webhook(alert)
                    success = True
            except Exception as e:
                logger.error(f"Error enviando alerta por {channel}: {e}")
        
        if success:
            self._last_alerts[alert_key] = datetime.utcnow()
            alert.sent_at = datetime.utcnow()
        
        return success

    async def send_slack(self, alert: AlertPayload) -> None:
        """Envía alerta a Slack."""
        if not self.slack_webhook:
            logger.warning("SLACK_WEBHOOK_URL no configurado")
            return
        
        color = self._get_slack_color(alert.severity)
        
        payload = {
            "attachments": [
                {
                    "color": color,
                    "title": alert.title,
                    "text": alert.message,
                    "fields": [
                        {
                            "title": "Severidad",
                            "value": alert.severity.value,
                            "short": True,
                        },
                        {
                            "title": "Origen",
                            "value": alert.source,
                            "short": True,
                        },
                    ],
                    "footer": "ARBITER Price Integrity Agent",
                    "ts": int(alert.created_at.timestamp()),
                }
            ]
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(self.slack_webhook, json=payload)
            response.raise_for_status()
        
        logger.info(f"Alerta enviada a Slack: {alert.title}")

    async def send_email(self, alert: AlertPayload) -> None:
        """Envía alerta por email."""
        if not self.email_config.get("smtp_host"):
            logger.warning("EMAIL_SMTP_HOST no configurado")
            return
        
        # Implementación con smtplib
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"[ARBITER {alert.severity.value}] {alert.title}"
        msg["From"] = self.email_config.get("from_address", "arbiter@orthogonal.io")
        msg["To"] = "ops@orthogonal.io"  # TODO: Configurar destinatarios
        
        # Cuerpo del email
        html = f"""
        <html>
        <body>
            <h2 style="color: {self._get_html_color(alert.severity)}">{alert.title}</h2>
            <p><strong>Severidad:</strong> {alert.severity.value}</p>
            <p><strong>Origen:</strong> {alert.source}</p>
            <hr>
            <pre>{alert.message}</pre>
            <hr>
            <small>ARBITER Price Integrity Agent - {alert.created_at.isoformat()}</small>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(html, "html"))
        
        try:
            with smtplib.SMTP(
                self.email_config["smtp_host"],
                self.email_config["smtp_port"]
            ) as server:
                server.starttls()
                if self.email_config.get("password"):
                    server.login(
                        self.email_config["from_address"],
                        self.email_config["password"]
                    )
                server.send_message(msg)
            
            logger.info(f"Alerta enviada por email: {alert.title}")
            
        except Exception as e:
            logger.error(f"Error enviando email: {e}")
            raise

    async def send_teams(self, alert: AlertPayload) -> None:
        """Envía alerta a Microsoft Teams."""
        if not self.teams_webhook:
            logger.warning("TEAMS_WEBHOOK_URL no configurado")
            return
        
        color = self._get_teams_color(alert.severity)
        
        # Adaptive Card para Teams
        payload = {
            "@type": "MessageCard",
            "@context": "http://schema.org/extensions",
            "themeColor": color,
            "summary": alert.title,
            "sections": [
                {
                    "activityTitle": alert.title,
                    "facts": [
                        {"name": "Severidad", "value": alert.severity.value},
                        {"name": "Origen", "value": alert.source},
                        {"name": "Timestamp", "value": alert.created_at.isoformat()},
                    ],
                    "text": alert.message,
                }
            ],
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(self.teams_webhook, json=payload)
            response.raise_for_status()
        
        logger.info(f"Alerta enviada a Teams: {alert.title}")

    async def send_webhook(self, alert: AlertPayload, url: Optional[str] = None) -> None:
        """Envía alerta a un webhook genérico."""
        webhook_url = url or alert.metadata.get("webhook_url")
        
        if not webhook_url:
            logger.warning("No se especificó URL de webhook")
            return
        
        payload = {
            "alert_id": alert.alert_id,
            "title": alert.title,
            "message": alert.message,
            "severity": alert.severity.value,
            "source": alert.source,
            "metadata": alert.metadata,
            "timestamp": alert.created_at.isoformat(),
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(webhook_url, json=payload)
            response.raise_for_status()
        
        logger.info(f"Alerta enviada a webhook: {alert.title}")

    def _is_rate_limited(self, key: str) -> bool:
        """Verifica si una alerta está limitada por rate limiting."""
        if key not in self._last_alerts:
            return False
        
        elapsed = (datetime.utcnow() - self._last_alerts[key]).total_seconds()
        return elapsed < self._rate_limit_seconds

    def _get_slack_color(self, severity: LeakSeverity) -> str:
        """Retorna color para Slack según severidad."""
        colors = {
            LeakSeverity.CRITICAL: "#FF0000",
            LeakSeverity.HIGH: "#FF6600",
            LeakSeverity.MEDIUM: "#FFCC00",
            LeakSeverity.LOW: "#00CC00",
        }
        return colors.get(severity, "#808080")

    def _get_teams_color(self, severity: LeakSeverity) -> str:
        """Retorna color para Teams según severidad."""
        return self._get_slack_color(severity).replace("#", "")

    def _get_html_color(self, severity: LeakSeverity) -> str:
        """Retorna color HTML según severidad."""
        return self._get_slack_color(severity)


# Instancia global
_notifier: Optional[Notifier] = None


def get_notifier() -> Notifier:
    """Obtiene o crea la instancia del notificador."""
    global _notifier
    if _notifier is None:
        _notifier = Notifier()
    return _notifier


async def send_alert(alert: AlertPayload) -> bool:
    """Envía una alerta por los canales configurados."""
    notifier = get_notifier()
    return await notifier.send(alert)


async def send_slack_alert(alert: AlertPayload) -> None:
    """Envía alerta solo a Slack."""
    notifier = get_notifier()
    await notifier.send_slack(alert)


async def send_email_alert(alert: AlertPayload) -> None:
    """Envía alerta solo por email."""
    notifier = get_notifier()
    await notifier.send_email(alert)


async def send_teams_alert(alert: AlertPayload) -> None:
    """Envía alerta solo a Teams."""
    notifier = get_notifier()
    await notifier.send_teams(alert)
