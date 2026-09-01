#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
npm run mobile:build

docker compose -f docker-compose.web.yml up -d

docker ps --filter name=leoland-web --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
