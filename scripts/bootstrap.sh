#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
base=dcaa93b3150352e5044708d7211b5bed0af4509f
src=.runtime/mall-src
mkdir -p .runtime .cache/bge
test -f .env || bash scripts/configure.sh
if [[ ! -d "$src/.git" ]]; then
  git init -q "$src"
  git -C "$src" remote add origin https://github.com/macrozheng/mall.git
  git -C "$src" fetch -q --depth 1 origin "$base"
  git -C "$src" checkout -q "$base"
fi
[[ "$(git -C "$src" rev-parse HEAD)" = "$base" ]]
patch="$PWD/integrations/mall/bridge.patch"
if ! git -C "$src" apply --reverse --check "$patch" 2>/dev/null; then
  upgrade="$PWD/integrations/mall/bridge-display-upgrade.patch"
  policy_upgrade="$PWD/integrations/mall/bridge-policy-upgrade.patch"
  query_upgrade="$PWD/integrations/mall/bridge-query-upgrade.patch"
  if git -C "$src" apply --check "$query_upgrade" 2>/dev/null; then
    git -C "$src" apply "$query_upgrade"
  elif git -C "$src" apply --check "$policy_upgrade" 2>/dev/null; then
    git -C "$src" apply "$policy_upgrade"
    git -C "$src" apply "$query_upgrade"
  elif git -C "$src" apply --check "$upgrade" 2>/dev/null; then
    git -C "$src" apply "$upgrade"
    git -C "$src" apply "$policy_upgrade"
    git -C "$src" apply "$query_upgrade"
  else
    git -C "$src" apply --check "$patch"
    git -C "$src" apply "$patch"
  fi
fi
cp integrations/mall/AfterCareShop.java "$src/mall-portal/src/main/java/com/macro/mall/portal/controller/AfterCareShop.java"
uv run --locked python scripts/catalog-order.py
for file in tokenizer.json onnx/model_quantized.onnx; do
  target=".cache/bge/$(basename "$file")"
  if [[ ! -s "$target" ]]; then
    curl -fL --retry 2 "https://huggingface.co/Xenova/bge-small-zh-v1.5/resolve/75c43b069aac4d136ba6bc1122f995fedcfd2781/$file" -o "$target.tmp"
    mv "$target.tmp" "$target"
  fi
done
uv sync --locked
(cd apps/web && npm ci --no-audit && npm run build)
(cd integrations/dsh && npm ci --no-audit --no-fund)
bash scripts/build-mall.sh
