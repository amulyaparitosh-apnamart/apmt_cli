from __future__ import annotations

import os

CLUSTER_CONTEXT = os.environ.get(
    "APMT_DB_CONTEXT",
    "gke_apna-mart-dev_asia-south1-a_apnamart-dev-uat-cluster",
)
LOCAL_PORT = int(os.environ.get("APMT_DB_PORT", "54391"))
REMOTE_PORT = 6432

PG_USER = os.environ.get("PGUSER", "groot")
PG_PASSWORD = os.environ.get("PGPASSWORD", "grootpass@1234")

PGBOUNCER_SERVICE = os.environ.get("APMT_DB_SERVICE", "svc/pgbouncer")
PGBOUNCER_NAMESPACE = os.environ.get("APMT_DB_NAMESPACE", "postgres")

PID_FILE = "/tmp/apmt-db-tunnel.pid"

ENVIRONMENTS: dict[str, str] = {
    "sd": "supply-dev",
    "su": "supply-uat",
    "cd": "consumer-dev",
    "cu": "consumer-uat",
}

DATABASES: dict[str, str] = {
    "samaan": "samaan",
    "tez": "pos",
    "history": "samaan_history_",
}


def build_db_name(env: str, db: str) -> str:
    """Build the full database name from environment and database choice."""
    return f"{DATABASES[db]}{env}"


def build_connection_uri(env: str, db: str, mask_password: bool = True) -> str:
    """Build a PostgreSQL connection URI."""
    password = "***" if mask_password else PG_PASSWORD
    db_name = build_db_name(env, db)
    return f"postgresql://{PG_USER}:{password}@localhost:{LOCAL_PORT}/{db_name}"
