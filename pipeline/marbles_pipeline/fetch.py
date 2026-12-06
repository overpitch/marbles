"""Download public source files into data/raw/<source id>/, recording checksums in the lock file."""

from __future__ import annotations

import hashlib
import json
import shutil
import urllib.request
from pathlib import Path

from .paths import LOCK_FILE, RAW_DIR
from .sources import SOURCES, Source


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_lock() -> dict[str, dict[str, str]]:
    return json.loads(LOCK_FILE.read_text()) if LOCK_FILE.exists() else {}


def source_dir(source_id: str) -> Path:
    return RAW_DIR / source_id


def save_lock(lock: dict[str, dict[str, str]]) -> None:
    LOCK_FILE.write_text(json.dumps(dict(sorted(lock.items())), indent=2) + "\n")


def fetch_url(
    key: str, url: str, dest: Path, lock: dict[str, dict[str, str]], *, verbose: bool = True
) -> Path:
    """Download ``url`` to ``dest`` unless cached; check and record its checksum under ``key``."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    expected = lock.get(key, {}).get("sha256")
    if dest.exists():
        digest = _sha256(dest)
        if expected and expected != digest:
            raise RuntimeError(f"{key}: checksum differs from sources.lock.json")
        if verbose:
            print(f"cached   {key}")
    else:
        if verbose:
            print(f"download {key}")
        tmp = dest.with_suffix(dest.suffix + ".part")
        req = urllib.request.Request(url, headers={"User-Agent": "marbles-pipeline"})
        with urllib.request.urlopen(req, timeout=300) as resp, tmp.open("wb") as out:
            shutil.copyfileobj(resp, out, 1 << 20)
        tmp.rename(dest)
        digest = _sha256(dest)
        if expected and expected != digest:
            raise RuntimeError(f"{key}: downloaded file differs from sources.lock.json")
    lock[key] = {"url": url, "sha256": digest, "bytes": str(dest.stat().st_size)}
    return dest


def fetch_source(source: Source, *, verbose: bool = True) -> None:
    lock = load_lock()
    for rf in source.files:
        fetch_url(f"{source.id}/{rf.name}", rf.url, source_dir(source.id) / rf.name, lock,
                  verbose=verbose)  # fmt: skip
    save_lock(lock)


def fetch_all(ids: list[str] | None = None) -> None:
    for sid in ids or list(SOURCES):
        fetch_source(SOURCES[sid])
