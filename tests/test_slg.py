"""Single-line-to-ground (SLG) faults: inputs, simulation and labels."""
import csv
from dataclasses import replace

import numpy as np
import pytest

from ibr_faultscreen import sequence as sq
from ibr_faultscreen.criteria import default_criteria
from ibr_faultscreen.label import label
from ibr_faultscreen.scenario import FaultSpec, IBRSpec, Scenario, load_scenarios
from ibr_faultscreen.simulate import simulate


def test_faultspec_defaults_and_validation():
    assert FaultSpec(16).kind == "3ph" and FaultSpec(16).x_pu == 1e-4
    f = FaultSpec(16, kind="slg")
    assert f.x_pu == 0.0 and f.r_pu == 0.0 and f.bolted
    assert not FaultSpec(16, kind="slg", x_pu=0.01).bolted
    with pytest.raises(ValueError, match="fault type"):
        FaultSpec(16, kind="2ph")
    with pytest.raises(ValueError, match="cannot be exactly zero"):
        FaultSpec(16, x_pu=0.0)                   # three-phase needs a nonzero shunt


def test_yaml_and_csv_fault_type(tmp_path):
    y = tmp_path / "s.yaml"
    y.write_text("- scenario_id: a\n  fault: {bus: 16, clear_time: 0.1, type: slg}\n"
                 "- scenario_id: b\n  fault: {bus: 16, clear_time: 0.1}\n"
                 "- scenario_id: c\n  fault: {bus: 16, type: SLG, x_pu: 0.01}\n")
    a, b, c = load_scenarios(y)
    assert (a.fault.kind, a.fault.x_pu) == ("slg", 0.0)
    assert (b.fault.kind, b.fault.x_pu) == ("3ph", 1e-4)
    assert (c.fault.kind, c.fault.x_pu) == ("slg", 0.01)
    p = tmp_path / "s.csv"
    with open(p, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["scenario_id", "fault_bus", "clear_time_s", "fault_type"])
        w.writerow(["x1", "16", "0.1", "slg"])
        w.writerow(["x2", "16", "0.1", ""])
    x1, x2 = load_scenarios(p)
    assert x1.fault.kind == "slg" and x2.fault.kind == "3ph"


BASE = Scenario("slg", ibrs=(IBRSpec(2), IBRSpec(3)),
                fault=FaultSpec(16, clear_time=0.1, kind="slg"), t_end=3.0)


@pytest.fixture(scope="module")
def slg_run():
    return simulate(BASE)


def test_slg_run_solves_and_rebuilds_phases(slg_run):
    r = slg_run
    assert r.status == "completed"
    tr = r.traj
    assert tr.slg is not None
    zs = tr.slg["z_shunt"]
    assert zs == pytest.approx(tr.slg["z2_th"] + tr.slg["z0_th"], abs=1e-12)
    on = tr.fault_on()
    assert on.sum() >= 5
    # At the faulted bus the faulted phase (a) is at zero for a bolted SLG fault:
    # Va = V1 + V2 + V0 = V1 - (Z2 + Z0) I1 = 0 with I1 = V1 / (Z2 + Z0).
    va, vb, vc = sq.phase_voltages(*tr.sequence_voltages(16))
    assert np.abs(va[on]).max() < 1e-9
    assert np.abs(vb[on]).min() > 0.5 and np.abs(vc[on]).min() > 0.5
    # outside the fault all three phases equal the positive-sequence voltage
    off = ~on
    for x in (va, vb, vc):
        assert np.allclose(np.abs(x[off]), tr.bus_v(16)[off])


def test_slg_is_milder_than_three_phase_at_the_same_bus(slg_run):
    r3 = simulate(replace(BASE, fault=replace(BASE.fault, kind="3ph", x_pu=1e-4)))
    on = slg_run.traj.fault_on()
    v_slg = slg_run.traj.bus_v(16)[on].mean()
    t3 = r3.traj.t
    on3 = (t3 > 1.0 + 1e-7) & (t3 <= 1.1 + 1e-7)
    v_3ph = np.abs(r3.traj.bus_v(16)[on3]).mean()
    assert v_slg > 0.5 > v_3ph


