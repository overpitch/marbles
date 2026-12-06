"""Filesystem layout. Everything under DATA_DIR is gitignored."""

from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = PIPELINE_DIR.parent
DATA_DIR = PIPELINE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"  # public downloads, cached
RESTRICTED_DIR = DATA_DIR / "restricted"  # registered microdata (DHS, MICS, IPUMS); never shipped
INTERIM_DIR = DATA_DIR / "interim"
BUILD_DIR = DATA_DIR / "build"
LOCK_FILE = PIPELINE_DIR / "sources.lock.json"  # committed: checksums of fetched public files
