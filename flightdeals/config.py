import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(path=None):
    path = Path(path) if path else ROOT / "config.toml"
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    cfg.setdefault("legs", [])
    cfg.setdefault("budget", {})
    cfg.setdefault("scoring", {})
    # Separate searches (e.g. configs/hawaii.toml) get their own dashboard and state files.
    cfg["_name"] = "" if path.resolve() == (ROOT / "config.toml").resolve() else path.stem
    return cfg


def load_env():
    """Read KEY=VALUE lines from .env (if present) into os.environ."""
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
