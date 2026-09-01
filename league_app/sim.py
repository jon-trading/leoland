from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple
import math

import numpy as np


@dataclass
class Ratings:
    overall: float
    attack: float
    defence: float
    consistency: float  # 1..5 (higher = less random)


def clamp(x: float, lo: float, hi: float) -> float:
    return float(min(hi, max(lo, x)))


def strength(rating: float, mid: float, scale: float) -> float:
    """Convert rating into multiplicative strength factor."""
    return math.exp((rating - mid) / scale)


def expected_xg(home: Ratings, away: Ratings, league: str, cfg: dict) -> Tuple[float, float]:
    base_home, base_away = cfg["xg"]["base"].get(league, [1.50, 1.20])
    ha = float(cfg["xg"]["home_advantage"])
    mid = float(cfg["xg"]["strength_mid"])
    scale = float(cfg["xg"]["strength_scale"])

    home_xg = (
        float(base_home)
        * ha
        * strength(home.attack, mid, scale)
        / strength(away.defence, mid, scale)
    )
    away_xg = (
        float(base_away)
        / ha
        * strength(away.attack, mid, scale)
        / strength(home.defence, mid, scale)
    )

    h_lo, h_hi = cfg["xg"]["clamp"]["home"]
    a_lo, a_hi = cfg["xg"]["clamp"]["away"]
    home_xg = clamp(home_xg, float(h_lo), float(h_hi))
    away_xg = clamp(away_xg, float(a_lo), float(a_hi))
    return home_xg, away_xg


def _noisy_lambda(lam: float, consistency: float, cfg: dict, rng: np.random.Generator) -> float:
    c = clamp(float(consistency), 1.0, 5.0)
    sigma = (6.0 - c) * float(cfg["noise"]["k"])
    factor = rng.lognormal(mean=0.0, sigma=sigma)
    return float(lam * factor)


def _poisson_pmf_array(lam: float, max_goals: int) -> np.ndarray:
    ks = np.arange(max_goals + 1)
    # stable-ish poisson pmf
    return np.exp(-lam) * np.power(lam, ks) / np.maximum(1.0, np.array([math.factorial(int(k)) for k in ks]))


def sample_score_poisson(lam: float, mu: float, rng: np.random.Generator) -> Tuple[int, int]:
    return int(rng.poisson(lam)), int(rng.poisson(mu))


def sample_score_dixon_coles(
    lam: float,
    mu: float,
    rho: float,
    rng: np.random.Generator,
    max_goals: int = 10,
) -> Tuple[int, int]:
    """
    Sample score using a Dixon–Coles low-score correlation adjustment.
    Only modifies (0,0), (0,1), (1,0), (1,1).
    """
    lam = max(1e-6, float(lam))
    mu = max(1e-6, float(mu))
    rho = float(rho)

    ph = _poisson_pmf_array(lam, max_goals)
    pa = _poisson_pmf_array(mu, max_goals)

    joint = np.outer(ph, pa)

    # tau adjustments
    # tau(0,0)=1-rho*lam*mu; tau(0,1)=1+rho*lam; tau(1,0)=1+rho*mu; tau(1,1)=1-rho
    joint[0, 0] *= (1.0 - rho * lam * mu)
    joint[0, 1] *= (1.0 + rho * lam)
    joint[1, 0] *= (1.0 + rho * mu)
    joint[1, 1] *= (1.0 - rho)

    joint = np.clip(joint, 0.0, None)
    s = joint.sum()
    if s <= 0:
        return sample_score_poisson(lam, mu, rng)

    joint /= s
    flat = joint.ravel()
    idx = int(rng.choice(flat.size, p=flat))
    h = idx // (max_goals + 1)
    a = idx % (max_goals + 1)
    return int(h), int(a)


