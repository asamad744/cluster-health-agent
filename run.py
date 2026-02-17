#!/usr/bin/env python3
"""CLI entry point for cluster health check agent."""

import argparse
import sys

from cluster_health_agent.framework import ClusterHealthFramework, init_logging
from cluster_health_agent.models import ClusterType, Severity


def parse_clusters(s: str):
    """Parse comma-separated cluster types."""
    names = [x.strip().lower() for x in s.split(",")]
    mapping = {"k8s": ClusterType.KUBERNETES, "kubernetes": ClusterType.KUBERNETES}
    mapping["db"] = ClusterType.DATABASE
    mapping["database"] = ClusterType.DATABASE
    mapping["cloud"] = ClusterType.CLOUD
    result = []
    for n in names:
        if n in mapping:
            result.append(mapping[n])
    return result if result else list(ClusterType)


def parse_severity(s: str) -> Severity:
    """Parse severity string."""
    m = {"info": Severity.INFO, "warning": Severity.WARNING, "critical": Severity.CRITICAL}
    return m.get(s.lower(), Severity.WARNING)


def main() -> int:
    """Run CLI."""
    init_logging()
    parser = argparse.ArgumentParser(description="Agentic cluster health check")
    parser.add_argument(
        "--clusters",
        type=str,
        default="k8s,db,cloud",
        help="Comma-separated: k8s, db, cloud (default: k8s,db,cloud)",
    )
    parser.add_argument(
        "--alert-on",
        type=str,
        choices=["info", "warning", "critical"],
        default="warning",
        help="Alert when severity >= this (default: warning)",
    )
    parser.add_argument(
        "--execute-remediation",
        action="store_true",
        help="Execute suggested remediation (default: suggest only)",
    )
    args = parser.parse_args()

    clusters = parse_clusters(args.clusters)
    severity = parse_severity(args.alert_on)

    framework = ClusterHealthFramework(
        enabled_clusters=clusters,
        execute_remediation=args.execute_remediation,
        severity_threshold=severity,
    )
    report = framework.run()
    print(f"Cluster health run complete. has_issues={report.has_issues}")
    return 0 if not report.has_issues else 1


if __name__ == "__main__":
    sys.exit(main())
