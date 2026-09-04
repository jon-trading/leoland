# Leoland Runtime Posture v1

## Source and activation

- Canonical source checkout on stackhost1: `/srv/apps/leoland`.
- Canonical Compose file: `/srv/apps/leoland/docker-compose.yml`.
- Stable Compose project name: `leoland-v1-godot`.
- Stable volumes: `leoland-v1-godot_leoland_pgdata` and
  `leoland-v1-godot_leoland_data`.
- Protected runtime inputs live under `/srv/jbase_data/apps/leoland`; they are
  runtime state, never Git source.
- Server-side Compose operations use
  `scripts/ops/compose_leoland_runtime.sh`.

The compatibility project and volume names must not change merely because the
canonical source directory changed. Plain Compose activation that would infer
the project name from a checkout directory is not an authorised deployment
path.

## Current stack

The deployed product consists of:

- PostgreSQL 17 (`db`);
- the Django application/API (`django`);
- the built React/Vite experience served by Nginx (`web`).

The Django and web services run from commit-labelled images built by the
guarded release path. They do not bind the mutable source checkout. PostgreSQL
uses its stable named data volume; Django retains only the product data volume.

The TypeScript simulation, Django models and API, React experience, Godot view,
and tracked universe data are surfaces of this one product repository. They
are not separate products or substitute sources of runtime truth.

## Runtime boundaries

- Web: `127.0.0.1:39510`.
- PostgreSQL diagnostics: `127.0.0.1:39511`.
- Django diagnostics: `127.0.0.1:39512`.
- Public access is through the Lab edge, not a wildcard Django host binding.
- Database and Django secrets are file-backed and must remain outside Git.

Before a deployment, verify the canonical checkout, build the experience,
validate Compose through the wrapper, take a fresh PostgreSQL backup, and
record rollback evidence. A source checkout appearing under `/srv/apps` does
not itself make it live.
