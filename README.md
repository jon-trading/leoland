# Leoland

Leoland is a rail-network management and football-league simworld. Timetables,
stations, rolling stock, clubs, fixtures, and matchday movement are one
data-backed product rather than separate prototypes.

## Source and runtime

This Git repository is the canonical source. In the Lab parent it is checked out
at `/srv/apps/leoland`.

The current live containers still bind the older deployment copy at
`/srv/leoland/leoland-v1-godot` until an explicit runtime cutover. Database
files, secrets, build output, and Godot-generated state are not source and are
excluded from Git.

## Product surfaces

- `data/universe/` — editable country, region, geography, rail, club, and
  league seeds.
- `engine/`, `play.ts` — the TypeScript turn simulation.
- `app/` — the React/Vite experience shell.
- `django/` — Postgres-backed models, API, management UI, seeding, and
  matchday operations.
- `godot/` — the 3D rail view, reading station coordinates from the API.
- `league_app/` — league scheduling and simulation modules.

## Verify

```bash
npm ci
npm run check
npm run mobile:check
npm run mobile:build
env LEOLAND_DB_PASSWORD_FILE=/path/to/db-password \
    LEOLAND_DJANGO_SECRET_KEY_FILE=/path/to/django-secret \
    docker compose config --quiet
```

Django and Godot runtime checks require their respective dependencies. Source
syntax and seed/model agreement can be checked without touching the live
deployment.

## Run locally

Compose requires file-backed database and Django secrets; copy
`.env.example` to a local `.env` and point both variables at protected files.

```bash
docker compose up --build -d
```

On the Lab host, use the guarded runtime wrapper. It fixes the compatibility
project name, resolves the exact Lab-declared product release, and validates
the protected runtime inputs before Compose runs:

```bash
scripts/ops/compose_leoland_runtime.sh config --quiet
scripts/ops/compose_leoland_runtime.sh up -d
```

The default loopback surfaces are:

- web: `127.0.0.1:39510`
- Postgres: `127.0.0.1:39511`
- Django/API/admin: `127.0.0.1:39512`
