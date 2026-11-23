#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
umask 077
set -C
{
  printf 'MYSQL_APP_PASSWORD=%s\nTOOL_TOKEN_SECRET=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)"
  printf 'PGPASSWORD=%s\nBRIDGE_SECRET=%s\nREFERENCE_SECRET=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 32)" "$(openssl rand -hex 32)"
  awk -F= '$1 !~ /^(PGPASSWORD|MYSQL_APP_PASSWORD|TOOL_TOKEN_SECRET|BRIDGE_SECRET|REFERENCE_SECRET)$/' .env.example
} > .env
