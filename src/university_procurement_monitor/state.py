from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import Notice


def load_state(path: str | Path | None) -> dict[str, dict[str, Any]]:
    if path is None:
        return {}
    state_path = Path(path).expanduser()
    if not state_path.exists():
        return {}
    try:
        raw = json.loads(state_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid state JSON in {state_path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"state file must contain a JSON object: {state_path}")
    notices = raw.get("notices", {})
    if not isinstance(notices, dict):
        raise ValueError(f"state notices must be a JSON object: {state_path}")
    return {
        str(key): value if isinstance(value, dict) else {}
        for key, value in notices.items()
    }


def mark_new(notices: list[Notice], state: dict[str, dict[str, Any]]) -> None:
    for notice in notices:
        notice.is_new = notice.fingerprint not in state


def update_state(
    path: str | Path,
    notices: list[Notice],
    existing: dict[str, dict[str, Any]],
) -> None:
    state_path = Path(path).expanduser()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    merged = dict(existing)
    for notice in notices:
        previous = merged.get(notice.fingerprint, {})
        merged[notice.fingerprint] = {
            "first_seen": previous.get("first_seen", now),
            "last_seen": now,
            "source_id": notice.source_id,
            "title": notice.title,
            "url": notice.url,
            "published_at": notice.published_at,
            "project_code": notice.project_code,
            "deadline": notice.deadline,
        }
    payload = {"version": 1, "notices": merged}
    fd, temp_name = tempfile.mkstemp(
        prefix=f".{state_path.name}.", suffix=".tmp", dir=state_path.parent
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temp_name, state_path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
