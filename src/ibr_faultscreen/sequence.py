"""Negative- and zero-sequence networks for single-line-to-ground (SLG) faults.

ANDES is a positive-sequence simulator: its Fault model is a three-phase shunt.
An SLG fault is represented in the positive-sequence network by the standard
symmetrical-component equivalent (see any power system analysis textbook on
unbalanced faults): a shunt at the faulted bus k equal to

    Z_shunt = Z2_th + Z0_th + 3 Zf

where Z2_th and Z0_th are the negative- and zero-sequence Thevenin impedances
seen at bus k and Zf is the fault impedance. The positive-sequence current that
flows into that shunt is the sequence current of the SLG fault (I1 = I2 = I0),
so rotor angles, frequency and positive-sequence voltages follow from the
ordinary simulation. With Z2_th = Z0_th = 0 the shunt reduces to 3 Zf, which is
a three-phase fault through 3 Zf (a unit test checks this).

While the fault is on, the phase voltages at any bus m are rebuilt from the
three sequence voltages (Fortescue):

    V1m  from the simulation
    V2m = -Z2(m, k) I1,   V0m = -Z0(m, k) I1,   I1 = V1k / Z_shunt
    Va = V1 + V2 + V0,  Vb = a^2 V1 + a V2 + V0,  Vc = a V1 + a^2 V2 + V0

where Z(m, k) are transfer impedances (entries of the inverse of the sequence
admittance matrix) and a = 1 at 120 degrees. Phase a is the faulted phase.
After the fault is cleared the network is balanced again and every phase
voltage equals the positive-sequence voltage.

The sequence networks are built from the positive-sequence case data with the
assumptions in data/sequence_data.yaml (replaceable by the user).

Limits (stated in the README and on every report): IBRs inject no negative-
sequence current (the WECC generic models are positive-sequence only); phase-
locked-loop behavior under unbalance and electromagnetic transients are not
represented. SLG results are a screening estimate.
"""

from __future__ import annotations

import functools
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import yaml

A = np.exp(2j * np.pi / 3)            # the operator a = 1 at 120 degrees

STEP_UP_OPTIONS = ("delta_gen_side_grounded_wye_hv", "open")
OTHER_XFMR_OPTIONS = ("grounded_wye_both", "open")


@dataclass(frozen=True)
class SequenceData:
    line_r0_over_r1: float = 3.0
    line_x0_over_x1: float = 3.0
    line_b0_over_b1: float = 0.6
    machine_x2_over_xd2: float = 1.0
    step_up_transformer: str = "delta_gen_side_grounded_wye_hv"
    other_transformers: str = "grounded_wye_both"
    direct_machine_x0_over_x2: float = 1.0
    shunts_grounded: bool = True
    source: str = "package default (data/sequence_data.yaml)"

    def __post_init__(self):
        for name in ("line_r0_over_r1", "line_x0_over_x1", "line_b0_over_b1",
                     "machine_x2_over_xd2", "direct_machine_x0_over_x2"):
            v = getattr(self, name)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not np.isfinite(v) or v < 0:
                raise ValueError(f"sequence data: {name} must be a number >= 0, got {v!r}")
        for name in ("line_x0_over_x1", "machine_x2_over_xd2", "direct_machine_x0_over_x2"):
            if getattr(self, name) == 0:
                raise ValueError(f"sequence data: {name} must be greater than zero")
        if self.step_up_transformer not in STEP_UP_OPTIONS:
            raise ValueError(f"sequence data: step_up_transformer must be one of {STEP_UP_OPTIONS}")
        if self.other_transformers not in OTHER_XFMR_OPTIONS:
            raise ValueError(f"sequence data: other_transformers must be one of {OTHER_XFMR_OPTIONS}")
        if not isinstance(self.shunts_grounded, bool):
            raise ValueError("sequence data: shunts_grounded must be true or false")

    def as_dict(self) -> dict:
        return asdict(self)


_FIELDS = {f for f in SequenceData.__dataclass_fields__ if f != "source"}


def load_sequence_data(path: str | Path | None = None) -> SequenceData:
    """Read a sequence-data YAML file (None: the package default)."""
    if path is None:
        return _default_sequence_data()
    path = Path(path)
    d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(d, dict):
        raise ValueError(f"{path.name}: sequence data must be a mapping of names to values")
    unknown = sorted(set(d) - _FIELDS)
    if unknown:
        raise ValueError(f"{path.name}: unknown sequence-data key(s) {unknown}; "
                         f"allowed: {sorted(_FIELDS)}")
    return SequenceData(**d, source=str(path.name))


@functools.lru_cache(maxsize=1)
def _default_sequence_data() -> SequenceData:
    from importlib.resources import files
    text = files("ibr_faultscreen").joinpath("data", "sequence_data.yaml").read_text("utf-8")
    d = yaml.safe_load(text) or {}
    return SequenceData(**{k: v for k, v in d.items() if k in _FIELDS})


# ---------------------------------------------------------------- generic network

