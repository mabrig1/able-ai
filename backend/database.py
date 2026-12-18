"""SQLite connection management, schema creation and lightweight migrations."""

import sqlite3
from contextlib import contextmanager

from backend.config import db_path

SCHEMA_VERSION = "3"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS app_state (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS microdata_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    respondent_id TEXT NOT NULL,
    dataset_source TEXT NOT NULL,
    year INTEGER NOT NULL,
    geopolitical_zone TEXT NOT NULL,
    state TEXT NOT NULL,
    lga_type TEXT NOT NULL,
    age INTEGER NOT NULL,
    sex TEXT NOT NULL,
    wealth_quintile INTEGER NOT NULL,
    wgss_seeing INTEGER NOT NULL,
    wgss_hearing INTEGER NOT NULL,
    wgss_mobility INTEGER NOT NULL,
    wgss_cognition INTEGER NOT NULL,
    wgss_communicating INTEGER NOT NULL,
    wgss_selfcare INTEGER NOT NULL,
    wgss_any_difficulty INTEGER NOT NULL,
    mobile_ownership INTEGER NOT NULL,
    internet_use_12m INTEGER NOT NULL,
    computer_or_at_access INTEGER NOT NULL,
    uploaded_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_micro_zone ON microdata_records(geopolitical_zone);

CREATE TABLE IF NOT EXISTS facility_presets (
    preset_key TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    lga TEXT NOT NULL,
    category TEXT NOT NULL,
    physical INTEGER NOT NULL,
    assistive_tech INTEGER NOT NULL,
    connectivity INTEGER NOT NULL,
    staff_policy INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS facility_audits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    preset_key TEXT,
    facility_name TEXT NOT NULL,
    lga TEXT NOT NULL DEFAULT 'Nsukka LGA, Enugu',
    auditor_name TEXT NOT NULL DEFAULT 'Research Team',
    physical INTEGER NOT NULL CHECK(physical BETWEEN 0 AND 100),
    assistive_tech INTEGER NOT NULL CHECK(assistive_tech BETWEEN 0 AND 100),
    connectivity INTEGER NOT NULL CHECK(connectivity BETWEEN 0 AND 100),
    staff_policy INTEGER NOT NULL CHECK(staff_policy BETWEEN 0 AND 100),
    composite_score INTEGER NOT NULL,
    readiness_tier TEXT NOT NULL,
    priority_recommendation TEXT NOT NULL,
    field_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS research_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'General',
    content TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

# Columns added after v2. Each is applied with ALTER TABLE when missing so an
# existing v2 database keeps its data and gains the new fields.
MIGRATIONS = {
    "facility_audits": [
        ("tier_level", "TEXT NOT NULL DEFAULT 'moderate'"),
        ("weights_json", "TEXT NOT NULL DEFAULT '{\"physical\":0.25,\"assistive_tech\":0.25,\"connectivity\":0.25,\"staff_policy\":0.25}'"),
        ("updated_at", "TEXT"),
    ],
}


@contextmanager
def get_connection():
    conn = sqlite3.connect(str(db_path()), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _apply_migrations(conn: sqlite3.Connection) -> None:
    for table, columns in MIGRATIONS.items():
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        for name, ddl in columns:
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
    # Back-fill tier_level for v2 rows from their stored tier text.
    conn.execute(
        """
        UPDATE facility_audits SET tier_level = CASE
            WHEN readiness_tier LIKE 'Strong%' THEN 'strong'
            WHEN readiness_tier LIKE 'Critical%' THEN 'critical'
            ELSE 'moderate' END
        WHERE tier_level IS NULL OR tier_level = '' OR
              (tier_level = 'moderate' AND readiness_tier NOT LIKE 'Moderate%')
        """
    )
    conn.execute(
        "INSERT INTO app_state (key, value) VALUES ('schema_version', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (SCHEMA_VERSION,),
    )


def init_db() -> None:
    """Create tables, migrate older databases and seed reference data."""
    with get_connection() as conn:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.executescript(SCHEMA_SQL)
        _apply_migrations(conn)

    from backend.seed import seed_defaults

    seed_defaults()
