"""DiagnoseAgent uses an LLM to analyze cluster health reports and produce diagnoses."""

import json
import os
from typing import Optional

from dotenv import load_dotenv
from openai import OpenAI

from .agent import Agent
from .models import ClusterHealthReport, ClusterType, Diagnosis, Severity

load_dotenv()


class DiagnoseAgent(Agent):
    """Uses LLM to diagnose cluster health issues."""

    name = "Diagnose Agent"
    color = Agent.GREEN

    SYSTEM_PROMPT = """You are a senior SRE expert analyzing cluster health reports.
Given a JSON health report covering Kubernetes, database, and/or cloud infrastructure,
produce a structured diagnosis that includes:
- severity: one of "info", "warning", "critical"
- summary: brief one-line summary of the overall state
- likely_cause: most probable root cause if there are issues
- next_steps: list of recommended actions (investigate, restart, scale, failover, etc.)
- cluster_types_affected: which cluster types (kubernetes, database, cloud) are affected

If everything looks healthy, use severity "info" and summary "All systems healthy".
Be concise and actionable."""

    def __init__(self, model: Optional[str] = None):
        """Initialize with OpenAI or Ollama client."""
        self.log("Diagnose Agent is initializing")
        base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        api_key = os.getenv("OPENAI_API_KEY") or "ollama"
        use_ollama = (
            base_url == "http://localhost:11434/v1"
            or (api_key and not str(api_key).startswith("sk-"))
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
        self.log("Diagnose Agent is ready")

    def diagnose(self, report: ClusterHealthReport) -> Diagnosis:
        """Produce a diagnosis from a health report."""
        self.log("Producing diagnosis from health report")
        report_json = report.model_dump_json(exclude_none=True)
        user_content = f"Health report:\n{report_json}"

        try:
            try:
                result = self.client.beta.chat.completions.parse(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": self.SYSTEM_PROMPT},
                        {"role": "user", "content": user_content},
                    ],
                    response_format=Diagnosis,
                )
                diagnosis = result.choices[0].message.parsed
            except (AttributeError, TypeError):
                diagnosis = self._diagnose_fallback(user_content)
        except Exception as e:
            self.log(f"Structured parse failed: {e}; using fallback")
            diagnosis = self._diagnose_fallback(user_content)

        self.log(f"Diagnosis: severity={diagnosis.severity}, summary={diagnosis.summary}")
        return diagnosis

    def _diagnose_fallback(self, user_content: str) -> Diagnosis:
        """Fallback when structured output is unavailable."""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            temperature=0.2,
        )
        text = response.choices[0].message.content or "{}"
        try:
            if "```json" in text:
                text = text.split("```json")[1].split("```")[0]
            elif "```" in text:
                text = text.split("```")[1].split("```")[0]
            data = json.loads(text.strip())
            if isinstance(data.get("cluster_types_affected"), list):
                data["cluster_types_affected"] = [
                    ClusterType(c) if isinstance(c, str) else c
                    for c in data["cluster_types_affected"]
                ]
            return Diagnosis(**data)
        except (json.JSONDecodeError, Exception):
            return Diagnosis(
                severity=Severity.INFO,
                summary="Unable to parse LLM response; assume healthy",
                likely_cause="Unknown",
                next_steps=["Re-run diagnosis manually"],
            )