@dataclass(frozen=True)
class Series:
    """A pi-model branch between buses i and j (positions 0..n-1).

    z: series impedance; b: total shunt susceptance (split half at each end);
    tap, phi: off-nominal ratio and phase shift on the i side (ANDES convention).
    """
    i: int
    j: int
    z: complex
    b: float = 0.0
    tap: float = 1.0
    phi: float = 0.0


def ybus(n: int, series: list[Series], shunts: list[tuple[int, complex]]) -> np.ndarray:
    """Dense bus admittance matrix with the same branch model as ANDES's Line."""
    y = np.zeros((n, n), dtype=complex)
    for br in series:
        y12 = 1.0 / br.z
        ysh = 1j * br.b / 2
        m = br.tap * np.exp(1j * br.phi)
        y[br.i, br.i] += (y12 + ysh) / br.tap ** 2
        y[br.i, br.j] -= y12 / np.conj(m)
        y[br.j, br.i] -= y12 / m
        y[br.j, br.j] += y12 + ysh
    for i, ysh in shunts:
        y[i, i] += ysh
    return y


def _connected_to_ground(y: np.ndarray, start: int) -> np.ndarray:
    """Buses connected to `start` through nonzero off-diagonal entries."""
    n = y.shape[0]
    seen = np.zeros(n, bool)
    stack = [start]
    seen[start] = True
    while stack:
        i = stack.pop()
        for j in np.flatnonzero(np.abs(y[i]) > 0):
            if not seen[j]:
                seen[j] = True
                stack.append(j)
    return np.flatnonzero(seen)


def impedance_column(y: np.ndarray, k: int) -> np.ndarray:
    """Column k of Z = Y^-1 (transfer impedances to bus k).

    Only the part of the network electrically connected to bus k is solved;
    buses outside it (for example generator terminals behind a delta winding in
    the zero-sequence network) get 0. Raises ValueError when the connected part
    has no path to ground (the impedance seen at k is infinite).
    """
    part = _connected_to_ground(y, k)
    sub = y[np.ix_(part, part)]
    e = np.zeros(len(part), dtype=complex)
    e[list(part).index(k)] = 1.0
    try:
        col = np.linalg.solve(sub, e)
    except np.linalg.LinAlgError:
        raise ValueError("no path to ground in this sequence network at the fault bus") from None
    if not np.all(np.isfinite(col)) or np.linalg.cond(sub) > 1e14:
        raise ValueError("no path to ground in this sequence network at the fault bus")
    out = np.zeros(y.shape[0], dtype=complex)
    out[part] = col
    return out


def slg_shunt(z2_th: complex, z0_th: complex, zf: complex = 0.0) -> complex:
    """Positive-sequence shunt that represents an SLG fault: Z2 + Z0 + 3 Zf."""
    return complex(z2_th) + complex(z0_th) + 3 * complex(zf)


def phase_voltages(v1, v2, v0):
    """Phase voltages (a, b, c) from sequence voltages; arrays broadcast."""
    v1, v2, v0 = (np.asarray(x, dtype=complex) for x in (v1, v2, v0))
    return (v1 + v2 + v0, A * A * v1 + A * v2 + v0, A * v1 + A * A * v2 + v0)


def phase_extremes(v1, v2, v0):
    """Per-phase extremes of a set of sequence voltages, as PRC-029 note 5 asks:
    (min L-N, max L-N, min L-L, max L-L), all in pu of the nominal phase-to-
    neutral (L-N) or phase-to-phase (L-L) voltage respectively."""
    va, vb, vc = phase_voltages(v1, v2, v0)
    ln = np.abs(np.stack([va, vb, vc]))
    ll = np.abs(np.stack([va - vb, vb - vc, vc - va])) / np.sqrt(3)
    return ln.min(axis=0), ln.max(axis=0), ll.min(axis=0), ll.max(axis=0)


# ---------------------------------------------------------------- ANDES adapter

@dataclass
class SequenceNetworks:
    bus_ids: list
    y2: np.ndarray
    y0: np.ndarray
    data: SequenceData
    notes: list

    def pos(self, bus) -> int:
        try:
            return self.bus_ids.index(bus)
        except ValueError:
            raise ValueError(f"bus {bus!r} is not in the case") from None

    def thevenin(self, bus) -> tuple[complex, complex]:
        """(Z2_th, Z0_th) at `bus`, pu on the system base."""
        k = self.pos(bus)
        z2 = impedance_column(self.y2, k)[k]
        try:
            z0 = impedance_column(self.y0, k)[k]
        except ValueError:
            raise ValueError(f"bus {bus!r} has no zero-sequence path to ground with the "
                             "sequence data used, so an SLG fault there draws no current "
                             "(an ungrounded point); choose another bus or change the "
                             "transformer connections") from None
        return complex(z2), complex(z0)

    def transfer(self, fault_bus) -> tuple[np.ndarray, np.ndarray]:
        """Columns Z2(:, k) and Z0(:, k) for fault bus k (one value per bus)."""
        k = self.pos(fault_bus)
        return impedance_column(self.y2, k), impedance_column(self.y0, k)


def _vals(model, name):
    return np.asarray(getattr(model, name).v, dtype=float)


