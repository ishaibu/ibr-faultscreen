"""Equal-area view of a simulated fault (single-machine equivalent).

The classical equal-area criterion is exact for one machine against an infinite
bus. For several machines, the machines are split into two groups: the group
that swings ahead (the leading group) and the rest. Each group is replaced by
its centre of inertia, and the two groups by one equivalent machine against the
other (the single-machine equivalent used by the SIME / extended equal-area
methods in the literature). Its angle, mechanical power and electrical power
come straight from the simulated trajectories:

    delta = delta_C - delta_N            (inertia-weighted group angles)
    M     = M_C * M_N / (M_C + M_N)
    Pm    = M * (sum Pm_C / M_C - sum Pm_N / M_N), and the same for Pe

where C is the leading group and N the rest. Torques stand in for powers
(speed stays close to 1 pu), on the system base.

During the fault Pm > Pe and the equivalent machine gains kinetic energy (the
accelerating area). It keeps gaining energy after clearing until Pe rises above
Pm, so the accelerating area runs from the fault to that crossing (often the
crossing is at the clearing instant; when the post-fault Pe starts below Pm,
the small extra piece belongs to the accelerating area, as in the textbook).
From the crossing on, Pe above Pm gives the energy back (the decelerating area). The first swing is stable when the angle stops
increasing; at that point the two areas are equal (energy balance). It is
unstable when the angle keeps increasing: the energy left over is the
accelerating area minus the decelerating area used so far.

How IBRs enter: they have no rotor angle, so they are never part of either
group. They act through the network: a converted machine's inertia,
synchronizing power and mechanical power leave the equivalent, and the IBR's
current during and after the fault changes the bus voltages and so the
machines' electrical power (the Pe curve). Their own risks (ride-through,
current limits, control stability) are judged by the other checks.

What this view does NOT do:
- It explains rotor-angle stability only. Voltage recovery, IBR ride-through
  and frequency are separate checks.
- It shows only what was simulated. It does not extrapolate a stability margin.
- The two-group split uses the largest gap between the machines' angle changes
  since the fault started, at the moment of largest spread. When machines separate into three or more groups, the
  picture is a simplification (the result says so).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

#: In an unstable case, a second angle gap at least this fraction of the
#: largest gap (and at least MULTI_GROUP_MIN_DEG) means the machines are
#: separating into more than two groups. Stable cases are never flagged: at
#: their largest spread the machines are swinging, not separating.
MULTI_GROUP_RATIO = 0.5
MULTI_GROUP_MIN_DEG = 30.0
#: Gaps smaller than this (deg) are not a real separation.
MIN_SEPARATION_DEG = 10.0
#: The first swing is looked for up to this long after clearing (s).
FIRST_SWING_S = 1.0
#: A drop smaller than this (rad) is numerical noise, not the end of the swing.
TURN_TOL_RAD = 1e-5

_trapz = getattr(np, "trapezoid", None) or np.trapz      # numpy < 2 has only trapz


@dataclass
class EqualAreaResult:
    applicable: bool
    reason: str = ""                       # why not applicable, or a caveat
    leading: list = field(default_factory=list)   # machine ids in the leading group
    others: list = field(default_factory=list)
    t: np.ndarray | None = None            # s, first-swing window
    delta_deg: np.ndarray | None = None    # equivalent angle
    pm: np.ndarray | None = None           # pu, system base
    pe: np.ndarray | None = None
    t_fault: float = 0.0
    t_clear: float = 0.0
    #: Index (into t) of the last sample with the fault on, and of the point where
    #: Pe first rises to Pm after clearing (start of the decelerating area).
    k_clear: int = 0
    k_cross: int = 0
    accelerating: float = 0.0              # pu·rad
    decelerating: float = 0.0              # pu·rad, used so far
    stable: bool | None = None             # first swing
    delta_end_deg: float = 0.0             # angle where the swing stopped (or the run ended)
    multi_group: bool = False
    #: The two groups separated by less than MIN_SEPARATION_DEG: a small swing.
    small_swing: bool = False
    #: First swing stable but the run stopped on the angle limit later.
    later_swing_unstable: bool = False

    @property
    def leftover(self):
        """Accelerating minus decelerating area (kinetic energy left), pu·rad."""
        return self.accelerating - self.decelerating

    def detail(self) -> str:
        """One sentence on the areas (no headline, no group names)."""
        if self.stable:
            s = (f"The angle stopped at {self.delta_end_deg:.0f}°: accelerating area "
                 f"{self.accelerating:.2f} = decelerating area {self.decelerating:.2f} pu·rad.")
        elif self.decelerating > 0:
            s = (f"Accelerating area {self.accelerating:.2f} pu·rad, decelerating area only "
                 f"{self.decelerating:.2f}: {self.leftover:.2f} pu·rad of energy left at "
                 f"{self.delta_end_deg:.0f}°, so the machines lose step.")
        else:
            s = (f"Accelerating area {self.accelerating:.2f} pu·rad. After clearing the electrical "
                 f"power never rose above the mechanical power, so there was no decelerating area: "
                 f"the machines kept gaining energy ({self.leftover:.2f} pu·rad by "
                 f"{self.delta_end_deg:.0f}°) and lose step.")
        if self.small_swing:
            s += f" The machines barely separated (less than {MIN_SEPARATION_DEG:g}°), so the areas are small."
        if self.later_swing_unstable:
            s += " The machines lost step in a later swing (the run stopped on the angle limit)."
        if self.multi_group:
            s += " Machines separate into more than two groups: the two-group picture is a simplification."
        return s

    def text(self) -> str:
        if not self.applicable:
            return f"Equal-area view not available: {self.reason}"
        head = "First swing stable" if self.stable else "First swing unstable"
        return f"{head}. {self.detail()} Leading group: {', '.join(short_names(self.leading))}."


def short_names(ids):
    """Compact machine names: "GENROU_7" -> "G7" (other names unchanged)."""
    out = []
    for i in ids:
        s = str(i)
        head, _, tail = s.rpartition("_")
        out.append(f"G{tail}" if head.upper().startswith("GEN") and tail.isdigit() else s)
    return out


def _with_crossings(t, d, pm, pe):
    """Insert a point wherever Pe - Pm changes sign between two samples (linear
    interpolation), so areas split at Pe = Pm are exact for the trapezoid rule
    and the shaded areas in the charts meet the curves exactly."""
    f = pe - pm
    T, D, PM, PE = [t[0]], [d[0]], [pm[0]], [pe[0]]
    for i in range(1, len(t)):
        if f[i - 1] * f[i] < 0:                    # strict sign change
            a = f[i - 1] / (f[i - 1] - f[i])
            T.append(t[i - 1] + a * (t[i] - t[i - 1]))
            D.append(d[i - 1] + a * (d[i] - d[i - 1]))
            pmx = pm[i - 1] + a * (pm[i] - pm[i - 1])
            PM.append(pmx)
            PE.append(pmx)
        T.append(t[i]); D.append(d[i]); PM.append(pm[i]); PE.append(pe[i])
    return np.array(T), np.array(D), np.array(PM), np.array(PE)


def _not(reason):
    return EqualAreaResult(applicable=False, reason=reason)


def _split(angles_deg):
    """Indices of the leading and the other group (largest angle gap), and
    whether a second gap of similar size exists."""
    order = np.argsort(angles_deg)
    gaps = np.diff(angles_deg[order])
    j = int(np.argmax(gaps))
    second = np.sort(gaps)[-2] if len(gaps) > 1 else 0.0
    multi = bool(second >= MULTI_GROUP_RATIO * gaps[j] and second >= MULTI_GROUP_MIN_DEG)
    return order[j + 1:], order[:j + 1], multi, float(gaps[j])


def equal_area(result) -> EqualAreaResult:
    """Equal-area view of one simulation result (simulate.SimResult)."""
    sc = result.scenario
    tr = result.traj
    if sc.fault is None:
        return _not("the scenario has no fault")
    if result.status not in ("completed", "stopped_angle") or tr is None:
        return _not("the simulation did not finish (no valid trajectories)")
    if tr.te is None or tr.te.shape[1] == 0 or tr.machine_m is None:
        return _not("machine torques were not recorded")
    n = tr.delta.shape[1]
    if n < 2:
        return _not("fewer than two synchronous machines are left")
    t = tr.t
    t1 = sc.fault.t_start
    t2 = t1 + sc.fault.clear_time
    if t[-1] <= t2:
        return _not("the simulation ended before the fault was cleared")
    deg = np.degrees(tr.delta)
    # Angles relative to their pre-fault values: the groups are formed by how far
    # each machine SWUNG after the fault, not by where it sat before (the IEEE
    # 39-bus case already has a large pre-fault gap between generators).
    k0 = max(int(np.searchsorted(t, t1)) - 1, 0)
    rel = deg - deg[k0]

    # The split is taken at the largest spread of the FIRST swing (fault start to
    # FIRST_SWING_S after clearing), not of a later, slower oscillation.
    swing = (t >= t1) & (t <= t2 + FIRST_SWING_S)
    k_peak = int(np.argmax(np.where(swing, rel.max(1) - rel.min(1), -np.inf)))
    C, N, multi, gap = _split(rel[k_peak])
    small = gap < MIN_SEPARATION_DEG

    M = tr.machine_m
    MC, MN = M[C].sum(), M[N].sum()
    Mt = MC * MN / (MC + MN)
    d_eq = tr.delta[:, C] @ M[C] / MC - tr.delta[:, N] @ M[N] / MN
    pm = Mt * (tr.tm[:, C].sum(1) / MC - tr.tm[:, N].sum(1) / MN)
    pe = Mt * (tr.te[:, C].sum(1) / MC - tr.te[:, N].sum(1) / MN)

    # Orient so the first swing goes to larger angles.
    if d_eq[k_peak] < d_eq[k0]:
        C, N = N, C
        d_eq, pm, pe = -d_eq, -pm, -pe

    on = (t >= t1) & (t <= t2)
    post = np.where(t >= t2)[0]
    falls = np.where(np.diff(d_eq[post]) < -TURN_TOL_RAD)[0]
    if len(falls):
        k_end, stable = int(post[falls[0]]), True
    else:
        k_end, stable = int(post[-1]), False
    later = bool(stable and result.status == "stopped_angle")
    multi = bool(multi and not stable)

    win = np.flatnonzero((t >= t1) & (t <= t[k_end]))
    tw, dw, pmw, pew = _with_crossings(t[win], d_eq[win], pm[win], pe[win])
    k_clear = int(np.flatnonzero(tw <= t2 + 1e-9)[-1])
    # Start of the decelerating area: first point at or after clearing where
    # Pe >= Pm (a crossing point is inserted there, so the split is exact).
    up = np.flatnonzero((np.arange(len(tw)) >= k_clear) & (pew - pmw >= -1e-12))
    k_cross = int(up[0]) if len(up) else len(tw) - 1
    acc = float(_trapz((pmw - pew)[:k_cross + 1], dw[:k_cross + 1]))
    dec = float(-_trapz((pmw - pew)[k_cross:], dw[k_cross:])) if len(up) else 0.0
    ids = tr.machine_ids
    return EqualAreaResult(
        applicable=True, leading=[ids[i] for i in sorted(C)], others=[ids[i] for i in sorted(N)],
        t=tw, delta_deg=np.degrees(dw), pm=pmw, pe=pew,
        t_fault=float(t1), t_clear=float(t2), k_clear=k_clear, k_cross=k_cross,
        accelerating=acc, decelerating=dec,
        stable=stable, delta_end_deg=float(np.degrees(d_eq[k_end])), multi_group=multi,
        later_swing_unstable=later, small_swing=bool(small),
        reason=("machines separate into more than two groups; the two-group picture is a "
                "simplification") if multi else "")
