from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.models import (
    Club,
    FootballRating,
    FootballSimConfig,
    LeagueEntry,
    Match,
    Season,
)
from league_app.config import DEFAULT_CONFIG
from league_app.schedule import round_robin_schedule


SEASON_NAME = "2026-27"

# Preserved initial values from the legacy SQLite football sandbox.
# These are rating seeds only; SQLite fixture/campaign identity is not imported.
INITIAL_RATINGS = {
    "Northhaven Mariners": (78.0, 76.0, 75.0, 3.5),
    "Leograd Assembly": (82.0, 80.0, 78.0, 4.0),
    "Greenfold Forest": (74.0, 72.0, 80.0, 4.2),
    "Southwatch Forge": (76.0, 78.0, 70.0, 3.0),
    "Frostmere Lights": (71.0, 68.0, 75.0, 3.8),

    # Riverglass was added after the five-club SQLite sandbox.
    # Use the simulator's neutral fallback as an explicit initial policy.
    "Riverglass United": (75.0, 74.0, 74.0, 3.5),
}


class Command(BaseCommand):
    help = (
        "Bootstrap canonical PostgreSQL football state. "
        "Does not import legacy SQLite fixture IDs or campaign rows."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--check",
            action="store_true",
            help="Validate prerequisites and report intended state without writing.",
        )

    def handle(self, *args, **options):
        check_only = options["check"]

        clubs = list(Club.objects.order_by("id"))
        club_names = {club.name for club in clubs}
        expected_names = set(INITIAL_RATINGS)

        missing = expected_names - club_names
        unexpected = club_names - expected_names

        if missing:
            raise CommandError(
                "Missing canonical clubs: " + ", ".join(sorted(missing))
            )

        if unexpected:
            raise CommandError(
                "Unexpected clubs require explicit rating policy: "
                + ", ".join(sorted(unexpected))
            )

        self.stdout.write(f"season={SEASON_NAME}")
        self.stdout.write(f"clubs={len(clubs)}")

        rounds = round_robin_schedule(
            [club.id for club in clubs],
            double_round=True,
            seed=1,
        )
        fixture_count = sum(len(rnd) for rnd in rounds)

        self.stdout.write(f"rounds={len(rounds)}")
        self.stdout.write(f"fixtures={fixture_count}")

        if len(clubs) != 6:
            raise CommandError(f"Expected 6 canonical clubs, got {len(clubs)}")

        if len(rounds) != 10 or fixture_count != 30:
            raise CommandError(
                f"Expected 10 rounds / 30 fixtures, got "
                f"{len(rounds)} rounds / {fixture_count} fixtures"
            )

        if check_only:
            self.stdout.write(self.style.SUCCESS("CHECK PASSED; no writes performed"))
            return

        with transaction.atomic():
            season, _ = Season.objects.update_or_create(
                name=SEASON_NAME,
                defaults={
                    "is_active": True,
                    "current_round": 1,
                    "total_rounds": len(rounds),
                },
            )

            FootballSimConfig.objects.update_or_create(
                season=season,
                defaults={"config": DEFAULT_CONFIG},
            )

            for club in clubs:
                overall, attack, defence, consistency = INITIAL_RATINGS[club.name]

                FootballRating.objects.update_or_create(
                    season=season,
                    club=club,
                    defaults={
                        "overall": overall,
                        "attack": attack,
                        "defence": defence,
                        "consistency": consistency,
                    },
                )

                LeagueEntry.objects.update_or_create(
                    club=club,
                    season=SEASON_NAME,
                    defaults={},
                )

            # Bootstrap must never overwrite an already-started canonical season.
            if Match.objects.filter(season=SEASON_NAME).exists():
                existing = Match.objects.filter(season=SEASON_NAME).count()
                if existing != fixture_count:
                    raise CommandError(
                        f"Existing canonical fixture set has {existing} rows; "
                        f"expected {fixture_count}. Refusing to rewrite it."
                    )
            else:
                by_id = {club.id: club for club in clubs}
                rows = []

                for round_number, pairs in enumerate(rounds, start=1):
                    for home_id, away_id in pairs:
                        rows.append(
                            Match(
                                season=SEASON_NAME,
                                round=round_number,
                                home=by_id[home_id],
                                away=by_id[away_id],
                            )
                        )

                Match.objects.bulk_create(rows)

        self.stdout.write(
            self.style.SUCCESS(
                "PostgreSQL football state bootstrapped: "
                f"{len(clubs)} clubs, {len(rounds)} rounds, {fixture_count} fixtures"
            )
        )
