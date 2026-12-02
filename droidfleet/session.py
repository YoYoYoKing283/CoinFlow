"""拟人会话持久化：跨命令保持同一"人"的随机状态与疲劳度。"""
from __future__ import annotations

import hashlib
import os
import pickle
import tempfile
from pathlib import Path
from typing import Optional

from droidfleet.human import HumanProfile

STATE_DIR = Path.home() / ".droidfleet" / "state"
STATE = STATE_DIR / "human_session.pkl"
LEGACY = Path("/tmp/soda_human_state.pkl")


def _state_path() -> Path:
    serial = os.environ.get("ADB_SERIAL") or os.environ.get("ANDROID_SERIAL")
    if not serial:
        return STATE
    key = hashlib.sha256(serial.encode("utf-8")).hexdigest()[:24]
    return STATE_DIR / f"human_session-{key}.pkl"


def _read(path: Path) -> Optional[dict]:
    if not path.exists():
        return None
    try:
        with path.open("rb") as handle:
            return pickle.load(handle)
    except Exception:
        return None


def load(app: str | None = None) -> HumanProfile:
    path = _state_path()
    blob = _read(path) or (_read(LEGACY) if path == STATE else None)
    if blob is None:
        return HumanProfile.new(app=app)
    profile = HumanProfile.new(seed=blob["seed"], app=app)
    profile.started = blob["started"]
    profile.rng.setstate(blob["rng"])
    profile._liked_last = blob["liked_last"]
    return profile


def save(profile: HumanProfile) -> None:
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = {
        "seed": profile.rng.random(),
        "started": profile.started,
        "rng": profile.rng.getstate(),
        "liked_last": profile._liked_last,
    }
    with tempfile.NamedTemporaryFile(mode="wb", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            pickle.dump(blob, handle)
            handle.close()
            os.replace(temporary, path)
        finally:
            handle.close()
            temporary.unlink(missing_ok=True)


def reset() -> None:
    path = _state_path()
    path.unlink(missing_ok=True)
    if path == STATE:
        LEGACY.unlink(missing_ok=True)
