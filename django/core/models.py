from django.db import models

class Station(models.Model):
    key = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    platforms = models.PositiveIntegerField(default=1)
    pax_per_year_m = models.FloatField(null=True, blank=True)
    depot_tier = models.CharField(max_length=20, choices=[
        ('major', 'Major'), ('large', 'Large'), ('medium', 'Medium'), ('small', 'Small')
    ], default='medium')
    notes = models.TextField(blank=True)
    map_x = models.FloatField(null=True, blank=True)
    map_z = models.FloatField(null=True, blank=True)
    elevation_m = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Region(models.Model):
    """Regions / provinces / towns areas from worldbuild, linked to clubs and rail."""
    key = models.SlugField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    capital = models.CharField(max_length=100, blank=True)
    identity = models.TextField(blank=True)
    club_anchor = models.ForeignKey('Club', on_delete=models.SET_NULL, null=True, blank=True, related_name='anchored_regions')
    trust_tendency = models.PositiveIntegerField(default=50)
    economic_pressure = models.PositiveIntegerField(default=50)
    public_service_pressure = models.PositiveIntegerField(default=50)
    political_temperament = models.CharField(max_length=50, blank=True)
    dominant_issue = models.CharField(max_length=100, blank=True)
    centroid_x = models.FloatField(null=True, blank=True)
    centroid_z = models.FloatField(null=True, blank=True)
    landform = models.CharField(max_length=60, blank=True)
    primary_elevation = models.CharField(max_length=40, blank=True)
    area_km2_approx = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class RollingStock(models.Model):
    cls = models.CharField(max_length=10, unique=True)  # e.g. '100'
    role = models.CharField(max_length=50)
    max_speed_kmh = models.PositiveIntegerField()
    operating_speed_kmh = models.PositiveIntegerField(null=True, blank=True)
    manufacturer = models.CharField(max_length=100)
    typical_train_cars = models.JSONField(default=list)  # e.g. [8,12,16]
    unit_length_cars = models.JSONField(default=list)

    def __str__(self):
        return f"Class {self.cls} ({self.role})"


class ServiceType(models.Model):
    type = models.CharField(max_length=30, unique=True)  # express, intercity etc
    tph = models.PositiveIntegerField()
    typical_formation = models.JSONField(default=list)
    max_speed_kmh = models.PositiveIntegerField()
    stock_class = models.ForeignKey(RollingStock, on_delete=models.PROTECT, related_name='service_types')
    description = models.TextField(blank=True)

    def __str__(self):
        return self.type


class Club(models.Model):
    name = models.CharField(max_length=100, unique=True)
    home_city = models.CharField(max_length=100)
    home_station = models.ForeignKey(Station, on_delete=models.SET_NULL, null=True, blank=True, related_name='clubs')
    region = models.CharField(max_length=50, blank=True)  # legacy / display
    region_obj = models.ForeignKey(Region, on_delete=models.SET_NULL, null=True, blank=True, related_name='clubs')
    identity = models.TextField(blank=True)
    home_advantage = models.FloatField(default=1.0)

    def __str__(self):
        return self.name


class LeagueEntry(models.Model):
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name='league_entries')
    season = models.CharField(max_length=20, default='2026-27')
    played = models.PositiveIntegerField(default=0)
    won = models.PositiveIntegerField(default=0)
    drawn = models.PositiveIntegerField(default=0)
    lost = models.PositiveIntegerField(default=0)
    gf = models.PositiveIntegerField(default=0)
    ga = models.PositiveIntegerField(default=0)
    points = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('club', 'season')
        ordering = ['-points', '-gf']

    def __str__(self):
        return f"{self.club.name} {self.season}"


class TimetableSlot(models.Model):
    """Simple slot for managed timetable"""
    station = models.ForeignKey(Station, on_delete=models.CASCADE)
    service_type = models.ForeignKey(ServiceType, on_delete=models.CASCADE)
    hour = models.PositiveIntegerField()
    consist_size = models.PositiveIntegerField(default=8)
    day_of_week = models.CharField(max_length=10, default='daily')

    class Meta:
        ordering = ['hour']

    def __str__(self):
        return f"{self.service_type} at {self.station} {self.hour}:00"


class Suggestion(models.Model):
    """Place for Leo (and allowed users) to submit notes / suggested improvements."""
    CATEGORY_CHOICES = [
        ('rail_timetable', 'Rail / Timetable / Services'),
        ('football_league', 'Football / League Tables'),
        ('ui_ux', 'UI / UX / Accessibility (neurodiverse-friendly)'),
        ('game_logic', 'Game Logic / Simulation Rules'),
        ('data_seed', 'Data / Seeds / Worldbuilding'),
        ('auth_infra', 'Auth / Infra / Deployment'),
        ('other', 'Other'),
    ]
    STATUS_CHOICES = [
        ('new', 'New'),
        ('in_review', 'In Review'),
        ('accepted', 'Accepted'),
        ('implemented', 'Implemented'),
        ('declined', 'Declined'),
    ]

    title = models.CharField(max_length=200)
    description = models.TextField(help_text="Details, examples, why it matters for Leo/neurodiverse use etc.")
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='other')
    submitted_by = models.EmailField()
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='new')
    admin_notes = models.TextField(blank=True, help_text="Internal notes / follow-up")

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.category}] {self.title} ({self.status})"


