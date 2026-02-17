"""Gradio UI for cluster health check agent."""

import json
from typing import Optional

import gradio as gr

from cluster_health_agent.framework import ClusterHealthFramework, init_logging
from cluster_health_agent.models import ClusterType, Severity


def run_health_check(
    clusters: str,
    alert_on: str,
    execute_remediation: bool,
) -> tuple[str, str]:
    """Run health check and return report and status."""
    init_logging()
    cluster_list = []
    for c in clusters.replace(",", " ").split():
        c = c.strip().lower()
        if c in ("k8s", "kubernetes"):
            cluster_list.append(ClusterType.KUBERNETES)
        elif c in ("db", "database"):
            cluster_list.append(ClusterType.DATABASE)
        elif c == "cloud":
            cluster_list.append(ClusterType.CLOUD)
    if not cluster_list:
        cluster_list = list(ClusterType)

    severity = Severity(alert_on.lower())
    framework = ClusterHealthFramework(
        enabled_clusters=cluster_list,
        execute_remediation=execute_remediation,
        severity_threshold=severity,
    )
    report = framework.run()

    report_json = report.model_dump_json(exclude_none=True, indent=2)
    status = "Healthy" if not report.has_issues else "Issues detected"
    return status, report_json


def main():
    """Launch Gradio UI."""
    init_logging()
    with gr.Blocks(title="Cluster Health Check Agent") as demo:
        gr.Markdown("# Agentic Cluster Health Check")
        gr.Markdown(
            "Trigger health checks on Kubernetes, database, and cloud clusters. "
            "Select cluster types, alert threshold, and optionally execute remediation."
        )

        with gr.Row():
            clusters = gr.Textbox(
                label="Clusters (comma-separated)",
                value="k8s, db, cloud",
                placeholder="k8s, db, cloud",
            )
            alert_on = gr.Dropdown(
                label="Alert when severity >= ",
                choices=["info", "warning", "critical"],
                value="warning",
            )
            execute_remediation = gr.Checkbox(
                label="Execute remediation",
                value=False,
                info="Danger: enables execution of suggested actions",
            )

        run_btn = gr.Button("Run Health Check", variant="primary")

        with gr.Row():
            status_out = gr.Textbox(label="Status", interactive=False)
            report_out = gr.Code(
                label="Report (JSON)",
                language="json",
                lines=15,
                interactive=False,
            )

        run_btn.click(
            fn=run_health_check,
            inputs=[clusters, alert_on, execute_remediation],
            outputs=[status_out, report_out],
        )

    demo.launch()


if __name__ == "__main__":
    main()
