"""PostgreSQL connections and per-property write ordering."""

import os
from pathlib import Path

import psycopg


def connect(rows=None):
    password = Path(os.environ["HOTEL_DB_PASSWORD_FILE"]).read_text().strip()
    return psycopg.connect(
        host=os.environ["HOTEL_DB_HOST"], port=os.getenv("HOTEL_DB_PORT", "5432"),
        dbname=os.getenv("HOTEL_DB_NAME", "hotel"), user="hotel",
        password=password, connect_timeout=4, autocommit=True, row_factory=rows,
        options="-c statement_timeout=5000",
    )


def lock_workflow(db):
    # Allocate replay cursors in commit order, including across harness replicas.
    db.execute("SELECT pg_advisory_xact_lock(619882619540271016)")


def bind_property(db, property_id):
    """Pin an initialized database to its configured property under the workflow lock."""
    db.execute("""CREATE TABLE IF NOT EXISTS workflow_property (
        singleton BOOLEAN PRIMARY KEY CHECK (singleton), property_id TEXT NOT NULL
    )""")
    db.execute("INSERT INTO workflow_property VALUES(TRUE,%s) ON CONFLICT DO NOTHING", (property_id,))
    stored = db.execute("SELECT property_id FROM workflow_property WHERE singleton").fetchone()
    if stored["property_id"] != property_id:
        raise RuntimeError("Database is bound to a different hotel property")
