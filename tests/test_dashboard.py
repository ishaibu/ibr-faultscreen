"""Dashboard tests: the page is built from the results file only, and its numbers
match the report's."""

import json
import re

from ibr_faultscreen.cli import main
from ibr_faultscreen.dashboard import (band_name, build_dashboard, dashboard_data, exposures,
                                       failure_modes)

RT = ("ride_through:PRC-029-1_Table2_voltage: GENROU_2 (bus 6) voltage in (1.2, 9.99) for "
      "0.017 s > 0 s (cumulative over 10 s); source: NERC")
ROWS = [
    {"scenario_id": "A", "label": "RISKY", "resolution": "", "fault_bus": "16", "n_ibr": "1",
     "ibrs": "2:solar", "clear_time_s": "0.1", "load_scale": "1.0", "ibr_share": "0.1",
     "scr_min": "3.2", "scr_by_ibr": "2@6:3.20", "rt_ratio_max": "inf", "reasons": RT},
    {"scenario_id": "B", "label": "RISKY", "resolution": "confirmed", "fault_bus": "6",
     "n_ibr": "0", "ibrs": "", "clear_time_s": "0.25", "load_scale": "1.0", "ibr_share": "0",
     "scr_min": "99", "rt_ratio_max": "",
     "reasons": "sim_fail: failed | bolted_fault: bolted run failed; milder fault x = 0.001 pu "
                "is already RISKY: angle_separation: max spread 200 deg > 180 deg"},
    {"scenario_id": "C", "label": "RISKY", "resolution": "unresolved", "fault_bus": "6",
     "n_ibr": "0", "ibrs": "", "clear_time_s": "0.15", "load_scale": "1.0", "ibr_share": "0",
     "scr_min": "99", "rt_ratio_max": "",
     "reasons": "sim_fail: failed | bolted_fault: bolted run failed; milder fault x = 0.001 pu "
                "is OK, so the bolted outcome is unknown"},
    {"scenario_id": "D", "label": "OK", "resolution": "", "fault_bus": "16", "n_ibr": "1",
     "ibrs": "2:solar", "clear_time_s": "0.05", "load_scale": "1.0", "ibr_share": "0.1",
     "scr_min": "3.2", "scr_by_ibr": "2@6:3.20", "rt_ratio_max": "0.85", "reasons": ""},
]


def test_reason_parsing():
    assert failure_modes(RT) == "r"
    assert failure_modes(ROWS[1]["reasons"], "confirmed") == "a"      # from the milder fault
    assert failure_modes(ROWS[2]["reasons"], "unresolved") == ""      # unknown, no mode
    (ibr, bus, q, band, t, lim), = exposures(RT)
    assert (ibr, bus, q, band, t, lim) == ("GENROU_2", 6, "voltage", "above 1.2 pu", 0.017, 0.0)
    assert band_name("[0.0, 0.1)") == "below 0.1 pu"
    assert band_name("(1.1, 1.2]") == "1.1–1.2 pu"


def test_data_classes_and_counts():
    d = dashboard_data(ROWS, criteria_source="test")
    cls = [r[6] for r in d["rows"]]
    assert cls == ["R", "C", "U", "O"]
    assert d["rows"][0][11] == 1e9 and d["rows"][3][11] == 0.85      # inf kept as "exposed"
    assert d["rtx"] == [[0, 6, "v", "above 1.2 pu", 0.017, 0.0, "GENROU_2"]]
    assert 6 in d["ibr_hv"] and d["n"] == 4
    assert d["rows"][1][8] is None or d["rows"][1][8] >= 99           # no IBR: no SCR shown


def test_page_is_self_contained(tmp_path):
    out = build_dashboard(ROWS, tmp_path / "d.html", title="T", criteria_source="test")
    html = out.read_text(encoding="utf-8")
    assert "<script src" not in html and "<link" not in html          # works offline
    data = json.loads(re.search(r'<script id="dashdata" type="application/json">(.*?)</script>',
                                html, re.S).group(1))
    assert data["n"] == 4 and data["title"] == "T"
    for view in ("v-overview", "v-map", "v-scen", "v-modes", "v-rt", "v-traj", "v-eac", "v-method"):
        assert f'id="{view}"' in html
    assert "--side:#12304f" in html                                  # navy sidebar