class Match(models.Model):
    """Football match result, tied to season/round for the game."""
    season = models.CharField(max_length=20, default='2026-27')
    round = models.PositiveIntegerField()
    home = models.ForeignKey(Club, on_delete=models.CASCADE, related_name='home_matches')
    away = models.ForeignKey(Club, on_delete=models.CASCADE, related_name='away_matches')
    home_goals = models.PositiveIntegerField(null=True, blank=True)
    away_goals = models.PositiveIntegerField(null=True, blank=True)
    home_xg = models.FloatField(null=True, blank=True)
    away_xg = models.FloatField(null=True, blank=True)
    extra_time = models.BooleanField(default=False)
    pens_home = models.PositiveIntegerField(null=True, blank=True)
    pens_away = models.PositiveIntegerField(null=True, blank=True)
    rail_success = models.FloatField(default=0.0, help_text="0-1 from rail plan impact")
    played = models.BooleanField(default=False)
    played_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('season', 'round', 'home', 'away')
        ordering = ['round', 'home']

    def __str__(self):
        score = f"{self.home_goals}-{self.away_goals}" if self.played else "vs"
        return f"R{self.round} {self.home} {score} {self.away}"


class FootballRating(models.Model):
    """Per-club rating state for a canonical football season."""
    season = models.ForeignKey("Season", on_delete=models.CASCADE, related_name="football_ratings")
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="football_ratings")
    overall = models.FloatField()
    attack = models.FloatField()
    defence = models.FloatField()
    consistency = models.FloatField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("season", "club")
        ordering = ["club__name"]


class FootballRatingHistory(models.Model):
    """Rating snapshot written after a played match."""
    season = models.ForeignKey("Season", on_delete=models.CASCADE, related_name="football_rating_history")
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="rating_history")
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="football_rating_history")
    overall = models.FloatField()
    attack = models.FloatField()
    defence = models.FloatField()
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["recorded_at", "id"]


class FootballSimConfig(models.Model):
    """Simulation configuration owned by PostgreSQL, not the legacy SQLite sandbox."""
    season = models.OneToOneField("Season", on_delete=models.CASCADE, related_name="football_sim_config")
    config = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)


class RailPlan(models.Model):
    """Persisted rail plan / allocation for a matchday round (trains stuff in DB)."""
    season = models.CharField(max_length=20, default='2026-27')
    round = models.PositiveIntegerField()
    station = models.ForeignKey(Station, on_delete=models.CASCADE)
    extra_units = models.PositiveIntegerField(default=0)
    stock_class = models.CharField(max_length=10, default='100')
    cars = models.PositiveIntegerField(default=8)
    fans_delivered = models.PositiveIntegerField(default=0)
    crowd_control = models.PositiveIntegerField(default=0, help_text="0-5 level to mitigate congestion")
    platform_priority = models.PositiveIntegerField(default=0, help_text="0-5 extra platforms/staff")
    happiness_impact = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('season', 'round', 'station')

    def __str__(self):
        return f"R{self.round} {self.station} +{self.extra_units} {self.stock_class}x{self.cars}"


class Season(models.Model):
    """Season/year with time passage for career and past data."""
    name = models.CharField(max_length=20, unique=True)  # e.g. '2026-27'
    is_active = models.BooleanField(default=True)
    current_round = models.PositiveIntegerField(default=1)
    total_rounds = models.PositiveIntegerField(default=10)
    start_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return self.name


class Career(models.Model):
    """User career linked to email (from auth), tracks overall game state."""
    user_email = models.EmailField(unique=True)
    current_season = models.ForeignKey(Season, on_delete=models.CASCADE, null=True, blank=True)
    total_score = models.IntegerField(default=0)
    missions_completed = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Career for {self.user_email}"


class Mission(models.Model):
    """Simple mission definition for a round/season."""
    season = models.ForeignKey(Season, on_delete=models.CASCADE)
    round = models.PositiveIntegerField()
    title = models.CharField(max_length=200, default="Deliver fans to home matches")
    description = models.TextField(default="Maximize rail success (fans + happiness) while keeping league competitive.")
    min_fans_total = models.PositiveIntegerField(default=50000)
    min_happiness = models.FloatField(default=0.75)
    target_league_pos = models.PositiveIntegerField(default=3)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('season', 'round')

    def __str__(self):
        return f"{self.season} R{self.round}: {self.title}"
