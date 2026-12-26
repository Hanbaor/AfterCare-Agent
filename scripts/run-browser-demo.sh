#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ -z "${FONTCONFIG_FILE:-}" ]]; then
  export FONTCONFIG_FILE="$PWD/.runtime/fontconfig/fonts.conf"
  mkdir -p .runtime/fontconfig
  {
    printf '<fontconfig>\n'
    if [[ -f /etc/fonts/fonts.conf ]]; then
      printf '  <include>/etc/fonts/fonts.conf</include>\n'
    fi
    if [[ -d /mnt/c/Windows/Fonts ]]; then
      printf '  <dir>/mnt/c/Windows/Fonts</dir>\n'
    fi
    if [[ -n "${AFTERCARE_FONT_DIR:-}" && -d "${AFTERCARE_FONT_DIR}" ]]; then
      printf '  <dir>%s</dir>\n' "$AFTERCARE_FONT_DIR"
    fi
    printf '</fontconfig>\n'
  } > "$FONTCONFIG_FILE"
fi
export QA_ORDER
QA_ORDER=$(uv run --locked python -c 'import sys,json;sys.path.insert(0,"tests");from conftest import fixture_order;o,i=fixture_order("mall");print(json.dumps(dict(order=o,item=i)))')
case "${1:-manual}" in
  manual) node apps/web/tests/demo.mjs ;;
  agent) node apps/web/tests/chat.mjs ;;
  *) echo "Expected manual or agent" >&2; exit 2 ;;
esac