def test_screening_rows(tmp_path):
    rows = [{"scenario_id": "P1", "verdict": "OK", "source": "predicted", "p_risky": "0.01",
             "fault_bus": "4", "n_ibr": "0", "clear_time_s": "0.05", "reasons": "",
             "why": "clear_time_s (+0.10)"},
            {"scenario_id": "P2", "verdict": "predicted RISKY, not yet verified",
             "source": "predicted", "p_risky": "0.9", "fault_bus": "4", "n_ibr": "0",
             "clear_time_s": "0.3", "reasons": ""},
            {"scenario_id": "P3", "verdict": "needs simulation (borderline), not yet verified",
             "source": "predicted", "p_risky": "0.4", "fault_bus": "4", "n_ibr": "0",
             "clear_time_s": "0.2", "reasons": ""}]
    d = dashboard_data(rows)
    assert [r[6] for r in d["rows"]] == ["P", "Q", "N"]
    assert all(r[7] == "" for r in d["rows"])                         # 'why' is not a reason


def test_cli_dashboard(tmp_path, capsys):
    import csv
    src = tmp_path / "results.csv"
    with open(src, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in ROWS for k in r)))
        w.writeheader()
        w.writerows(ROWS)
    out = tmp_path / "o" / "dash.html"
    assert main(["dashboard", str(src), "--out", str(out)]) == 0
    assert out.exists() and "Dashboard:" in capsys.readouterr().out


def test_trajectory_player_adapted():
    # The dashboard reuses the report's player with small changes; this fails
    # loudly if the report's player changes so that they no longer apply.
    from ibr_faultscreen.dashboard import _traj_js
    js = _traj_js()
    assert "eacroot" in js and "trRedraw" in js and "min-width: 1500px" in js


def test_frequency_envelope_exposure_is_ride_through_not_frequency():
    rt_f = ("ride_through:PRC-029-1_Table3_frequency: GENROU_2 (bus 6) frequency in "
            "(61.8, 99.0) for 0.2 s > 0 s (cumulative over 600 s)")
    assert failure_modes(rt_f) == "r"
    assert failure_modes("frequency: max 61.4 Hz > 61 Hz | " + rt_f) == "rf"


def test_solver_hard_needs_enough_faults(tmp_path):
    # one unresolved fault at a bus is 100% unknown, but not evidence of a solver-hard bus
    html = build_dashboard(ROWS, tmp_path / "d.html").read_text(encoding="utf-8")
    assert "hard_min" in html and "function isHard" in html


