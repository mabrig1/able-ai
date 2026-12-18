"""SQLite database initialization and connection helpers for AccessUA Nigeria."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "accessua.db"


def get_db_path() -> Path:
    custom = os.environ.get("ACCESSUA_DB_PATH")
    path = Path(custom) if custom else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def get_connection():
    conn = sqlite3.connect(str(get_db_path()))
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


def init_db() -> None:
    """Create tables if they do not exist and seed baseline reference data."""
    with get_connection() as conn:
        conn.executescript(
            """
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
        )

    from backend.seed import seed_defaults
    seed_defaults()
