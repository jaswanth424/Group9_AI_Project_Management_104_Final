"""Share the held-out rows between sites. Each row is used at most once (plan Section 5.5)."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def build_pools(n_rows: int, seed: int, sizes: dict[int, int],
                keep: Sequence[int] | None = None) -> dict[int, list[int]]:
    """Disjoint, shuffled row lists per site. Sizes shrink in proportion if the file is too small.

    `keep` limits the pools to those row numbers (the adult medical wards take patients aged 20 and over).
    """
    rows = np.arange(n_rows) if keep is None else np.asarray(list(keep))
    total = sum(sizes.values())
    if total > len(rows):
        sizes = {site: (size * len(rows)) // total for site, size in sizes.items()}
    order = np.random.default_rng(seed).permutation(rows)
    pools, start = {}, 0
    for site in sorted(sizes):
        pools[site] = [int(r) for r in order[start:start + sizes[site]]]
        start += sizes[site]
    return pools
