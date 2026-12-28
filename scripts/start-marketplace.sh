#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .runtime

if [[ "${CODESPACES:-}" == true ]]; then
  export PUBLIC_ORIGIN="https://${CODESPACE_NAME:?}-8780.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:?}"
  export LOCAL_SHOP_DEMO=0
fi

for attempt in {1..30}; do
  if docker info >/dev/null 2>&1; then break; fi
  sleep 2
done
docker info >/dev/null
docker compose version

# A rebuilt development container can retain the workspace but lose its Docker volumes.
fingerprint=$(git ls-files -z -- apps/web integrations scripts/bootstrap.sh scripts/build-mall.sh \
  scripts/catalog-order.py pyproject.toml uv.lock | xargs -0 sha256sum | sha256sum)
if [[ ! -f .env || ! -s apps/web/dist/index.html || ! -d apps/web/node_modules ||
      ! -s .runtime/mall-src/mall-portal/target/mall-portal-1.0-SNAPSHOT.jar ||
      ! -s .runtime/mall-src/mall-admin/target/mall-admin-1.0-SNAPSHOT.jar ||
      ! -s .cache/bge/model_quantized.onnx || ! -s .cache/bge/tokenizer.json ||
      ! -f .runtime/marketplace-build || "$(cat .runtime/marketplace-build)" != "$fingerprint" ]]; then
  bash scripts/bootstrap.sh
  printf '%s\n' "$fingerprint" > .runtime/marketplace-build
fi

uv run --locked aftercare up --backend mall
uv run --locked python - <<'PY'
from aftercare.dataset import connect, seed_mall
from aftercare.db import db, seed_accounts
from aftercare.public_catalog import seed_curated_merchants_and_images, seed_marketplace_activity
from aftercare.catalog_attributes import backfill

with db() as connection:
    accounts = connection.execute("SELECT count(*) AS n FROM account").fetchone()["n"]
with connect() as mall, mall.cursor() as cursor:
    cursor.execute("SELECT count(*) FROM pms_brand WHERE id=83099")
    catalog = cursor.fetchone()[0]
if not accounts and not catalog:
    seed_mall()
    backfill()
    seed_accounts()
    store_ids = seed_curated_merchants_and_images()
    seed_marketplace_activity(store_ids)
elif not accounts or not catalog:
    raise SystemExit("两处数据库的初始化状态不一致，请先核对数据卷和备份。")
PY
if [[ "${EXPAND_CATALOG:-0}" == "1" ]]; then
  uv run --locked python scripts/expand_catalog_v2.py
fi
curl --fail --silent --show-error --max-time 20 http://127.0.0.1:8780/api/catalog/browse \
  | uv run --locked python -c 'import json, sys; print("在售商品", json.load(sys.stdin)["total"])'
printf 'CC Shop %s\n' "${PUBLIC_ORIGIN:-http://localhost:8780}"
