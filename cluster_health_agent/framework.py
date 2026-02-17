"""ClusterHealthFramework - main entry point for cluster health checks."""

import logging
import sys
from typing import List, Optional

from dotenv import load_dotenv

from .models import AlertConfig, ClusterType, Severity
from .planning_agent import PlanningAgent

load_dotenv()

BG_BLUE = "\033[44m"
WHITE = "\033[37m"
RESET = "\033[0m"


def init_logging() -> None:
    """Configure logging for the framework."""
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if not root.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(logging.INFO)
        formatter = logging.Formatter(
            "[%(asctime)s] [ClusterHealth] [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        root.addHandler(handler)


class ClusterHealthFramework:
    """Main framework for running cluster health checks."""

    def __init__(
        self,
        enabled_clusters: Optional[List[ClusterType]] = None,
        alert_config: Optional[AlertConfig] = None,
        execute_remediation: bool = False,
        severity_threshold: Severity = Severity.WARNING,
    ):
        """Initialize the framework."""
        init_logging()
        load_dotenv()
        self.planner = PlanningAgent(
            enabled_clusters=enabled_clusters or list(ClusterType),
            alert_config=alert_config,
            execute_remediation=execute_remediation,
            severity_threshold=severity_threshold,
        )

    def run(self):
        """Run the cluster health check."""
        return self.planner.run()


if __name__ == "__main__":
    ClusterHealthFramework().run()
