#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
umask 077
set -C
{
  printf 'MYSQL_APP_PASSWORD=%s\nTOOL_TOKEN_SECRET=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)"
  printf 'PGPASSWORD=%s\nBRIDGE_SECRET=%s\nREFERENCE_SECRET=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" "$(openssl rand -hex 32)"
  printf 'LLM_BASE_URL=\nLLM_API_KEY=\nLLM_MODEL=\nPUBLIC_ORIGIN=http://localhost:8780\nBACKEND=mall\nLOCAL_SHOP_DEMO=1\n'
} > .env
