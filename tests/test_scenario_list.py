"""Running a given scenario list (`dataset --scenarios`) and the explorer list."""

import csv
import importlib.util
from pathlib import Path

from ibr_faultscreen.cli import main

ROOT = Path(__file__).resolve().parents[1]


def _explorer_module():
    spec = importlib.util.spec_from_file_location("explorer_scenarios",
                                                  ROOT / "tools" / "explorer_scenarios.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_explorer_list_covers_every_combination(tmp_path):
    mod = _explorer_module()
    out = tmp_path / "explorer.csv"
    mod.main(["--out", str(out), "--no-trips"])
    with open(out, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 256 * 29 * 9 * 2 == 133632
    assert len({r["scenario_id"] for r in rows}) == len(rows)
    assert {r["load_scale"] for r in rows} == {"1.0"}
    assert {round(float(r["clear_time_s"]) * 60) for r in rows} == {2, 3, 5, 6, 9, 12, 18, 24, 30}
    assert {r["fault_type"] for r in rows} == {"3ph", "slg"}
    assert {r["fault_x_pu"] for r in rows if r["fault_type"] == "slg"} == {"0.0"}
    # three-phase ids are unchanged from the earlier explorer
    assert "E0_b01_c03" in {r["scenario_id"] for r in rows}
    assert max(len([x for x in r["ibrs"].split(";") if x]) for r in rows) == 4
    assert not any("10:" in r["ibrs"] for r in rows)          # the slack is never replaced


def test_dataset_runs_a_scenario_list(tmp_path):
    lst = tmp_path / "list.csv"
    lst.write_text("scenario_id,ibrs,fault_bus,clear_time_s,t_end_s\n"
                   "L1,,16,0.1,2.0\nL2,2:solar,26,0.1,2.0\n", encoding="utf-8")
    out = tmp_path / "run"
    assert main(["dataset", "--scenarios", str(lst), "--workers", "2", "--out", str(out)]) == 0
    with open(out / "dataset.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["scenario_id"] for r in rows] == ["L1", "L2"]
    assert rows[1]["ibrs"] == "2:solar"
    card = (out / "data-card.md").read_text(encoding="utf-8")
    assert "listed in the file `list.csv`" in card and "Latin hypercube" not in card


def test_duplicate_ids_are_refused(tmp_path, capsys):
    lst = tmp_path / "dup.csv"
    lst.write_text("scenario_id,fault_bus\nA,16\nA,26\n", encoding="utf-8")
    # bad input: a plain error message and exit code 2, no traceback
    assert main(["dataset", "--scenarios", str(lst), "--out", str(tmp_path / "x")]) == 2
    assert "must be unique" in capsys.readouterr().err


def test_explorer_line_trips_use_valid_branches():
    """With line trips: one branch per fault bus (none at buses 19 and 20, where
    every branch is needed to keep the network in one piece)."""
    mod = _explorer_module()
    trips = mod.heaviest_trips()
    assert 19 not in trips and 20 not in trips and len(trips) == 27
    from ibr_faultscreen.case import read_case, trip_candidates
    sheets = read_case()
    for bus, t in trips.items():
        assert t in [c[1] for c in trip_candidates(sheets, bus)]
    rows = list(mod.rows(trips))
    assert len(rows) == 256 * 9 * 2 * (29 + 27) == 258048
    assert len({r["scenario_id"] for r in rows}) == len(rows)