def test_cli_dashboard_reads_data_card_and_case(tmp_path, capsys):
    import csv
    rows = [dict(r, case="ieee39") for r in ROWS]
    src = tmp_path / "dataset.csv"
    with open(src, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    (tmp_path / "data-card.md").write_text("# Data card\n\n- Criteria file: my_criteria.yaml.\n"
                                           "- Ride-through counting: nested\n", encoding="utf-8")
    out = tmp_path / "o.html"
    assert main(["dashboard", str(src), "--out", str(out), "--note", "<b>x</b>"]) == 0
    data = json.loads(re.search(r'<script id="dashdata" type="application/json">(.*?)</script>',
                                out.read_text(encoding="utf-8"), re.S).group(1))
    assert data["criteria"] == "my_criteria.yaml" and data["counting"] == "nested"
    assert data["note"] == "&lt;b&gt;x&lt;/b&gt;"                      # user text is escaped
    (tmp_path / "data-card.md").unlink()
    assert main(["dashboard", str(src), "--out", str(out)]) == 0
    data = json.loads(re.search(r'<script id="dashdata" type="application/json">(.*?)</script>',
                                out.read_text(encoding="utf-8"), re.S).group(1))
    assert data["criteria"].startswith("criteria not stated")


def test_cli_missing_file_is_a_clear_error(tmp_path, capsys):
    assert main(["dashboard", str(tmp_path / "nope.csv")]) == 2
    assert "file not found" in capsys.readouterr().err


def test_footer_theme_switch_and_settings_chips(tmp_path):
    import ibr_faultscreen
    out = build_dashboard(ROWS, tmp_path / "d.html", criteria_source="test criteria", counting="per_band")
    page = out.read_text("utf-8")
    d = dashboard_data(ROWS, criteria_source="test criteria", counting="per_band")
    assert d["doi"] == ibr_faultscreen.SOFTWARE_DOI and d["dataset_doi"] == ibr_faultscreen.DATASET_DOI
    assert d["author"] == "Shaibu Ibrahim, P.E." and d["license"] == "GPL-3.0-or-later"
    # footer wording (built in the page script) and DOI links
    assert "'Screening only · IBR-FaultScreen v'" in page and "https://doi.org/" in page
    # Auto / Light / Dark switch, remembered in the browser, dark theme by attribute or device
    for t in ("auto", "light", "dark"):
        assert f'data-theme="{t}"' in page
    assert "ibrfs-theme" in page and ":root[data-theme=dark]" in page
    assert ":root:not([data-theme=light])" in page
    # shared result colors of the tool suite
    for c in ("#d92d20", "#dc6803", "#079455"):
        assert c in page
    assert 'id="setchips"' in page and "Find bus" in page


def test_report_footer_and_theme(tmp_path):
    from ibr_faultscreen.report import build_report, footer_line
    f = footer_line("9.9.9")
    assert f.startswith("Screening only · IBR-FaultScreen v9.9.9 · Developed by Shaibu Ibrahim, P.E. · Cite: ")
    assert 'href="https://doi.org/10.5281/zenodo.23290219"' in f
    assert 'href="https://doi.org/10.5281/zenodo.23290449"' in f and "GPL-3.0-or-later" in f
    page = build_report(ROWS, tmp_path / "r.html").read_text("utf-8")
    assert footer_line() in page and 'data-theme="dark"' in page and "fonts.googleapis" not in page


def test_print_keeps_colors_and_skips_empty_views():
    """Print: colors without the browser's background option, light colors even in
    dark mode, no empty pages for views without data, first view on page 1."""
    from ibr_faultscreen import dashboard as dmod
    css = dmod._CSS
    pr = css[css.index("@media print{"):]
    assert "print-color-adjust:exact" in pr
    assert ":root:not(#_print)" in pr
    assert ".view.na{display:none!important}" in pr
    assert "#v-overview{break-before:auto}" in pr
    js = dmod._APP_JS
    assert "classList.toggle('na', !available(v[0]))" in js
    assert "addEventListener('beforeprint', drawAll)" in js


def test_fault_type_and_load_in_dashboard_rows():
    from ibr_faultscreen.dashboard import dashboard_data, run_settings
    rows = [{"scenario_id": "a", "fault_bus": 16, "clear_time_s": 0.1, "load_scale": 0.7,
             "fault_type": "slg", "label": "OK", "status": "completed", "ibrs": ""},
            {"scenario_id": "b", "fault_bus": 16, "clear_time_s": 0.4, "load_scale": 1.1,
             "fault_type": "3ph", "label": "OK", "status": "completed", "ibrs": ""}]
    d = dashboard_data(rows)
    assert [r[14] for r in d["rows"]] == ["S", "3"]
    labels = dict(run_settings(rows))
    assert labels["Fault types"] == "three-phase 1, SLG 1"
    assert labels["Clearing"] == "6–24 cycles"
    assert labels["Load"] == "0.70–1.10 × base"
    assert labels["Sequence data"] == "built-in typical values"


def test_line_trip_and_angle_margin_in_dashboard_rows():
    from ibr_faultscreen.dashboard import dashboard_data, run_settings
    rows = [{"scenario_id": "a", "fault_bus": 16, "clear_time_s": 0.1, "trip_branch": "16-17",
             "angle_ratio": 0.85, "label": "OK", "status": "completed", "ibrs": ""},
            {"scenario_id": "b", "fault_bus": 16, "clear_time_s": 0.1, "trip_branch": "",
             "angle_ratio": 0.4, "label": "OK", "status": "completed", "ibrs": ""}]
    d = dashboard_data(rows)
    assert [r[15] for r in d["rows"]] == ["16-17", ""]
    assert [r[16] for r in d["rows"]] == [0.85, 0.4]
    assert dict(run_settings(rows))["Line trips"] == "1 of 2 faults cleared by opening a branch"
