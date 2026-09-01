from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Tuple
import copy
import json


DEFAULT_CONFIG: Dict[str, Any] = {
    "model": {
        "type": "dixon_coles",  # "poisson" or "dixon_coles"
        "rho": {
            "Premier": -0.08,
            "Championship": -0.06,
            "Reserves": -0.08,
        },
    },
    "xg": {
        "base": {
            "Premier": [1.55, 1.25],
            "Championship": [1.45, 1.15],
            "Reserves": [1.55, 1.25],
        },
        "home_advantage": 1.08,
        "strength_mid": 75.0,
        "strength_scale": 35.0,
        "clamp": {
            "home": [0.2, 4.2],
            "away": [0.2, 3.8],
        },
    },
    "noise": {
        "k": 0.06,  # lognormal sigma multiplier; higher => more chaos
    },
    "evolution": {
        "k_elo": 0.50,
        "k_goal": 0.25,
        "home_adv_rating_pts": 2.0,
        "elo_scale": 12.0,
        "bounds": [40.0, 99.0],
    },
    "season_reset": {
        "regress_to_base": 0.15,  # 0..1
        "promoted_delta": -1.0,   # applied to overall/atk/def when promoted
        "relegated_delta": 0.5,   # applied to overall/atk/def when relegated
    },
    "movement": {
        "Premier": {"relegate": 3},
        "Championship": {"auto_promote": 2, "playoff_promote": 1},
        "playoffs": {
            "enabled": True,
            "league": "Championship",
            "places": [3, 4, 5, 6],  # positions in regular table
        },
    },
    "ui": {
        "default_forecast_sims": 2000,
    },
}


def deep_merge(dst: Dict[str, Any], src: Dict[str, Any]) -> Dict[str, Any]:
    """Merge src into dst (recursively)."""
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            deep_merge(dst[k], v)
        else:
            dst[k] = v
    return dst


def coerce_config(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Fill missing keys from defaults, but keep user overrides."""
    merged = copy.deepcopy(DEFAULT_CONFIG)
    deep_merge(merged, cfg or {})
    return merged


def validate_config(cfg: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    model_type = cfg.get("model", {}).get("type")
    if model_type not in {"poisson", "dixon_coles"}:
        errors.append("model.type must be 'poisson' or 'dixon_coles'")

    ha = cfg.get("xg", {}).get("home_advantage")
    if not isinstance(ha, (int, float)) or ha <= 0:
        errors.append("xg.home_advantage must be a positive number")

    st_scale = cfg.get("xg", {}).get("strength_scale")
    if not isinstance(st_scale, (int, float)) or st_scale <= 0:
        errors.append("xg.strength_scale must be a positive number")

    reg = cfg.get("season_reset", {}).get("regress_to_base")
    if not isinstance(reg, (int, float)) or not (0 <= reg <= 1):
        errors.append("season_reset.regress_to_base must be between 0 and 1")

    bounds = cfg.get("evolution", {}).get("bounds")
    if (
        not isinstance(bounds, list)
        or len(bounds) != 2
        or not all(isinstance(x, (int, float)) for x in bounds)
        or bounds[0] >= bounds[1]
    ):
        errors.append("evolution.bounds must be [low, high] with low < high")

    return errors


def to_pretty_json(cfg: Dict[str, Any]) -> str:
    return json.dumps(cfg, indent=2, sort_keys=False)


def from_json(text: str) -> Dict[str, Any]:
    return json.loads(text)
