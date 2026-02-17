"""Pydantic models for cluster health agent."""

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ClusterType(str, Enum):
    """Supported cluster types."""

    KUBERNETES = "kubernetes"
    DATABASE = "database"
    CLOUD = "cloud"


class Severity(str, Enum):
    """Health issue severity."""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


# --- Kubernetes ---
class KubernetesNodeStatus(BaseModel):
    """Status of a Kubernetes node."""

    name: str
    ready: bool
    conditions: List[Dict[str, Any]] = Field(default_factory=list)


class KubernetesPodStatus(BaseModel):
    """Status of a Kubernetes pod."""

    name: str
    namespace: str
    phase: str
    ready: bool
    restarts: int = 0


class KubernetesHealth(BaseModel):
    """Health report for a Kubernetes cluster."""

    cluster_name: Optional[str] = None
    nodes: List[KubernetesNodeStatus] = Field(default_factory=list)
    pods: List[KubernetesPodStatus] = Field(default_factory=list)
    events: List[Dict[str, Any]] = Field(default_factory=list)
    healthy: bool = True


# --- Database ---
class DatabaseHealth(BaseModel):
    """Health report for a database cluster."""

    database_type: str = "unknown"
    connection_ok: bool = False
    replica_lag_seconds: Optional[float] = None
    replication_status: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    healthy: bool = True


# --- Cloud ---
class CloudServiceStatus(BaseModel):
    """Status of a cloud service."""

    service_name: str
    service_type: str
    status: str
    desired_count: Optional[int] = None
    running_count: Optional[int] = None


class CloudHealth(BaseModel):
    """Health report for cloud compute."""

    provider: str = "unknown"
    region: Optional[str] = None
    services: List[CloudServiceStatus] = Field(default_factory=list)
    details: Dict[str, Any] = Field(default_factory=dict)
    healthy: bool = True


# --- Aggregated report ---
class ClusterHealthReport(BaseModel):
    """Aggregated health report across cluster types."""

    kubernetes: Optional[KubernetesHealth] = None
    database: Optional[DatabaseHealth] = None
    cloud: Optional[CloudHealth] = None
    has_issues: bool = False


# --- Diagnosis ---
class Diagnosis(BaseModel):
    """LLM-generated diagnosis of cluster issues."""

    severity: Severity = Severity.INFO
    summary: str
    likely_cause: str
    next_steps: List[str] = Field(default_factory=list)
    cluster_types_affected: List[ClusterType] = Field(default_factory=list)


# --- Remediation ---
class RemediationAction(BaseModel):
    """A suggested or executed remediation action."""

    action_type: str
    description: str
    target: str  # e.g., pod name, deployment name
    command_or_params: Dict[str, Any] = Field(default_factory=dict)
    executed: bool = False
    success: Optional[bool] = None


# --- Alert config ---
class AlertConfig(BaseModel):
    """Configuration for alerting."""

    severity_threshold: Severity = Severity.WARNING
    slack_webhook_url: Optional[str] = None
    pushover_user: Optional[str] = None
    pushover_token: Optional[str] = None
    pagerduty_key: Optional[str] = None
    email_to: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
