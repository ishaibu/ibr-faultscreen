"""Model tests on synthetic data: fast, and the truth is known."""

import numpy as np
import pandas as pd
import pytest

from ibr_faultscreen.features import FEATURES
from ibr_faultscreen.model import (RuleBaseline, evaluate_models, load_bundle, model_check,
                                   threshold_for_recall, train_final, write_model_card)


def synthetic(n=600, seed=0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({f: rng.random(n) for f in FEATURES})
    df["clear_time_s"] = 0.05 + 0.25 * rng.random(n)
    df["scr_min"] = 0.8 + 6 * rng.random(n)
    df["n_ibr"] = rng.integers(0, 5, n)
    df["fault_bus"] = rng.integers(1, 30, n)
    # truth: a smooth interaction a single rule cannot capture exactly
    z = 18 * (df["clear_time_s"] - 0.17) + 1.5 * (2.5 - df["scr_min"]) * (df["n_ibr"] > 1) \
        + 2 * (df["inertia_h_s"] - 0.5)
    df["risky"] = (z + 0.3 * rng.standard_normal(n) > 0).astype(int)
    return df


def test_threshold_for_recall():
    p = np.array([0.1, 0.2, 0.3, 0.9, 0.8, 0.4])
    y = np.array([0, 1, 0, 1, 1, 1])
    t = threshold_for_recall(p, y, 0.75)
    assert ((p >= t) & (y == 1)).sum() / y.sum() >= 0.75


def test_rule_baseline_fits():
    df = synthetic()
    X = df[list(FEATURES)].to_numpy(float)
    r = RuleBaseline().fit(X, df["risky"].to_numpy(), 0.9)
    assert 0.05 <= r.t_star <= 0.3 and "clearing time" in r.describe()


@pytest.fixture(scope="module")
def report():
    return evaluate_models(synthetic(), recall_target=0.9, n_splits=4)


def test_grouped_evaluation(report):
    assert report["split"].startswith("GroupKFold by fault bus")
    for m in report["models"].values():
        assert m["tp"] + m["fp"] + m["fn"] + m["tn"] == report["n"]
    ok, msg = model_check(report)
    assert ok, msg                            # GBM beats the rule on this interaction
    assert report["extrapolation"] is not None


def test_final_model_save_load_explain(tmp_path, report):
    df = synthetic()
    b = train_final(df, "gbm", recall_target=0.9, n_splits=4, report=report)
    assert 0 < b.threshold < 1 and b.importance[0][0] in FEATURES
    path = b.save(tmp_path / "m.joblib")
    b2 = load_bundle(path)
    x = df[list(FEATURES)].to_numpy(float)
    assert np.allclose(b.predict_proba(x[:5]), b2.predict_proba(x[:5]))
    risky_row = x[np.argmax(b.predict_proba(x))]
    why = b.explain(risky_row)
    assert why and all(d > 0 for _f, d in why)
    card = write_model_card(b, tmp_path / "card.md").read_text(encoding="utf-8")
    assert "Model check" in card and "Permutation importance" in card


def test_study_effort_and_unknown_scoring():
    df = synthetic()
    unknown = synthetic(n=60, seed=5)
    rep = evaluate_models(df, recall_target=0.9, n_splits=4, unknown=unknown)
    g = rep["models"]["gbm"]
    shares = [e["flagged_share"] for e in g["effort"]]
    assert [e["recall_target"] for e in g["effort"]] == [0.90, 0.95, 0.99]
    assert shares == sorted(shares)                   # more recall costs more simulations
    assert g["unknown_scored"] == 60 and 0 <= g["unknown_flagged_share"] <= 1


def test_solver_failure_rates():
    from ibr_faultscreen.model import solver_failure_rates
    df = pd.DataFrame({"fault_bus": [5, 5, 5, 5, 7],
                       "status": ["sim_fail", "sim_fail", "completed", "stopped_angle", "completed"],
                       "resolution": ["unresolved", "confirmed", "", "", ""]})
    r = solver_failure_rates(df)
    assert r[5] == {"n": 4, "unknown": 1, "rate": 0.25} and r[7]["unknown"] == 0


def test_candidate_models_and_comparison():
    """The 0.5.0 candidates fit, score in 0..1, and the comparison applies its rule."""
    from ibr_faultscreen.model import CANDIDATE_NAMES, compare_models
    df = synthetic(n=240, seed=3)
    df["flag_angle_unstable"] = ((df["clear_time_s"] > 0.2) & (df["risky"] == 1)).astype(int)
    df["flag_ride_through_exposure"] = ((df["risky"] == 1)
                                        & (df["flag_angle_unstable"] == 0)).astype(int)
    df["flag_voltage_recovery_fail"] = 0
    df["flag_frequency_violation"] = 0
    df["rt_ratio_max"] = np.where(df["flag_ride_through_exposure"] == 1, 1.5, 0.4)
    cmp = compare_models(df, repeats=2, models=("gbm",) + CANDIDATE_NAMES, progress=lambda m: None)
    for name in CANDIDATE_NAMES:
        s = cmp["summary"][name]
        assert 0.5 < s["auc"]["mean"] <= 1.0, name
        assert 0.0 <= s["effort_95"]["mean"] <= 1.0
        assert name in cmp["decision"]
    assert cmp["default"] in ("gbm",) + CANDIDATE_NAMES


def test_old_dataset_uses_old_feature_set():
    from ibr_faultscreen.features import FEATURES_V04
    from ibr_faultscreen.model import features_for
    df = synthetic(n=50)
    assert features_for(df) == FEATURES
    assert features_for(df.drop(columns=["z0_th_pu"])) == FEATURES_V04


def test_default_recall_target_is_099():
    # 0.95 caught only 89.7% of RISKY cases on the exhaustive explorer grid; 0.99 caught 98.1%.
    import inspect
    from ibr_faultscreen import model, screen
    from ibr_faultscreen.cli import build_parser
    assert model.DEFAULT_RECALL_TARGET == 0.99
    assert inspect.signature(screen.screen).parameters["borderline"].default == 0.0
    p = build_parser()
    assert p.parse_args(["train", "d.csv"]).recall == 0.99
    assert p.parse_args(["screen", "--model", "m.joblib"]).borderline == 0.0
