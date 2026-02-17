"""PlanningAgent orchestrates Collector, Diagnose, Remediation, and Alert agents."""

from typing import List, Optional

from .agent import Agent
from .collector_agent import CollectorAgent
from .diagnose_agent import DiagnoseAgent
from .remediation_agent import RemediationAgent
from .alert_agent import AlertAgent
from .models import (
    ClusterHealthReport,
    ClusterType,
    Diagnosis,
    RemediationAction,
    Severity,
    AlertConfig,
)


class PlanningAgent(Agent):
    """Orchestrates the cluster health check workflow."""

    name = "Planning Agent"
    color = Agent.BLUE

    def __init__(
        self,
        enabled_clusters: Optional[List[ClusterType]] = None,
        alert_config: Optional[AlertConfig] = None,
        execute_remediation: bool = False,
        severity_threshold: Severity = Severity.WARNING,
    ):
        """Initialize planning agent and sub-agents."""
        self.log("Planning Agent is initializing")
        self.enabled_clusters = enabled_clusters or list(ClusterType)
        self.collector = CollectorAgent(enabled_clusters=self.enabled_clusters)
        self.diagnose = DiagnoseAgent()
        self.remediation = RemediationAgent(execute=execute_remediation)
        alert_cfg = alert_config or AlertConfig()
        alert_cfg = alert_cfg.model_copy(update={"severity_threshold": severity_threshold})
        self.alert = AlertAgent(config=alert_cfg)
        self.log("Planning Agent is ready")

    def run(self) -> ClusterHealthReport:
        """
        Run the full cluster health check workflow:
        1. Collect health from enabled clusters
        2. If issues, diagnose
        3. If diagnosis suggests, suggest remediation
        4. If severity meets threshold, alert
        """
        self.log("Planning Agent kicking off cluster health run")

        report = self.collector.collect()

        if not report.has_issues:
            self.log("No issues detected; run complete")
            return report

        diagnosis = self.diagnose.diagnose(report)
        self.log(f"Diagnosis: severity={diagnosis.severity}, summary={diagnosis.summary}")

        if diagnosis.severity in (Severity.WARNING, Severity.CRITICAL):
            actions = self.remediation.suggest_remediation(diagnosis)
            self.log(f"Suggested {len(actions)} remediation actions")
            for action in actions:
                self.remediation.execute_action(action, dry_run=not self.remediation.execute_mode)

        if self.alert.should_alert(diagnosis.severity):
            report_summary = report.model_dump_json(exclude_none=True)[:500]
            self.alert.alert(diagnosis, report_summary=report_summary)

        self.log("Planning Agent has completed run")
        return report
