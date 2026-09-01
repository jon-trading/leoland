from __future__ import annotations

from typing import Any, List, Optional, Sequence, Tuple

import numpy as np


def round_robin_schedule(
    club_ids: Sequence[Any],
    *,
    double_round: bool = True,
    seed: Optional[int] = None,
) -> List[List[Tuple[Any, Any]]]:
    """
    Circle-method round robin scheduler.

    Returns:
      rounds: list of rounds
        each round: list of (home_id, away_id)

    Notes:
      - Handles odd number of teams by adding a BYE.
      - If double_round is True, adds a second half with reversed home/away.
    """
    rng = np.random.default_rng(seed)
    ids = list(club_ids)
    rng.shuffle(ids)

    n = len(ids)
    bye = None
    if n % 2 == 1:
        ids.append(bye)
        n += 1

    half = n // 2
    arr = ids[:]
    rounds: List[List[Tuple[Any, Any]]] = []

    for r in range(n - 1):
        pairs: List[Tuple[Any, Any]] = []
        for i in range(half):
            t1 = arr[i]
            t2 = arr[n - 1 - i]
            if t1 is None or t2 is None:
                continue

            # Alternate home/away by round
            if r % 2 == 0:
                home, away = t1, t2
            else:
                home, away = t2, t1

            pairs.append((home, away))

        rounds.append(pairs)

        # Rotate all but first slot
        arr = [arr[0]] + [arr[-1]] + arr[1:-1]

    if double_round:
        rounds += [[(away, home) for (home, away) in rnd] for rnd in rounds]

    return rounds
