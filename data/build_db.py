"""Build data/cohort.db: the small synthetic records the read tools look up.

Every name below is invented. No real learner, email address, phone number or
account detail is stored. Re-running the script rebuilds the file from scratch.

    python data/build_db.py
"""

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("cohort.db")

LEARNERS = [
    # learner_id, name, attendance_pct, qc_avg, qc_failed_count, last_failed_qc,
    # qc_retakes_used, extensions_used, max_extensions, mentor_review_done,
    # excused_absences_used, status
    ("L-1001", "Juniper Vale", 92.0, 84.0, 0, None, 0, 0, 1, 1, 0, "active"),
    ("L-1002", "Rowan Ashby", 88.5, 78.0, 0, None, 0, 0, 1, 0, 1, "active"),
    ("L-1003", "Marlo Fenwick", 84.0, 66.0, 1, "QC4", 0, 0, 1, 0, 0, "active"),
    ("L-1004", "Sasha Imber", 81.0, 74.0, 0, None, 0, 0, 1, 1, 2, "active"),
    ("L-1005", "Tobin Rook", 72.5, 70.0, 1, "QC4", 0, 0, 1, 1, 1, "active"),
    ("L-1006", "Indira Coyle", 90.0, 88.0, 0, None, 0, 1, 1, 1, 0, "active"),
    ("L-1007", "Wren Halloway", 85.0, 71.0, 1, "QC4", 0, 0, 1, 1, 0, "on_hold"),
    ("L-1008", "Corin Blythe", 86.0, 69.0, 1, "QC4", 0, 0, 1, 1, 0, "active"),
    ("L-1009", "Ilse Moraine", 83.0, 75.0, 0, None, 0, 0, 1, 1, 3, "active"),
    ("L-1010", "Dex Arbuckle", 79.6, 77.0, 0, None, 0, 0, 1, 1, 0, "active"),
    ("L-1011", "Quill Larkspur", 87.0, 63.0, 2, "QC5", 2, 0, 1, 1, 0, "active"),
    ("L-1012", "Bram Oakhurst", 95.0, 91.0, 0, None, 0, 0, 1, 1, 0, "active"),
]

CHECKPOINTS = [
    # checkpoint_id, title, kind, due_date, is_hard_cutoff, extension_allowed
    ("W09-LAB", "Week 9 LangChain & prompts lab", "lab", "2026-12-11", 0, 1),
    ("W10-LAB", "Week 10 LangGraph lab", "lab", "2026-12-18", 0, 1),
    ("W11-LAB", "Week 11 multi-agent patterns lab", "lab", "2026-12-22", 0, 1),
    ("P2-PR-REVIEW", "P2 reviewed and merged pull request per member", "project", "2026-12-23", 0, 0),
    ("P1-SHOWCASE", "Project 1 showcase", "showcase", "2026-12-04", 1, 0),
    ("P2-SHOWCASE", "Project 2 showcase", "showcase", "2026-12-24", 1, 0),
    ("QC3", "QC3 Data fundamentals & Gen AI fundamentals", "qc", "2026-11-13", 1, 0),
    ("QC4", "QC4 AI/ML fundamentals, TensorFlow & vector databases", "qc", "2026-12-10", 1, 0),
    ("QC5", "QC5 LangChain, LangGraph & agentic AI", "qc", "2026-12-23", 1, 0),
]


def build(path: Path = DB_PATH) -> None:
    path.unlink(missing_ok=True)
    with sqlite3.connect(path) as con:
        con.executescript(
            """
            CREATE TABLE learners (
                learner_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                attendance_pct REAL NOT NULL,
                qc_avg REAL NOT NULL,
                qc_failed_count INTEGER NOT NULL,
                last_failed_qc TEXT,
                qc_retakes_used INTEGER NOT NULL,
                extensions_used INTEGER NOT NULL,
                max_extensions INTEGER NOT NULL,
                mentor_review_done INTEGER NOT NULL,
                excused_absences_used INTEGER NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('active', 'on_hold', 'withdrawn'))
            );
            CREATE TABLE checkpoints (
                checkpoint_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                kind TEXT NOT NULL CHECK (kind IN ('lab', 'project', 'showcase', 'qc')),
                due_date TEXT NOT NULL,
                is_hard_cutoff INTEGER NOT NULL,
                extension_allowed INTEGER NOT NULL
            );
            """
        )
        con.executemany(f"INSERT INTO learners VALUES ({','.join('?' * 12)})", LEARNERS)
        con.executemany(f"INSERT INTO checkpoints VALUES ({','.join('?' * 6)})", CHECKPOINTS)
    print(f"Wrote {len(LEARNERS)} learners and {len(CHECKPOINTS)} checkpoints to {path}")


if __name__ == "__main__":
    build()
