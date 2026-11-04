import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for raw in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else ():
    if raw.strip() and not raw.startswith("#"):
        key, value = raw.split("=", 1)
        os.environ.setdefault(key, value)


def required(key):
    value = os.getenv(key)
    if not value:
        raise RuntimeError(f"缺少本地配置 {key}")
    return value


def dsn():
    return f"postgresql://aftercare:{required('PGPASSWORD')}@127.0.0.1:15442/aftercare"