def test_limit_case_equals_three_phase_fault(monkeypatch):
    """With Z2_th = Z0_th = 0 the SLG shunt is 3 Zf: identical to a three-phase
    fault through 3 Zf."""
    monkeypatch.setattr(sq.SequenceNetworks, "thevenin", lambda self, bus: (0j, 0j))
    sc = Scenario("lim", ibrs=(IBRSpec(2),), t_end=2.0,
                  fault=FaultSpec(16, clear_time=0.1, kind="slg", x_pu=0.003))
    r_slg = simulate(sc, retry=False, bracket=False)
    r_3ph = simulate(replace(sc, fault=replace(sc.fault, kind="3ph", x_pu=0.009)),
                     retry=False, bracket=False)
    assert r_slg.status == r_3ph.status == "completed"
    assert r_slg.traj.slg["z_shunt"] == pytest.approx(0.009j)
    assert np.array_equal(r_slg.traj.t, r_3ph.traj.t)
    assert np.allclose(r_slg.traj.v, r_3ph.traj.v, atol=1e-9)
    assert np.allclose(r_slg.traj.delta, r_3ph.traj.delta, atol=1e-9)


def test_ride_through_basis(slg_run):
    base = default_criteria()
    ln = label(slg_run, replace(base, ride_through_voltage="phase_to_neutral"))
    ll = label(slg_run, replace(base, ride_through_voltage="phase_to_phase"))
    v1 = label(slg_run, replace(base, ride_through_voltage="positive_sequence"))
    for lab in (ln, ll, v1):
        assert lab.rt_ratio is not None
    # the lowest phase-to-neutral voltage is below the positive-sequence voltage, so
    # time used against the low-voltage bands can only grow
    assert ln.rt_ratio >= v1.rt_ratio - 1e-12
    names = [r.detail for r in ln.results if r.name.startswith("ride_through") and r.detail]
    assert any("per-phase L-N" in d for d in names)


def test_phase_check_equals_single_series_check_for_balanced_voltage():
    from ibr_faultscreen.criteria import ride_through_exposure, ride_through_exposure_phases
    env = default_criteria().envelopes[0]
    t = np.linspace(0, 5, 501)
    v = np.where((t > 1) & (t < 1.2), 0.3, 1.0)
    v = np.where((t > 1.2) & (t < 2.5), 1.15, v)
    a = ride_through_exposure(t, v, env)
    b = ride_through_exposure_phases(t, v, v, env)
    assert a.passed == b.passed and a.ratio == pytest.approx(b.ratio)


def test_line_trip_scenarios():
    """A branch at the faulted bus opens at clearing; bad branches are refused."""
    from ibr_faultscreen.case import build_scenario, read_case, trip_candidates
    base = Scenario("t", ibrs=(IBRSpec(2),), t_end=3.0,
                    fault=FaultSpec(16, clear_time=0.15, trip="16-17"))
    sy, _ = build_scenario(base)
    assert sy.tripped_branch == "16-17" and sy.Toggle.n == 1
    assert float(sy.Toggle.t.v[0]) == pytest.approx(1.15)
    with pytest.raises(ValueError, match="does not connect to the faulted bus"):
        build_scenario(replace(base, fault=replace(base.fault, trip="26-29")))
    with pytest.raises(ValueError, match="split the network"):
        build_scenario(replace(base, fault=replace(base.fault, trip="16-19")))
    assert trip_candidates(read_case(), 19) == []
    r0 = simulate(replace(base, fault=replace(base.fault, trip=None)))
    r1 = simulate(base)
    assert r1.tripped == "16-17" and r1.summary()["trip_branch"] == "16-17"
    # a weaker network after clearing: the machines swing further apart
    s0 = np.degrees(np.ptp(r0.traj.delta, axis=1)).max()
    s1 = np.degrees(np.ptp(r1.traj.delta, axis=1)).max()
    assert s1 > s0
    lab = label(r1, default_criteria())
    assert lab.angle_ratio == pytest.approx(lab.angle_max_deg / 180.0)


