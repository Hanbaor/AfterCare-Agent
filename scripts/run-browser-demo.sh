#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export FONTCONFIG_FILE="$PWD/.runtime/fontconfig/fonts.conf"
mkdir -p .runtime/fontconfig
printf '%s\n' '<fontconfig><include>/etc/fonts/fonts.conf</include><dir>/mnt/c/Windows/Fonts</dir></fontconfig>' > "$FONTCONFIG_FILE"
export QA_ORDER
QA_ORDER=$(uv run --locked python -c 'import sys,json;sys.path.insert(0,"tests");from conftest import fixture_order;o,i=fixture_order("mall");print(json.dumps(dict(order=o,item=i)))')
case "${1:-manual}" in
  manual) node apps/web/tests/demo.mjs ;;
  agent) node apps/web/tests/chat.mjs ;;
  *) echo "Expected manual or agent" >&2; exit 2 ;;
esac
