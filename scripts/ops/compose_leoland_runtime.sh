#!/usr/bin/env bash
set -euo pipefail

runtime_root="/srv/jbase_data/apps/leoland"
runtime_env="${runtime_root}/runtime.env"
required_owner="1000:1000"
required_mode="600"

require_private_file() {
  local path="$1"
  if [[ -L "$path" || ! -f "$path" ]]; then
    printf '%s\n' "Leoland runtime input must be a regular non-symlink file: $path" >&2
    exit 1
  fi
  if [[ "$(stat -c '%u:%g' -- "$path")" != "$required_owner" ]]; then
    printf '%s\n' "Leoland runtime input must be owned by $required_owner: $path" >&2
    exit 1
  fi
  if [[ "$(stat -c '%a' -- "$path")" != "$required_mode" ]]; then
    printf '%s\n' "Leoland runtime input must have mode $required_mode: $path" >&2
    exit 1
  fi
}

require_private_file "$runtime_env"
require_private_file "${runtime_root}/secrets/leoland_db_password"
require_private_file "${runtime_root}/secrets/leoland_django_secret_key"

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
release_environment="$(
  python3 /srv/ops/product_release_identity.py \
    --repo-root /srv \
    --compose-project leoland-v1-godot \
    --shell
)"
eval "$release_environment"
unset release_environment

cd "$repo_root"
exec docker compose --env-file "$runtime_env" "$@"
