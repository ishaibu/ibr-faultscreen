"""Sequence networks for single-line-to-ground (SLG) faults.

The two-bus case is worked by hand in docs/verification.md (section "SLG fault,
two-bus hand calculation"); the numbers here are the ones in that section.
"""
import math

import numpy as np
import pytest

from ibr_faultscreen import sequence as sq


def two_bus():
    """Source at bus 0 (Z1 = Z2 = j0.1, Z0 = j0.05 pu), line 0-1
    (Z1 = 0.01 + j0.1, Z0 = 3 Z1). Fault at bus 1."""
    line1 = sq.Series(0, 1, 0.01 + 0.1j)
    line0 = sq.Series(0, 1, 3 * (0.01 + 0.1j))
    y1 = sq.ybus(2, [line1], [(0, 1 / 0.1j)])
    y0 = sq.ybus(2, [line0], [(0, 1 / 0.05j)])
    return y1, y0


def test_two_bus_thevenin_matches_hand_calculation():
    y1, y0 = two_bus()
    z1 = sq.impedance_column(y1, 1)[1]
    z0 = sq.impedance_column(y0, 1)[1]
    assert z1 == pytest.approx(0.01 + 0.2j, abs=1e-12)
    assert z0 == pytest.approx(0.03 + 0.35j, abs=1e-12)


def test_two_bus_slg_current_and_phase_voltages():
    z1 = z2 = 0.01 + 0.2j
    z0 = 0.03 + 0.35j
    zs = sq.slg_shunt(z2, z0)
    i1 = 1.0 / (z1 + zs)                       # positive-sequence current into the shunt
    assert i1 == pytest.approx(0.088496 - 1.327434j, abs=1e-6)
    assert 3 * abs(i1) == pytest.approx(3.991141, abs=1e-6)      # phase-a fault current, pu
    v1, v2, v0 = 1 - z1 * i1, -z2 * i1, -z0 * i1
    va, vb, vc = sq.phase_voltages(v1, v2, v0)
    assert abs(va) == pytest.approx(0.0, abs=1e-12)              # faulted phase at 0 (bolted)
    assert abs(vb) == pytest.approx(1.103822, abs=1e-6)
    assert abs(vc) == pytest.approx(1.124459, abs=1e-6)
    # with Z1 = Z2 the healthy phase-to-phase voltage is unchanged: Vb - Vc = -j sqrt(3) (V1 - V2)
    assert abs(vb - vc) / math.sqrt(3) == pytest.approx(1.0, abs=1e-12)
    lnmin, lnmax, llmin, llmax = sq.phase_extremes(v1, v2, v0)
    assert lnmin == pytest.approx(0.0, abs=1e-12)
    assert lnmax == pytest.approx(1.124459, abs=1e-6)
    assert llmin == pytest.approx(0.637292, abs=1e-6)
    assert llmax == pytest.approx(1.0, abs=1e-12)


def test_shunt_reduces_to_three_phase_fault_when_z2_z0_are_zero():
    assert sq.slg_shunt(0, 0, 0.002 + 0.01j) == pytest.approx(3 * (0.002 + 0.01j))
    assert sq.slg_shunt(0.01j, 0.02j, 0) == pytest.approx(0.03j)


def test_balanced_voltages_have_equal_phases():
    lnmin, lnmax, llmin, llmax = sq.phase_extremes(0.9 * np.exp(0.3j), 0, 0)
    for x in (lnmin, lnmax, llmin, llmax):
        assert x == pytest.approx(0.9)


def test_no_ground_path_raises():
    y0 = sq.ybus(2, [sq.Series(0, 1, 0.1j)], [])           # no shunt to ground
    with pytest.raises(ValueError, match="no path to ground"):
        sq.impedance_column(y0, 1)


def test_isolated_buses_get_zero_transfer_impedance():
    # bus 2 is not connected to bus 0/1 in this network
    y = sq.ybus(3, [sq.Series(0, 1, 0.1j)], [(0, 1 / 0.05j), (2, 1 / 0.1j)])
    col = sq.impedance_column(y, 1)
    assert col[2] == 0
    assert col[1] == pytest.approx(0.15j)


def test_sequence_data_file_rejects_unknown_keys(tmp_path):
    p = tmp_path / "seq.yaml"
    p.write_text("line_x0_over_x1: 3\nline_x0_ovr_x1: 2\n")
    with pytest.raises(ValueError, match="unknown sequence-data key"):
        sq.load_sequence_data(p)


def test_sequence_data_validation(tmp_path):
    p = tmp_path / "seq.yaml"
    p.write_text("line_x0_over_x1: -1\n")
    with pytest.raises(ValueError, match="line_x0_over_x1"):
        sq.load_sequence_data(p)
    p.write_text("step_up_transformer: wye\n")
    with pytest.raises(ValueError, match="step_up_transformer"):
        sq.load_sequence_data(p)
    p.write_text("line_x0_over_x1: 2.5\n")
    d = sq.load_sequence_data(p)
    assert d.line_x0_over_x1 == 2.5 and d.source == "seq.yaml"


def test_default_sequence_data_matches_dataclass_defaults():
    d = sq.load_sequence_data()
    ref = sq.SequenceData()
    assert {k: v for k, v in d.as_dict().items() if k != "source"} == \
           {k: v for k, v in ref.as_dict().items() if k != "source"}


def test_ieee39_thevenin_values():
    """Regression values for bus 16 and bus 22 (base case, default sequence data).
    Independent recheck: tools/check_sequence_pandapower.py agrees with pandapower's
    IEC 60909 calculation to better than 1e-6 % on all 29 load buses."""
    from ibr_faultscreen.case import build_system, read_case, remove_events
    s = read_case()
    remove_events(s)
    net = sq.build_sequence_networks(build_system(s))
    z2, z0 = net.thevenin(16)
    assert z2 == pytest.approx(0.0018 + 0.0091j, abs=1e-4)
    assert z0 == pytest.approx(0.0014 + 0.0205j, abs=1e-4)
    z2, z0 = net.thevenin(22)
    assert z0.imag < z2.imag            # bus 22 is next to a step-up transformer: X0 < X2
    with pytest.raises(ValueError, match="no zero-sequence path"):
        net.thevenin(30)                # generator terminal, behind the delta winding
