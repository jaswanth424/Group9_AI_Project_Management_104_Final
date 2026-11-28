"""Turn cleaned 32-field records into the model's 110 columns, in training order."""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from .artifacts import ModelBundle


def _numeric_categories(bundle: ModelBundle) -> dict[str, bool]:
    return {col: np.issubdtype(np.asarray(cats).dtype, np.number)
            for col, cats in zip(bundle.encode_cols, bundle.encoder.categories_)}


def _prepare(bundle: ModelBundle, raw: pd.DataFrame) -> pd.DataFrame:
    """Check the fields are present and give each one the type the encoder learned."""
    missing = [c for c in bundle.raw_columns if c not in raw.columns]
    if missing:
        raise ValueError(f"Record is missing fields: {', '.join(missing)}")
    df = raw[bundle.raw_columns].copy()
    numeric_cats = _numeric_categories(bundle)
    for col in bundle.encode_cols:
        if numeric_cats[col]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        else:
            df[col] = df[col].astype(str)
    return df


def encode(bundle: ModelBundle, raw: pd.DataFrame) -> np.ndarray:
    """Same construction as notebook apply_encoder, then reordered to feature_columns."""
    df = _prepare(bundle, raw)
    with warnings.catch_warnings():
        # Unseen categories become all zeros, as in training. unseen_fields() reports them.
        warnings.filterwarnings("ignore", message="Found unknown categories")
        encoded = bundle.encoder.transform(df[bundle.encode_cols])
    dummies = pd.DataFrame(encoded, index=df.index,
                           columns=bundle.encoder.get_feature_names_out(bundle.encode_cols))
    numeric = df.drop(columns=bundle.encode_cols).astype(float)
    full = pd.concat([numeric, dummies], axis=1)
    return np.asarray(full[bundle.feature_columns], dtype=np.float64)


_FIELD_MAPS: dict[int, dict[str, str]] = {}


def _build_field_map(bundle: ModelBundle) -> dict[str, str]:
    mapping: dict[str, str] = {}
    drop_idx = bundle.encoder.drop_idx_
    for i, col in enumerate(bundle.encode_cols):
        cats = bundle.encoder.categories_[i]
        dropped = None if drop_idx is None else drop_idx[i]
        for j, cat in enumerate(cats):
            if dropped is not None and j == dropped:
                continue
            mapping[f"{col}_{cat}"] = col
    for col in bundle.raw_columns:
        if col not in bundle.encode_cols:
            mapping[col] = col
    unknown = set(bundle.feature_columns) - set(mapping)
    if unknown:
        raise ValueError(f"Could not trace feature columns to fields: {sorted(unknown)[:5]}")
    return {c: mapping[c] for c in bundle.feature_columns}


def field_map(bundle: ModelBundle) -> dict[str, str]:
    """Each of the model's feature columns, mapped to the input field it came from."""
    key = id(bundle.encoder)
    if key not in _FIELD_MAPS:
        _FIELD_MAPS[key] = _build_field_map(bundle)
    return _FIELD_MAPS[key]


def unseen_fields(bundle: ModelBundle, raw: pd.DataFrame) -> list[list[str]]:
    """For each row, the categorical fields whose value the encoder never saw in training."""
    df = _prepare(bundle, raw)
    flags = []
    for col, cats in zip(bundle.encode_cols, bundle.encoder.categories_):
        flags.append((col, ~df[col].isin(list(cats)).to_numpy()))
    return [[col for col, mask in flags if mask[r]] for r in range(len(df))]
