"""Read only dashboard API for the orchestration-track plugin.

Mounted by the dashboard host at /api/plugins/orchestration-track/.
Standalone testable: only fastapi and the standard library are used.
No POST/PUT/DELETE routes — fully read only.

Data model (Kanban-mapped):

  jobs       -> [{id, owner, state, gate, proof}]
  notes      -> [{id, title, category, status, severity, date, owner}]
  seatStatuses -> [{seat, state, lastActive, activeJob}]

The source JSON path is set via ORCHESTRATION_TRACK_SOURCE_PATH env var
(defaults to <data root>/euphoria/orchestration-track/snapshot.json, then to
the mistake-ledger seed.json which contains checks (jobs) and mistakes
(notes).  No file exists yet with a dedicated orchestration-track static
snapshot carrying jobs/notes/seatStatuses at top-level keys; empty tables
are returned only when neither source exists.)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter

router = APIRouter()

DEFAULT_DATA_ROOT = Path.home() / "euphoria-v2" / "work" / "spaces-plugins-2026-12-21" / "data"


def data_root() -> Path:
    """Single data root: SPACES_DATA_DIR, else the staging home's data/ dir."""
    override = os.environ.get("SPACES_DATA_DIR")
    return Path(override) if override else DEFAULT_DATA_ROOT


DEFAULT_SNAPSHOT = data_root() / "euphoria" / "orchestration-track" / "snapshot.json"
MISTAKE_LEDGER_SEED = data_root() / "euphoria" / "spaces" / "mistake-ledger" / "seed.json"


def _snapshot_path() -> Path:
    override = os.environ.get("ORCHESTRATION_TRACK_SOURCE_PATH")
    if override:
        return Path(override)
    if DEFAULT_SNAPSHOT.exists():
        return DEFAULT_SNAPSHOT
    # No dedicated snapshot shipped; fall back to the mistake-ledger seed so
    # the page shows real job/note rows instead of empty tables.
    if MISTAKE_LEDGER_SEED.exists():
        return MISTAKE_LEDGER_SEED
    return DEFAULT_SNAPSHOT


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Mapping helpers
# ---------------------------------------------------------------------------

def _map_job(check: dict) -> dict[str, Any]:
    """Map a mistake-ledger `checks` entry to a Kanban job card."""
    return {
        "id": check.get("id"),
        "owner": check.get("job"),
        "state": check.get("passed", False),
        "gate": check.get("jobType", ""),
        "proof": "",
    }


def _map_note(mistake: dict) -> dict[str, Any]:
    """Map a mistake-ledger `mistakes` entry to an audit note."""
    return {
        "id": mistake.get("id"),
        "title": mistake.get("title", ""),
        "category": mistake.get("category", ""),
        "status": mistake.get("status", ""),
        "severity": mistake.get("severity", ""),
        "date": mistake.get("date", ""),
        "owner": mistake.get("owner", ""),
    }


def _build_empty_tables() -> dict[str, Any]:
    """Return empty typed lists when no static snapshot exists."""
    return {
        "jobs": [],
        "notes": [],
        "seatStatuses": [],
    }


def _load_source_data() -> dict[str, Any]:
    """Load data from the configured snapshot or seed file.

    Tries the static snapshot first (top-level jobs/notes/seatStatuses),
    then falls back to reading the mistake-ledger seed.json which has
    checks (→ jobs) and mistakes (→ notes).  No seatStatuses can be
    derived without additional kanban DB access.
    """
    spath = _snapshot_path()

    # Attempt static snapshot
    raw = _read_json(spath)
    if isinstance(raw, dict):
        # If it's a proper orchestration-track snapshot
        if "jobs" in raw and "notes" in raw and "seatStatuses" in raw:
            return {k: raw[k] for k in ("jobs", "notes", "seatStatuses")}
        # Fallback: maybe mistake-ledger seed.json was pointed here
        checks = raw.get("checks", [])
        mistakes = raw.get("mistakes", [])
        return {
            "jobs": [_map_job(c) for c in checks if isinstance(c, dict)],
            "notes": [_map_note(m) for m in mistakes if isinstance(m, dict)],
            "seatStatuses": [],
        }

    # No snapshot found — empty tables
    return _build_empty_tables()


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/summary")
def summary() -> dict[str, Any]:
    """GET /api/plugins/orchestration-track/summary — counts only."""
    data = _load_source_data()
    return {
        "ok": True,
        "readonly": True,
        "data_path": str(_snapshot_path()),
        "counts": {
            "jobs": len(data["jobs"]),
            "notes": len(data["notes"]),
            "seatStatuses": len(data["seatStatuses"]),
        },
        "empty": not bool(data["jobs"]) and not bool(data["notes"]),
    }


@router.get("/items")
def items() -> dict[str, Any]:
    """GET /api/plugins/orchestration-track/items — full typed lists."""
    data = _load_source_data()
    return {
        "ok": True,
        "readonly": True,
        "jobs": data["jobs"],
        "notes": data["notes"],
        "seatStatuses": data["seatStatuses"],
    }


@router.get("/health")
def health() -> dict[str, Any]:
    """GET /api/plugins/orchestration-track/health — service health."""
    spath = _snapshot_path()
    present = spath.exists()
    try:
        if present:
            _read_json(spath)
            data_ok = True
        else:
            data_ok = False
    except Exception:
        data_ok = False

    return {
        "ok": True,
        "readonly": True,
        "snapshot_path": str(spath),
        "snapshot_present": present,
        "data_valid": data_ok,
    }
