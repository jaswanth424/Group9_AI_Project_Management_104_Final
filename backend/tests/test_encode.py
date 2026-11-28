import numpy as np
import pandas as pd

from app.scoring.encode import encode, field_map, unseen_fields


def notebook_apply_encoder(encoder, raw, encode_cols):
    """Copy of notebook cell 7."""
    dummies = encoder.transform(raw[encode_cols])
    dummies = pd.DataFrame(dummies, index=raw.index,
                           columns=encoder.get_feature_names_out(encode_cols))
    numeric = raw.drop(columns=encode_cols).astype(float)
    return pd.concat([numeric, dummies], axis=1)


def test_encode_matches_notebook_apply_encoder(bundle, holdout):
    raw = holdout.features.iloc[:300]
    expected = notebook_apply_encoder(bundle.encoder, raw, bundle.encode_cols)[bundle.feature_columns]
    np.testing.assert_array_equal(encode(bundle, raw), np.asarray(expected))


def test_encode_column_order(bundle, holdout):
    raw = holdout.features.iloc[:50]
    shuffled = raw[list(reversed(raw.columns))]
    np.testing.assert_array_equal(encode(bundle, raw), encode(bundle, shuffled))


def test_field_map_covers_all_columns(bundle):
    fmap = field_map(bundle)
    assert set(fmap) == set(bundle.feature_columns)
    assert set(fmap.values()) == set(bundle.raw_columns)
    assert fmap["number_inpatient"] == "number_inpatient"
    assert fmap["diag_1_category_Mental_Disorders"] == "diag_1_category"
    assert fmap["glipizide_1"] == "glipizide"


def test_unseen_category_scores_and_is_flagged(bundle, holdout):
    raw = holdout.features.iloc[:2].copy()
    raw.loc[raw.index[0], "admission_type"] = "Galactic"
    x = encode(bundle, raw)
    cols = [i for i, c in enumerate(bundle.feature_columns) if c.startswith("admission_type_")]
    assert np.all(x[0, cols] == 0)
    assert unseen_fields(bundle, raw) == [["admission_type"], []]


def test_encode_accepts_string_flags(bundle, holdout):
    """Records coming back from JSON may carry 0/1 flags as strings."""
    raw = holdout.features.iloc[:20]
    as_text = raw.astype({c: str for c in ["glipizide", "other_medications"]})
    np.testing.assert_array_equal(encode(bundle, raw), encode(bundle, as_text))