def _fault_instant(bus):
    """SLG run without IBRs; returns (traj, pre-fault sample, first fault-on sample, nets)."""
    from ibr_faultscreen.case import build_scenario
    sc = Scenario("chk", fault=FaultSpec(bus, clear_time=0.1, kind="slg"), t_end=1.3)
    tr = simulate(sc, retry=False, bracket=False).traj
    sy, _ = build_scenario(sc)
    i_pre = np.flatnonzero(tr.t < 1.0 - 1e-7)[-1]
    i_on = np.flatnonzero(tr.t > 1.0 + 1e-7)[0]
    return tr, i_pre, i_on, sq.build_sequence_networks(sy)


def test_simulated_fault_instant_matches_superposition():
    """Independent check of the shunt in ANDES: with machines behind X''d and loads
    as constant impedance (no IBRs), the first fault-on sample must equal
    V1 = Vpre * Zs / (Z1 + Zs), where Z1 = Z2 for this network."""
    tr, i_pre, i_on, _ = _fault_instant(16)
    k = tr.bus_ids.index(16)
    vpre = tr.v[i_pre, k] * np.exp(1j * tr.a[i_pre, k])
    zs, z2 = tr.slg["z_shunt"], tr.slg["z2_th"]
    sim = tr.v[i_on, k] * np.exp(1j * tr.a[i_on, k])
    assert abs(sim - vpre * zs / (z2 + zs)) < 1e-3


def test_phase_rebuild_matches_direct_three_phase_solve():
    """Independent check of the symmetrical-component rebuild: solve the network
    directly in phase quantities (abc nodal analysis, phase a to ground at bus 16)
    and compare the phase voltages at remote buses at the fault instant."""
    tr, i_pre, i_on, nets = _fault_instant(16)
    a = np.exp(2j * np.pi / 3)
    T = np.array([[1, 1, 1], [1, a * a, a], [1, a, a * a]])       # abc = T (0, 1, 2)
    Ti = np.linalg.inv(T)
    n = len(nets.bus_ids)
    y1, y2, y0 = nets.y2, nets.y2, nets.y0                        # no IBRs: Y1 = Y2
    vpre = tr.v[i_pre] * np.exp(1j * tr.a[i_pre])
    i1 = y1 @ vpre                                                # sources holding the pre-fault state
    Y = np.zeros((3 * n, 3 * n), complex)
    I = np.zeros(3 * n, complex)
    for i in range(n):
        for j in range(n):
            Y[3 * i:3 * i + 3, 3 * j:3 * j + 3] = T @ np.diag([y0[i, j], y1[i, j], y2[i, j]]) @ Ti
        if y0[i, i] == 0:                                         # bus isolated in zero sequence
            Y[3 * i:3 * i + 3, 3 * i:3 * i + 3] += T @ np.diag([1e-9, 0, 0]) @ Ti
        I[3 * i:3 * i + 3] = T @ np.array([0, i1[i], 0])
    k = nets.bus_ids.index(16)
    Y[3 * k, 3 * k] += 1e9                                        # bolted phase a to ground
    V = np.linalg.solve(Y, I)
    for m in (6, 10, 19):
        j = nets.bus_ids.index(m)
        direct = np.abs(V[3 * j:3 * j + 3])
        lo, hi, _, _ = tr.phase_extremes(m)
        assert abs(direct.min() - lo[i_on]) < 1e-3 and abs(direct.max() - hi[i_on]) < 1e-3
