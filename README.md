# Agentic AI for Cluster Health Check

An agentic AI system that monitors Kubernetes, database, and cloud clusters; diagnoses issues via LLM reasoning; suggests or runs remediation; and sends alerts. Built for the LLM Engineering course (Week 8 patterns).

## Architecture

- **PlanningAgent**: Orchestrates the workflow
- **CollectorAgent**: Gathers health from Kubernetes, databases, and cloud
- **DiagnoseAgent**: LLM-based analysis of health reports
- **RemediationAgent**: Suggests remediation; optionally executes (gated)
- **AlertAgent**: Sends alerts via Slack, Pushover, PagerDuty, or email

## Quick Start

1. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment**

   ```bash
   cp .env.example .env
   # Edit .env with your API keys and cluster endpoints
   ```

3. **Run health check (CLI)**

   ```bash
   python run.py --clusters k8s,db,cloud --alert-on warning
   ```

4. **Run Gradio UI**

   ```bash
   python ui.py
   ```

## Cluster Types

| Type       | Env / Config       | Mock if not configured |
|------------|--------------------|-------------------------|
| Kubernetes | `KUBECONFIG`       | Yes                     |
| Database   | `DATABASE_URL`     | Yes (Postgres-style)    |
| Cloud      | `AWS_*`, `ECS_CLUSTER` | Yes                 |

## Alerts

Configure one or more channels in `.env`:

- **Slack**: `SLACK_WEBHOOK_URL`
- **Pushover**: `PUSHOVER_USER`, `PUSHOVER_TOKEN`
- **PagerDuty**: `PAGERDUTY_INTEGRATION_KEY`
- **Email**: `ALERT_EMAIL_TO`, `SMTP_*`

## Remediation

By default, the agent **suggests** remediation actions only. To enable execution:

```bash
python run.py --execute-remediation
```

Use with caution. Remediation supports restarting pods and scaling deployments via the Kubernetes client when available.

## Requirements

- Python 3.9+
- OpenAI API key (or Ollama for local inference)

Optional for real cluster integration:

- `kubernetes` – Kubernetes API
- `psycopg2-binary`, `pymongo`, `redis` – databases
- `boto3` – AWS (ECS, RDS, etc.)

## License

MIT
