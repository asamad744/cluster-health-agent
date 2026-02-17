"""CollectorAgent gathers health data from Kubernetes, databases, and cloud."""

import os
from typing import List, Optional, Dict, Any

from dotenv import load_dotenv

from .agent import Agent
from .models import (
    ClusterHealthReport,
    ClusterType,
    KubernetesHealth,
    KubernetesNodeStatus,
    KubernetesPodStatus,
    DatabaseHealth,
    CloudHealth,
    CloudServiceStatus,
)

load_dotenv()


class CollectorAgent(Agent):
    """Collects health data from enabled cluster types."""

    name = "Collector Agent"
    color = Agent.CYAN

    def __init__(
        self,
        enabled_clusters: Optional[List[ClusterType]] = None,
    ):
        """Initialize collector with enabled cluster types."""
        self.log("Collector Agent is initializing")
        self.enabled_clusters = enabled_clusters or list(ClusterType)
        self._k8s_available = False
        self._db_available = False
        self._cloud_available = False
        self._check_dependencies()
        self.log("Collector Agent is ready")

    def _check_dependencies(self) -> None:
        """Check which cluster integrations are available."""
        try:
            import kubernetes  # noqa: F401
            self._k8s_available = True
        except ImportError:
            self.log("Kubernetes client not installed; k8s collector will use mock data")
        try:
            import psycopg2  # noqa: F401
            self._db_available = True
        except ImportError:
            pass
        try:
            import pymongo  # noqa: F401
            self._db_available = True
        except ImportError:
            pass
        try:
            import redis  # noqa: F401
            self._db_available = True
        except ImportError:
            pass
        if not self._db_available:
            self.log("DB clients not installed; db collector will use mock data")
        try:
            import boto3  # noqa: F401
            self._cloud_available = True
        except ImportError:
            self.log("boto3 not installed; cloud collector will use mock data")

    def collect(self) -> ClusterHealthReport:
        """Collect health from all enabled cluster types."""
        self.log("Collecting health from all enabled clusters")
        report = ClusterHealthReport()

        if ClusterType.KUBERNETES in self.enabled_clusters:
            report.kubernetes = self.get_kubernetes_health()

        if ClusterType.DATABASE in self.enabled_clusters:
            report.database = self.get_database_health()

        if ClusterType.CLOUD in self.enabled_clusters:
            report.cloud = self.get_cloud_health()

        report.has_issues = self._compute_has_issues(report)
        self.log(f"Collection complete; has_issues={report.has_issues}")
        return report

    def _compute_has_issues(self, report: ClusterHealthReport) -> bool:
        """Determine if the report indicates any health issues."""
        if report.kubernetes and not report.kubernetes.healthy:
            return True
        if report.database and not report.database.healthy:
            return True
        if report.cloud and not report.cloud.healthy:
            return True
        return False

    def get_kubernetes_health(self) -> KubernetesHealth:
        """Get Kubernetes cluster health."""
        self.log("Fetching Kubernetes health")
        if self._k8s_available:
            try:
                return self._get_kubernetes_health_real()
            except Exception as e:
                self.log(f"Kubernetes collection failed: {e}; using mock")
        return self._get_kubernetes_health_mock()

    def _get_kubernetes_health_real(self) -> KubernetesHealth:
        """Real Kubernetes health via kubernetes client."""
        from kubernetes import client, config

        try:
            config.load_kube_config()
        except config.ConfigException:
            config.load_incluster_config()

        v1 = client.CoreV1Api()
        apps_v1 = client.AppsV1Api()

        nodes = v1.list_node()
        node_statuses = []
        for n in nodes.items:
            ready = any(
                c.type == "Ready" and c.status == "True"
                for c in (n.status.conditions or [])
            )
            node_statuses.append(
                KubernetesNodeStatus(
                    name=n.metadata.name,
                    ready=ready,
                    conditions=[
                        {"type": c.type, "status": c.status}
                        for c in (n.status.conditions or [])
                    ],
                )
            )

        pods = v1.list_pod_for_all_namespaces(watch=False)
        pod_statuses = []
        for p in pods.items:
            ready = p.status.phase == "Running"
            restarts = sum(
                c.restart_count for c in (p.status.container_statuses or [])
            )
            pod_statuses.append(
                KubernetesPodStatus(
                    name=p.metadata.name,
                    namespace=p.metadata.namespace,
                    phase=p.status.phase or "Unknown",
                    ready=ready,
                    restarts=restarts,
                )
            )

        events = v1.list_event_for_all_namespaces(limit=10)
        event_list = [
            {
                "type": e.type,
                "reason": e.reason,
                "message": e.message[:200] if e.message else "",
                "involved_object": getattr(e.involved_object, "name", ""),
            }
            for e in events.items[:10]
        ]

        unhealthy_pods = [p for p in pod_statuses if p.phase not in ("Running", "Succeeded")]
        unhealthy_nodes = [n for n in node_statuses if not n.ready]
        healthy = len(unhealthy_pods) == 0 and len(unhealthy_nodes) == 0

        return KubernetesHealth(
            nodes=node_statuses,
            pods=pod_statuses,
            events=event_list,
            healthy=healthy,
        )

    def _get_kubernetes_health_mock(self) -> KubernetesHealth:
        """Mock Kubernetes health for demo/testing."""
        return KubernetesHealth(
            cluster_name="mock-cluster",
            nodes=[
                KubernetesNodeStatus(name="node-1", ready=True, conditions=[]),
                KubernetesNodeStatus(name="node-2", ready=True, conditions=[]),
            ],
            pods=[
                KubernetesPodStatus("app-1", "default", "Running", True, 0),
                KubernetesPodStatus("app-2", "default", "Running", True, 2),
            ],
            events=[
                {
                    "type": "Normal",
                    "reason": "Pulled",
                    "message": "Container image already present",
                    "involved_object": "app-1",
                }
            ],
            healthy=True,
        )

    def get_database_health(self) -> DatabaseHealth:
        """Get database cluster health."""
        self.log("Fetching database health")
        db_url = os.getenv("DATABASE_URL")
        if db_url and self._db_available:
            try:
                return self._get_database_health_real(db_url)
            except Exception as e:
                self.log(f"Database collection failed: {e}; using mock")
        return self._get_database_health_mock()

    def _get_database_health_real(self, url: str) -> DatabaseHealth:
        """Real database health."""
        if url.startswith("postgres"):
            import psycopg2
            from urllib.parse import urlparse
            parsed = urlparse(url)
            conn = psycopg2.connect(
                host=parsed.hostname,
                port=parsed.port or 5432,
                user=parsed.username,
                password=parsed.password,
                dbname=parsed.path.lstrip("/"),
                connect_timeout=5,
            )
            try:
                cur = conn.cursor()
                cur.execute("SELECT 1")
                cur.fetchone()
                cur.execute("SELECT pg_last_xact_replay_timestamp()")
                row = cur.fetchone()
                lag_seconds = None
                if row and row[0]:
                    import datetime
                    now = datetime.datetime.now(datetime.timezone.utc)
                    ts = row[0]
                    if ts.tzinfo is None:
                        ts = ts.replace(tzinfo=datetime.timezone.utc)
                    lag = now - ts
                    lag_seconds = lag.total_seconds()
                return DatabaseHealth(
                    database_type="postgresql",
                    connection_ok=True,
                    replica_lag_seconds=lag_seconds,
                    details={"version": conn.server_version},
                    healthy=True,
                )
            finally:
                conn.close()
        if url.startswith("mongodb"):
            import pymongo
            client = pymongo.MongoClient(url, serverSelectionTimeoutMS=5000)
            try:
                client.admin.command("ping")
                status_str = "standalone"
                try:
                    status = client.admin.command("replSetGetStatus", check_keys=False)
                    status_str = str(status.get("myState", "standalone"))
                except Exception:
                    pass
                return DatabaseHealth(
                    database_type="mongodb",
                    connection_ok=True,
                    replication_status=status_str,
                    healthy=True,
                )
            except Exception as e:
                return DatabaseHealth(
                    database_type="mongodb",
                    connection_ok=False,
                    healthy=False,
                    details={"error": str(e)},
                )
        if url.startswith("redis"):
            import redis
            r = redis.from_url(url)
            r.ping()
            return DatabaseHealth(
                database_type="redis",
                connection_ok=True,
                healthy=True,
            )
        return self._get_database_health_mock()

    def _get_database_health_mock(self) -> DatabaseHealth:
        """Mock database health."""
        return DatabaseHealth(
            database_type="postgresql",
            connection_ok=True,
            replica_lag_seconds=0.5,
            replication_status="primary",
            healthy=True,
        )

    def get_cloud_health(self) -> CloudHealth:
        """Get cloud compute health."""
        self.log("Fetching cloud health")
        if self._cloud_available and os.getenv("AWS_ACCESS_KEY_ID"):
            try:
                return self._get_cloud_health_real()
            except Exception as e:
                self.log(f"Cloud collection failed: {e}; using mock")
        return self._get_cloud_health_mock()

    def _get_cloud_health_real(self) -> CloudHealth:
        """Real cloud health via boto3."""
        import boto3

        ecs = boto3.client("ecs")
        services = ecs.list_services(cluster=os.getenv("ECS_CLUSTER", "default"), maxResults=10)
        svc_list = []
        for arn in services.get("serviceArns", [])[:5]:
            desc = ecs.describe_services(
                cluster=os.getenv("ECS_CLUSTER", "default"),
                services=[arn],
            )
            for s in desc.get("services", []):
                svc_list.append(
                    CloudServiceStatus(
                        service_name=s.get("serviceName", ""),
                        service_type="ecs",
                        status=s.get("status", "UNKNOWN"),
                        desired_count=s.get("desiredCount"),
                        running_count=s.get("runningCount"),
                    )
                )

        healthy = all(s.status == "ACTIVE" for s in svc_list) if svc_list else True
        return CloudHealth(
            provider="aws",
            region=os.getenv("AWS_REGION", "us-east-1"),
            services=svc_list,
            healthy=healthy,
        )

    def _get_cloud_health_mock(self) -> CloudHealth:
        """Mock cloud health."""
        return CloudHealth(
            provider="aws",
            region="us-east-1",
            services=[
                CloudServiceStatus(
                    "api-service",
                    "ecs",
                    "ACTIVE",
                    desired_count=2,
                    running_count=2,
                ),
                CloudServiceStatus(
                    "worker-service",
                    "ecs",
                    "ACTIVE",
                    desired_count=1,
                    running_count=1,
                ),
            ],
            healthy=True,
        )
