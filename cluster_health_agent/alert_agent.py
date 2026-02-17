"""AlertAgent sends alerts via Slack, Pushover, PagerDuty, or email."""

import http.client
import os
import smtplib
import urllib.parse
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional

import requests
from dotenv import load_dotenv

from .agent import Agent
from .models import AlertConfig, Diagnosis, Severity

load_dotenv()


class AlertAgent(Agent):
    """Sends alerts via configured channels (Slack, Pushover, email)."""

    name = "Alert Agent"
    color = Agent.WHITE

    def __init__(self, config: Optional[AlertConfig] = None):
        """Initialize with config from env if not provided."""
        self.log("Alert Agent is initializing")
        self.config = config or AlertConfig(
            severity_threshold=Severity.WARNING,
            slack_webhook_url=os.getenv("SLACK_WEBHOOK_URL"),
            pushover_user=os.getenv("PUSHOVER_USER"),
            pushover_token=os.getenv("PUSHOVER_TOKEN"),
            pagerduty_key=os.getenv("PAGERDUTY_INTEGRATION_KEY"),
            email_to=os.getenv("ALERT_EMAIL_TO"),
            smtp_host=os.getenv("SMTP_HOST"),
            smtp_port=int(os.getenv("SMTP_PORT", "587") or "587"),
            smtp_user=os.getenv("SMTP_USER"),
            smtp_password=os.getenv("SMTP_PASSWORD"),
        )
        self.log("Alert Agent is ready")

    def should_alert(self, severity: Severity) -> bool:
        """Return True if severity meets threshold."""
        order = [Severity.INFO, Severity.WARNING, Severity.CRITICAL]
        return order.index(severity) >= order.index(self.config.severity_threshold)

    def alert(self, diagnosis: Diagnosis, report_summary: Optional[str] = None) -> None:
        """Send alerts for a diagnosis if severity meets threshold."""
        if not self.should_alert(diagnosis.severity):
            self.log(f"Severity {diagnosis.severity} below threshold; skipping alert")
            return

        text = self._format_message(diagnosis, report_summary)
        self.log(f"Sending alert for severity={diagnosis.severity}")

        if self.config.slack_webhook_url:
            self._send_slack(text)
        if self.config.pushover_user and self.config.pushover_token:
            self._send_pushover(text)
        if self.config.pagerduty_key:
            self._send_pagerduty(diagnosis, text)
        if self.config.email_to and self.config.smtp_host:
            self._send_email(text)

        self.log("Alert Agent has completed")

    def _format_message(
        self, diagnosis: Diagnosis, report_summary: Optional[str]
    ) -> str:
        """Format alert message."""
        lines = [
            f"Cluster Health Alert [{diagnosis.severity.value.upper()}]",
            f"Summary: {diagnosis.summary}",
            f"Likely cause: {diagnosis.likely_cause}",
        ]
        if diagnosis.next_steps:
            lines.append("Next steps:")
            for step in diagnosis.next_steps:
                lines.append(f"  - {step}")
        if report_summary:
            lines.append(f"Report: {report_summary[:200]}...")
        return "\n".join(lines)

    def _send_slack(self, text: str) -> None:
        """Send alert to Slack via webhook."""
        self.log("Sending Slack notification")
        try:
            response = requests.post(
                self.config.slack_webhook_url,
                json={"text": text},
                timeout=10,
            )
            response.raise_for_status()
        except Exception as e:
            self.log(f"Slack send failed: {e}")

    def _send_pushover(self, text: str) -> None:
        """Send push notification via Pushover."""
        self.log("Sending Pushover notification")
        try:
            conn = http.client.HTTPSConnection("api.pushover.net", timeout=10)
            conn.request(
                "POST",
                "/1/messages.json",
                urllib.parse.urlencode({
                    "token": self.config.pushover_token,
                    "user": self.config.pushover_user,
                    "message": text[:1024],
                    "sound": "siren",
                }),
                {"Content-type": "application/x-www-form-urlencoded"},
            )
            resp = conn.getresponse()
            if resp.status != 200:
                self.log(f"Pushover returned {resp.status}")
            conn.close()
        except Exception as e:
            self.log(f"Pushover send failed: {e}")

    def _send_pagerduty(self, diagnosis: Diagnosis, text: str) -> None:
        """Send incident to PagerDuty."""
        self.log("Sending PagerDuty event")
        try:
            payload = {
                "routing_key": self.config.pagerduty_key,
                "event_action": "trigger",
                "payload": {
                    "summary": diagnosis.summary[:1024],
                    "severity": "critical" if diagnosis.severity == Severity.CRITICAL else "warning",
                    "source": "cluster-health-agent",
                    "custom_details": {"full_message": text},
                },
            }
            response = requests.post(
                "https://events.pagerduty.com/v2/enqueue",
                json=payload,
                timeout=10,
            )
            response.raise_for_status()
        except Exception as e:
            self.log(f"PagerDuty send failed: {e}")

    def _send_email(self, text: str) -> None:
        """Send alert via SMTP."""
        self.log("Sending email alert")
        try:
            msg = MIMEMultipart()
            msg["Subject"] = "Cluster Health Alert"
            msg["From"] = self.config.smtp_user or "cluster-health@localhost"
            msg["To"] = self.config.email_to
            msg.attach(MIMEText(text, "plain"))

            with smtplib.SMTP(self.config.smtp_host, self.config.smtp_port) as server:
                server.starttls()
                if self.config.smtp_user and self.config.smtp_password:
                    server.login(self.config.smtp_user, self.config.smtp_password)
                server.send_message(msg)
        except Exception as e:
            self.log(f"Email send failed: {e}")
