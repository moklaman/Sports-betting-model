from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
EXTERNAL = DATA / "external"
REPORTS = ROOT / "reports"


def ensure(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
