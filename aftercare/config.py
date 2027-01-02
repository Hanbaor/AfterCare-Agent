import os
import hmac
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROLE_KEYS = {
    "merchant_catalog": {"PGPASSWORD", "MYSQL_APP_PASSWORD"},
    "worker": {
        "PGPASSWORD",
        "TOOL_TOKEN_SECRET",
        "LLM_BASE_URL",
        "LLM_API_KEY",
        "LLM_MODEL",
        "LLM_ENABLE_THINKING",
        "MODEL_ATTEMPTS",
        "MODEL_TOKENS",
        "MODEL_MIN_INTERVAL",
        "AMAP_API_KEY",
    },
    "mcp_service": {
        "PGPASSWORD",
        "TOOL_TOKEN_SECRET",
        "BRIDGE_SECRET",
        "REFERENCE_SECRET",
        "PUBLIC_ORIGIN",
        "AMAP_API_KEY",
        "TRUST_CF_HEADER",
    },
    "web": {
        "LOCAL_SHOP_DEMO",
        "MODEL_ATTEMPTS",
        "MODEL_TOKENS",
        "PGPASSWORD",
        "TOOL_TOKEN_SECRET",
        "PUBLIC_ORIGIN",
        "LLM_BASE_URL",
        "LLM_MODEL",
        "AMAP_API_KEY",
        "TRUST_CF_HEADER",
    },
    "reference": {"REFERENCE_SECRET", "REFERENCE_RETURNS_ENABLED"},
}
allowed = ROLE_KEYS.get(os.getenv("AFTERCARE_ROLE"))
for raw in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else ():
    if raw.strip() and not raw.startswith("#"):
        key, value = raw.split("=", 1)
        if key == "BRIDGE_SECRET" and (allowed is None or allowed in (ROLE_KEYS["web"], ROLE_KEYS["mcp_service"])):
            os.environ["SHOPPING_KEY"] = hmac.digest(
                value.encode(), b"retail-shopping-v1", "sha256"
            ).hex()
        if key == "LLM_API_KEY" and allowed == ROLE_KEYS["web"] and value:
            os.environ["MODEL_KEY_CONFIGURED"] = "1"
        if allowed is None or key in allowed:
            os.environ.setdefault(key, value)
        else:
            os.environ.pop(key, None)


def required(key):
    value = os.getenv(key)
    if not value:
        raise RuntimeError(f"缺少本地配置 {key}")
    return value


def dsn():
    return f"postgresql://aftercare:{required('PGPASSWORD')}@127.0.0.1:15442/aftercare"
