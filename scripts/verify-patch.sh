#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
root="$PWD"
scratch=$(mktemp -d)
git -C .runtime/mall-src archive dcaa93b3150352e5044708d7211b5bed0af4509f | tar -x -C "$scratch"
(cd "$scratch" && git apply --check "$root/integrations/mall/bridge.patch" && git apply "$root/integrations/mall/bridge.patch" && git apply --reverse --check "$root/integrations/mall/bridge.patch")
echo 'dcaa93b clean archive -> git apply --check -> apply -> reverse check: passed'