def build_sequence_networks(system, data: SequenceData | None = None) -> SequenceNetworks:
    """Build the negative- and zero-sequence admittance matrices for an ANDES
    System after its power flow (loads use the power-flow voltage)."""
    data = data or load_sequence_data()
    bus_ids = list(system.Bus.idx.v)
    n = len(bus_ids)
    pos = {b: i for i, b in enumerate(bus_ids)}
    notes = []

    # Generator terminal buses: synchronous machines still in the case and IBRs.
    machines = []                       # (bus position, ra, xd2) system base
    for name in ("GENROU", "GENSAL"):
        g = getattr(system, name, None)
        if g is not None and g.n:
            u = _vals(g, "u")
            for b, ra, x2, on in zip(g.bus.v, _vals(g, "ra"), _vals(g, "xd2"), u):
                if on:
                    machines.append((pos[b], ra, x2))
    g = getattr(system, "GENCLS", None)
    if g is not None and g.n:
        for b, ra, x1, on in zip(g.bus.v, _vals(g, "ra"), _vals(g, "xd1"), _vals(g, "u")):
            if on:
                machines.append((pos[b], ra, x1))
                notes.append(f"GENCLS at bus {b}: X2 taken as xd1 (classical model)")
    ibr_buses = set()
    reg = getattr(system, "REGCA1", None)
    if reg is not None and reg.n:
        ibr_buses = {pos[b] for b, on in zip(reg.bus.v, _vals(reg, "u")) if on}
    gen_buses = {m[0] for m in machines} | ibr_buses

    L = system.Line
    on = _vals(L, "u")
    r, x, b, tap, phi = (_vals(L, k) for k in ("r", "x", "b", "tap", "phi"))
    trans = _vals(L, "trans") if hasattr(L, "trans") else np.zeros(L.n)
    i_s = [pos[v] for v in L.bus1.v]
    j_s = [pos[v] for v in L.bus2.v]
    for extra in ("g", "g1", "b1", "g2", "b2"):
        if np.any(np.abs(_vals(L, extra)) > 0):
            notes.append(f"line parameter {extra} is not used by the sequence networks")

    series2, series0, shunt0 = [], [], []
    xfmr_at = {}
    for idx in range(L.n):
        if on[idx] and trans[idx]:
            for p in (i_s[idx], j_s[idx]):
                xfmr_at[p] = xfmr_at.get(p, 0) + 1
    for idx in range(L.n):
        if not on[idx]:
            continue
        i, j = i_s[idx], j_s[idx]
        z1 = complex(r[idx], x[idx])
        # Negative sequence: same as positive; a phase shift has the opposite sign.
        series2.append(Series(i, j, z1, b[idx], tap[idx], -phi[idx]))
        if not trans[idx]:
            z0 = complex(r[idx] * data.line_r0_over_r1, x[idx] * data.line_x0_over_x1)
            series0.append(Series(i, j, z0, b[idx] * data.line_b0_over_b1))
            continue
        gen_side = [p for p in (i, j) if p in gen_buses and xfmr_at.get(p, 0) == 1]
        if len(gen_side) == 1:                      # generator step-up / IBR main transformer
            if data.step_up_transformer == "delta_gen_side_grounded_wye_hv":
                hv = j if gen_side[0] == i else i
                shunt0.append((hv, 1.0 / z1))
        elif data.other_transformers == "grounded_wye_both":
            series0.append(Series(i, j, z1, 0.0, tap[idx], 0.0))

    shunt2 = []
    for p, ra, x2 in machines:
        shunt2.append((p, 1.0 / complex(ra, x2 * data.machine_x2_over_xd2)))
        if xfmr_at.get(p, 0) == 0:                  # machine directly on a transmission bus
            z0 = complex(ra, x2 * data.machine_x2_over_xd2 * data.direct_machine_x0_over_x2)
            shunt0.append((p, 1.0 / z0))
            notes.append(f"machine at bus {bus_ids[p]} has no step-up transformer: "
                         "treated as a grounded source (direct_machine_x0_over_x2)")

    sh = getattr(system, "Shunt", None)
    if sh is not None and sh.n:
        for bb, gg, bsh, u in zip(sh.bus.v, _vals(sh, "g"), _vals(sh, "b"), _vals(sh, "u")):
            if u:
                y = complex(gg, bsh)
                shunt2.append((pos[bb], y))
                if data.shunts_grounded:
                    shunt0.append((pos[bb], y))

    # Loads: constant impedance at the power-flow voltage, negative sequence only.
    pq = getattr(system, "PQ", None)
    if pq is not None and pq.n:
        vbus = np.asarray(system.Bus.v.v, dtype=float)
        for bb, p0, q0, u in zip(pq.bus.v, _vals(pq, "p0"), _vals(pq, "q0"), _vals(pq, "u")):
            if u:
                v = vbus[pos[bb]]
                shunt2.append((pos[bb], complex(p0, -q0) / v ** 2))

    return SequenceNetworks(bus_ids, ybus(n, series2, shunt2), ybus(n, series0, shunt0),
                            data, notes)