def simulate_90_minutes(
    home_xg: float,
    away_xg: float,
    home_consistency: float,
    away_consistency: float,
    league: str,
    cfg: dict,
    rng: np.random.Generator,
) -> Tuple[int, int, float, float]:
    """Returns (home_goals, away_goals, home_xg_used, away_xg_used)."""
    h_lam = _noisy_lambda(home_xg, home_consistency, cfg, rng)
    a_lam = _noisy_lambda(away_xg, away_consistency, cfg, rng)

    if cfg["model"]["type"] == "dixon_coles":
        rho = float(cfg["model"]["rho"].get(league, -0.06))
        hg, ag = sample_score_dixon_coles(h_lam, a_lam, rho, rng)
    else:
        hg, ag = sample_score_poisson(h_lam, a_lam, rng)

    return hg, ag, float(home_xg), float(away_xg)


def simulate_extra_time(
    home_xg: float,
    away_xg: float,
    home_consistency: float,
    away_consistency: float,
    league: str,
    cfg: dict,
    rng: np.random.Generator,
) -> Tuple[int, int]:
    """
    Extra time is 30 minutes; we use a reduced intensity factor.
    """
    factor = 0.25
    hg, ag, _, _ = simulate_90_minutes(
        home_xg * factor,
        away_xg * factor,
        home_consistency,
        away_consistency,
        league,
        cfg,
        rng,
    )
    return int(hg), int(ag)


def simulate_penalties(
    home_overall: float,
    away_overall: float,
    rng: np.random.Generator,
) -> Tuple[int, int]:
    """
    Simulate a penalty shootout with a mild skill effect.
    Returns (pens_home, pens_away).
    """
    diff = float(home_overall) - float(away_overall)
    p_home = clamp(0.72 + diff / 250.0, 0.65, 0.85)
    p_away = clamp(0.72 - diff / 250.0, 0.65, 0.85)

    home = 0
    away = 0

    # first 5 each
    for i in range(5):
        home += int(rng.random() < p_home)
        away += int(rng.random() < p_away)

        # early win check
        if home > away + (4 - i):
            return home, away
        if away > home + (4 - i):
            return home, away

    # sudden death
    while True:
        home_k = int(rng.random() < p_home)
        away_k = int(rng.random() < p_away)
        home += home_k
        away += away_k
        if home_k != away_k:
            return home, away


def update_ratings_after_match(
    home: Ratings,
    away: Ratings,
    home_goals: int,
    away_goals: int,
    home_xg: float,
    away_xg: float,
    cfg: dict,
) -> Tuple[Ratings, Ratings]:
    """
    Evolve ratings:
      - overall: small Elo-style step from W/D/L
      - attack: rewarded for scoring above xG
      - defence: rewarded for conceding below opponent xG
    """
    k_elo = float(cfg["evolution"]["k_elo"])
    k_goal = float(cfg["evolution"]["k_goal"])
    elo_scale = float(cfg["evolution"]["elo_scale"])
    home_adv = float(cfg["evolution"]["home_adv_rating_pts"])
    lo, hi = cfg["evolution"]["bounds"]
    lo = float(lo)
    hi = float(hi)

    if home_goals > away_goals:
        s_home, s_away = 1.0, 0.0
    elif home_goals < away_goals:
        s_home, s_away = 0.0, 1.0
    else:
        s_home, s_away = 0.5, 0.5

    diff = (home.overall - away.overall) + home_adv
    e_home = 1.0 / (1.0 + 10.0 ** (-diff / elo_scale))
    e_away = 1.0 - e_home

    new_home = Ratings(**home.__dict__)
    new_away = Ratings(**away.__dict__)

    new_home.overall += k_elo * (s_home - e_home)
    new_away.overall += k_elo * (s_away - e_away)

    new_home.attack += k_goal * (float(home_goals) - float(home_xg))
    new_away.attack += k_goal * (float(away_goals) - float(away_xg))

    new_home.defence += k_goal * (float(away_xg) - float(away_goals))
    new_away.defence += k_goal * (float(home_xg) - float(home_goals))

    new_home.overall = clamp(new_home.overall, lo, hi)
    new_home.attack = clamp(new_home.attack, lo, hi)
    new_home.defence = clamp(new_home.defence, lo, hi)

    new_away.overall = clamp(new_away.overall, lo, hi)
    new_away.attack = clamp(new_away.attack, lo, hi)
    new_away.defence = clamp(new_away.defence, lo, hi)

    return new_home, new_away
