"""RemediationAgent suggests and optionally executes remediation actions."""

import json
import os
from typing import List, Optional

from dotenv import load_dotenv
from openai import OpenAI

from .agent import Agent
from .models import Diagnosis, RemediationAction, ClusterType

load_dotenv()


class RemediationAgent(Agent):
    """Suggests remediation actions from a diagnosis; optionally executes them."""

    name = "Remediation Agent"
    color = Agent.YELLOW

    SYSTEM_PROMPT = """You are an SRE expert suggesting remediation actions for cluster issues.
Given a diagnosis of cluster health issues, suggest 1-5 specific, actionable remediation steps.
For each action, provide:
- action_type: one of "restart_pod", "scale_deployment", "failover_replica", "restart_service", "check_config", "increase_resources", "other"
- description: human-readable description of the action
- target: the resource to act on (pod name, deployment name, service name, etc.)
- command_or_params: dict with any parameters (e.g., replicas, namespace)

Be conservative: only suggest actions that are safe and commonly used.
Respond strictly with JSON array of remediation actions."""

    def __init__(self, model: Optional[str] = None, execute: bool = False):
        """Initialize with execution disabled by default."""
        self.log("Remediation Agent is initializing")
        self.execute_mode = execute
        base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        api_key = os.getenv("OPENAI_API_KEY") or "ollama"
        use_ollama = (
            base_url == "http://localhost:11434/v1"
            or not str(api_key).startswith("sk-")
        )
        if use_ollama:
            self.client = OpenAI(
                base_url=os.getenv("OPENAI_BASE_URL", "http://localhost:11434/v1"),
                api_key=api_key,
            )
            self.model = model or os.getenv("OPENAI_MODEL", "llama3.2")
        else:
            self.client = OpenAI()
            self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.log(f"Remediation Agent ready (execute_mode={execute})")

    def suggest_remediation(self, diagnosis: Diagnosis) -> List[RemediationAction]:
        """Suggest remediation actions based on diagnosis."""
        self.log("Suggesting remediation for diagnosis")
        diagnosis_json = diagnosis.model_dump_json()
        user_content = f"Diagnosis:\n{diagnosis_json}"

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                temperature=0.2,
            )
            text = response.choices[0].message.content or "[]"
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            data = json.loads(text.strip())
            if isinstance(data, dict) and "actions" in data:
                data = data["actions"]
            if not isinstance(data, list):
                data = [data] if isinstance(data, dict) else []
            actions = [RemediationAction(**a) if isinstance(a, dict) else a for a in data]
        except Exception as e:
            self.log(f"Failed to suggest remediation: {e}")
            actions = [
                RemediationAction(
                    action_type="check_config",
                    description="Investigate cluster configuration manually",
                    target="cluster",
                )
            ]

        self.log(f"Suggested {len(actions)} remediation actions")
        return actions

    def execute_action(
        self, action: RemediationAction, dry_run: bool = True
    ) -> bool:
        """Execute a single remediation action (if execute_mode is on)."""
        if not self.execute_mode or dry_run:
            self.log(f"[DRY-RUN] Would execute: {action.action_type} on {action.target}")
            return True

        self.log(f"Executing: {action.action_type} on {action.target}")
        try:
            success = self._execute_action_real(action)
            action.executed = True
            action.success = success
            return success
        except Exception as e:
            self.log(f"Execution failed: {e}")
            action.executed = True
            action.success = False
            return False

    def _execute_action_real(self, action: RemediationAction) -> bool:
        """Execute the action via kubernetes/cloud clients."""
        action_type = action.action_type.lower()
        target = action.target
        params = action.command_or_params or {}

        if action_type == "restart_pod":
            return self._restart_pod(
                params.get("namespace", "default"),
                target,
            )
        if action_type == "scale_deployment":
            return self._scale_deployment(
                params.get("namespace", "default"),
                target,
                params.get("replicas", 2),
            )
        if action_type in ("restart_service", "failover_replica", "other"):
            self.log(f"Manual action required: {action.description}")
            return False
        return False

    def _restart_pod(self, namespace: str, pod_name: str) -> bool:
        """Restart a pod via kubectl/kubernetes client."""
        try:
            from kubernetes import client, config

            config.load_kube_config()
            v1 = client.CoreV1Api()
            v1.delete_namespaced_pod(name=pod_name, namespace=namespace)
            self.log(f"Deleted pod {pod_name} (will be recreated)")
            return True
        except ImportError:
            self.log("Kubernetes client not available; cannot restart pod")
            return False
        except Exception as e:
            self.log(f"Restart failed: {e}")
            return False

    def _scale_deployment(
        self, namespace: str, deployment_name: str, replicas: int
    ) -> bool:
        """Scale a deployment via kubernetes client."""
        try:
            from kubernetes import client, config

            config.load_kube_config()
            apps = client.AppsV1Api()
            dep = apps.read_namespaced_deployment(deployment_name, namespace)
            dep.spec.replicas = replicas
            apps.patch_namespaced_deployment_scale(
                deployment_name, namespace, {"spec": {"replicas": replicas}}
            )
            self.log(f"Scaled {deployment_name} to {replicas} replicas")
            return True
        except ImportError:
            self.log("Kubernetes client not available; cannot scale")
            return False
        except Exception as e:
            self.log(f"Scale failed: {e}")
            return False
