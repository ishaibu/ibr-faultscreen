"""Screening criteria evaluated on simulated trajectories.

All functions are pure: they take time series (NumPy arrays) and thresholds,
and return a CriterionResult. No ANDES objects are used here, so every rule
can be hand-checked with synthetic data (ride-through boundary tests).

Thresholds come from a criteria file. The built-in file
(data/criteria_prc029.yaml) holds the NERC PRC-029 ride-through tables and
illustrative angle, voltage-recovery and frequency limits; replace them with
your organization's criteria. In code, a criterion whose limits are not set is
reported as "not evaluated" rather than guessed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml

#: Rotor-angle separation limit (degrees). A common screening heuristic,
#: not a standard value; replace it with your organization's criterion.
DEFAULT_ANGLE_LIMIT_DEG = 180.0

#: Durations within this many seconds of a limit count as equal to it
#: (guards against floating-point round-off when summing time steps).
TIME_TOL_S = 1e-9


@dataclass(frozen=True)
class CriterionResult:
    """Outcome of one criterion. `passed` is None when not evaluated."""

    name: str
    passed: bool | None
    value: float | None = None
    limit: float | None = None
    detail: str = ""
    #: Ride-through only: the largest share of an allowed time used in any band
    #: (time spent / minimum ride-through time). Above 1 = exposure; 0.8 to 1 =
    #: near miss; inf = time spent in a band where tripping is permitted at once.
    ratio: float | None = None


#: Ride-through ratios from this value up to 1 count as a near miss.
NEAR_MISS_RATIO = 0.8

#: How time is counted against the ride-through tables:
#: "per_band"  time at a value counts only toward the band that contains it
#:             (PRC-029-1 Attachment 1 note 7 read band by band; default);
#: "nested"    time counts toward every band at or beyond that value, for
#:             example time at 0.6 pu counts toward the 0.70-0.90 band as well
#:             (the more conservative reading of the same note).
RT_COUNTING = ("per_band", "nested")

#: Which voltage the ride-through tables are applied to during an unbalanced
#: (SLG) fault. PRC-029-1 and PRC-029-2, Attachment 1, note 5: "The applicable
#: voltage for Tables 1 and 2 is identified as the voltage max/min of phase-to-
#: neutral or phase-to-phase fundamental root mean square (RMS) voltage at the
#: high-side of the main power transformer." The tool applies the low-voltage
#: bands to the lowest phase and the high-voltage bands to the highest phase.
#: For balanced faults all three choices give the same voltage.
RT_VOLTAGE = ("phase_to_neutral", "phase_to_phase", "positive_sequence")


def _as_2d(x):
    x = np.asarray(x, dtype=float)
    return x[:, None] if x.ndim == 1 else x


def _check_time(t, *series):
    t = np.asarray(t, dtype=float)
    if t.ndim != 1 or t.size < 2:
        raise ValueError("time must be a 1-D array with at least two samples")
    if np.any(np.diff(t) < 0):
        raise ValueError("time must be non-decreasing")
    for s in series:
        if _as_2d(s).shape[0] != t.size:
            raise ValueError("each series must have one row per time sample")
    return t


# ---------------------------------------------------------------- angle

def angle_separation(t, delta_rad, limit_deg: float = DEFAULT_ANGLE_LIMIT_DEG) -> CriterionResult:
    """Largest rotor-angle spread between any two synchronous machines.

    `delta_rad` has one column per machine (radians). Fails when the spread
    exceeds `limit_deg` at any sample. Fewer than two machines: not evaluated.
    """
    _check_time(t, delta_rad)
    d = _as_2d(delta_rad)
    if d.shape[1] < 2:
        return CriterionResult("angle_separation", None, detail="fewer than two synchronous machines")
    spread = np.degrees(d.max(axis=1) - d.min(axis=1)).max()
    return CriterionResult("angle_separation", bool(spread <= limit_deg), float(spread), limit_deg,
                           f"max spread {spread:.1f} deg (limit {limit_deg:g} deg)")


# ---------------------------------------------------------------- voltage recovery

def voltage_recovery(t, v_pu, t_clear: float, v_min_pu: float | None,
                     t_max_s: float | None, labels=None) -> CriterionResult:
    """Every bus must recover to at least `v_min_pu` within `t_max_s` after clearing,
    and stay at or above it until the end of the simulation.

    Recovery time for a bus = (first time after which V stays >= v_min_pu) - t_clear.
    """
    if v_min_pu is None or t_max_s is None:
        return CriterionResult("voltage_recovery", None, detail="limits not set")
    t = _check_time(t, v_pu)
    v = _as_2d(v_pu)
    after = t >= t_clear
    if not after.any():
        raise ValueError("no samples after fault clearing")
    worst, worst_bus = -math.inf, None
    for j in range(v.shape[1]):
        ok = v[after, j] >= v_min_pu
        if ok.all():
            rec = 0.0
        elif not ok[-1]:
            rec = math.inf                      # still below at the end
        else:
            last_bad = np.flatnonzero(~ok)[-1]
            rec = float(t[after][last_bad + 1] - t_clear)
        if rec > worst:
            worst, worst_bus = rec, (labels[j] if labels is not None else j)
    passed = worst <= t_max_s
    txt = "never recovers" if math.isinf(worst) else f"{worst:.3f} s"
    return CriterionResult("voltage_recovery", bool(passed), worst, t_max_s,
                           f"slowest bus {worst_bus}: {txt} to reach {v_min_pu:g} pu (limit {t_max_s:g} s)")


# ---------------------------------------------------------------- frequency

def rocof_max(t, f_hz, window_s: float, start_s: float | None = None) -> float:
    """Largest |df/dt| (Hz/s) measured over a sliding window of `window_s` seconds.

    `start_s`: only windows that begin at or after this time are used (for
    example the fault-clearing time, since PRC-029-1 excludes the fault
    period from its RoCoF calculation).
    """
    if window_s <= 0:
        raise ValueError("RoCoF window must be greater than zero")
    t = _check_time(t, f_hz)
    f = _as_2d(f_hz)
    start = t - window_s
    use = start >= (t[0] if start_s is None else max(t[0], start_s))
    if not use.any():
        raise ValueError("no complete RoCoF window in the simulation")
    worst = 0.0
    for j in range(f.shape[1]):
        f_then = np.interp(start[use], t, f[:, j])
        worst = max(worst, float(np.abs((f[use, j] - f_then) / window_s).max()))
    return worst


def measured_frequency(t, angle_rad, fn_hz: float = 60.0, window_s: float = 0.1):
    """Bus frequency (Hz) from voltage-angle trajectories, as a relay measures it:
    the average rate of change of angle over the last `window_s` seconds.

        f(t) = fn + (theta(t) - theta(t - window)) / (2 pi window)

    A phase jump (fault inception or clearing) disturbs the result for exactly
    one window and then drops out. Samples less than one window after the start
    return fn. `angle_rad` has one column per bus.
    """
    if window_s <= 0:
        raise ValueError("frequency window must be greater than zero")
    t = _check_time(t, angle_rad)
    a = np.unwrap(_as_2d(angle_rad), axis=0)
    then = t - window_s
    f = np.full(a.shape, float(fn_hz))
    ok = then >= t[0]
    for j in range(a.shape[1]):
        f[ok, j] += (a[ok, j] - np.interp(then[ok], t, a[:, j])) / (2 * np.pi * window_s)
    return f


def _valid(t, ignore):
    """Boolean mask of samples outside the `ignore` interval [start, end)."""
    t = np.asarray(t, dtype=float)
    if ignore is None:
        return np.ones(t.size, dtype=bool)
    a, b = ignore
    return ~((t >= a) & (t < b))


def frequency(t, f_hz, f_min_hz=None, f_max_hz=None, rocof_limit_hz_s=None,
              rocof_window_s=None, rocof_start_s=None, ignore=None) -> CriterionResult:
    """Frequency stays within [f_min_hz, f_max_hz] and RoCoF stays within its limit.

    Each limit is optional; unset limits are skipped. All unset: not evaluated.
    `ignore` = (start, end): samples in this interval are not checked (used for
    the fault-on period, when measured bus frequency is not meaningful).
    """
    if f_min_hz is None and f_max_hz is None and rocof_limit_hz_s is None:
        return CriterionResult("frequency", None, detail="limits not set")
    _check_time(t, f_hz)
    f = _as_2d(f_hz)
    problems, notes = [], []
    keep = _valid(t, ignore)
    nadir, zenith = float(f[keep].min()), float(f[keep].max())
    notes.append(f"nadir {nadir:.3f} Hz, zenith {zenith:.3f} Hz")
    if f_min_hz is not None and nadir < f_min_hz:
        problems.append(f"nadir below {f_min_hz:g} Hz")
    if f_max_hz is not None and zenith > f_max_hz:
        problems.append(f"zenith above {f_max_hz:g} Hz")
    if rocof_limit_hz_s is not None:
        if rocof_window_s is None:
            raise ValueError("set rocof_window_s together with rocof_limit_hz_s")
        r = rocof_max(t, f, rocof_window_s, rocof_start_s)
        notes.append(f"RoCoF {r:.3f} Hz/s over {rocof_window_s:g} s")
        if r > rocof_limit_hz_s:
            problems.append(f"RoCoF above {rocof_limit_hz_s:g} Hz/s")
    return CriterionResult("frequency", not problems, nadir, f_min_hz,
                           "; ".join(problems + notes))


# ---------------------------------------------------------------- ride-through exposure

BAND_EDGES = ("left", "right", "both", "neither")


@dataclass(frozen=True)
class Band:
    """For values in the band, the IBR must ride through for at least `min_s` seconds.

    `closed` says which edges belong to the band: "left" = [low, high) (default),
    "right" = (low, high], "both" = [low, high], "neither" = (low, high).
    Use math.inf for `min_s` on a continuous-operation band, and 0 for a band
    where the standard permits tripping ("may ride-through").
    """

    low: float
    high: float
    min_s: float
    closed: str = "left"

    def __post_init__(self):
        if not self.low < self.high:
            raise ValueError(f"band low ({self.low}) must be below high ({self.high})")
        if self.min_s < 0:
            raise ValueError("band duration cannot be negative")
        if self.closed not in BAND_EDGES:
            raise ValueError(f"band closed must be one of {BAND_EDGES}")

    @property
    def low_closed(self):
        return self.closed in ("left", "both")

    @property
    def high_closed(self):
        return self.closed in ("right", "both")

    def contains(self, x):
        x = np.asarray(x, dtype=float)
        lo = x >= self.low if self.low_closed else x > self.low
        hi = x <= self.high if self.high_closed else x < self.high
        return lo & hi

    def label(self):
        return (f"{'[' if self.low_closed else '('}{self.low:g}, "
                f"{self.high:g}{']' if self.high_closed else ')'}")


@dataclass(frozen=True)
class Envelope:
    """A ride-through envelope: a quantity ('voltage' in pu or 'frequency' in Hz)
    and its bands. `source` must name the standard, version and table used."""

    name: str
    quantity: str
    source: str
    bands: tuple[Band, ...]
    #: 'continuous' (longest unbroken stay in a band) or 'cumulative'
    #: (total time in a band). Which one a standard requires must be taken
    #: from its text; this is a user setting, not a default claim.
    method: str = "continuous"
    #: For 'cumulative': count time within any sliding window of this many
    #: seconds (None = the whole simulation).
    window_s: float | None = None

    def __post_init__(self):
        if self.quantity not in ("voltage", "frequency"):
            raise ValueError("envelope quantity must be 'voltage' or 'frequency'")
        if self.method not in ("continuous", "cumulative"):
            raise ValueError("envelope method must be 'continuous' or 'cumulative'")
        if self.window_s is not None:
            if self.method != "cumulative":
                raise ValueError("window_s applies only to the 'cumulative' method")
            if not self.window_s > 0:
                raise ValueError("window_s must be greater than zero")
        if not self.bands:
            raise ValueError(f"envelope {self.name!r} has no bands")
        b = sorted(self.bands, key=lambda x: (x.low, x.high))
        for a, c in zip(b, b[1:]):
            if a.high > c.low or (a.high == c.low and a.high_closed and c.low_closed):
                raise ValueError(f"envelope {self.name!r}: bands overlap at {c.low}")


def _nested_masks(bands, x):
    """Masks for the 'nested' reading: a band below the continuous region counts
    every value below its upper edge; a band above it, every value above its
    lower edge. Without a continuous band the masks are the bands themselves."""
    cont = [b for b in bands if math.isinf(b.min_s)]
    if not cont:
        return [b.contains(x) for b in bands]
    lo_c, hi_c = min(b.low for b in cont), max(b.high for b in cont)
    out = []
    for b in bands:
        if math.isinf(b.min_s):
            out.append(b.contains(x))
        elif b.high <= lo_c:
            out.append(x <= b.high if b.high_closed else x < b.high)
        elif b.low >= hi_c:
            out.append(x >= b.low if b.low_closed else x > b.low)
        else:
            out.append(b.contains(x))
    return out


def _time_in(t, mask, method, window_s=None):
    """Seconds spent where mask is True. Each interval [t_i, t_i+1) takes the state at t_i.

    cumulative + window_s: the largest total time inside any window of that length.
    """
    dt = np.diff(t)
    m = mask[:-1]
    if method == "cumulative":
        if window_s is None:
            return float(dt[m].sum())
        F = np.concatenate([[0.0], np.cumsum(np.where(m, dt, 0.0))])   # time-in-band so far
        # The sliding total is piecewise linear, so its maximum is reached when
        # the window starts or ends on a sample time.
        starts = np.concatenate([t, t - window_s])
        starts = starts[(starts >= t[0]) & (starts <= t[-1])]
        ends = np.minimum(starts + window_s, t[-1])
        return float((np.interp(ends, t, F) - np.interp(starts, t, F)).max())
    best = run = 0.0
    for inside, step in zip(m, dt):
        run = run + step if inside else 0.0
        best = max(best, run)
    return best


def ride_through_exposure(t, x, envelope: Envelope, label: str = "",
                          ignore=None, counting: str = "per_band") -> CriterionResult:
    """Compare one IBR's trajectory `x` with a ride-through envelope.

    passed = True  : the trajectory stayed inside the must-ride-through region
                     (the IBR is required to ride through).
    passed = False : it stayed in some band LONGER than that band's minimum
                     ride-through time, so the standard may permit tripping:
                     a loss-of-IBR risk. Equal to the minimum counts as inside.
    Values outside every band are reported as uncovered (passed = None).
    `ignore` = (start, end): time in this interval is not counted.
    `counting`: "per_band" or "nested" (see RT_COUNTING).
    The result's `ratio` is the largest time-spent / time-allowed over the bands.
    """
    if counting not in RT_COUNTING:
        raise ValueError(f"ride-through counting must be one of {RT_COUNTING}")
    t = _check_time(t, x)
    x = np.asarray(x, dtype=float).ravel()
    keep = _valid(t, ignore)
    covered = np.zeros(x.size, dtype=bool)
    how = envelope.method + (f" over {envelope.window_s:g} s" if envelope.window_s else "")
    if counting == "nested":
        how += ", nested counting"
    bands = sorted(envelope.bands, key=lambda b: b.low)
    masks = _nested_masks(bands, x) if counting == "nested" else [b.contains(x) for b in bands]
    first_fail, worst = None, 0.0
    for band, inband in zip(bands, masks):
        covered |= band.contains(x) & keep
        spent = _time_in(t, inband & keep, envelope.method, envelope.window_s)
        if math.isinf(band.min_s):
            ratio = 0.0
        elif band.min_s > 0:
            ratio = spent / band.min_s
        else:
            ratio = math.inf if spent > TIME_TOL_S else 0.0
        worst = max(worst, ratio)
        if first_fail is None and spent > band.min_s + TIME_TOL_S:
            first_fail = (band, spent)
    name = f"ride_through:{envelope.name}"
    if first_fail is not None:
        band, spent = first_fail
        return CriterionResult(
            name, False, spent, band.min_s,
            f"{label} {envelope.quantity} in {band.label()} for {spent:.3f} s "
            f"> {band.min_s:g} s ({how}); source: {envelope.source}".strip(), ratio=worst)
    if not (covered | ~keep)[:-1].all():
        return CriterionResult(name, None,
                               detail=f"{label} trajectory leaves every band of the envelope; "
                                      "check the envelope covers the full range".strip(),
                               ratio=worst)
    return CriterionResult(name, True,
                           detail=f"{label} inside must-ride-through region; "
                                  f"source: {envelope.source}".strip(), ratio=worst)


def continuous_band(envelope: Envelope):
    """The envelope's continuous-operation band (min_s infinite), or None."""
    cont = [b for b in envelope.bands if math.isinf(b.min_s)]
    return cont[0] if len(cont) == 1 else None


def ride_through_exposure_phases(t, v_low, v_high, envelope: Envelope, label: str = "",
                                 ignore=None, counting: str = "per_band") -> CriterionResult:
    """Ride-through check with separate series for the two sides of the
    envelope, as PRC-029 Attachment 1 note 5 asks for unbalanced voltages: the
    bands below the continuous-operation band are checked with `v_low` (the
    lowest phase voltage) and the bands above it with `v_high` (the highest).
    Time at a sample where one phase is low and another high counts on both
    sides. With v_low == v_high this gives the same result as
    ride_through_exposure.
    """
    cont = continuous_band(envelope)
    if cont is None:
        raise ValueError(f"envelope {envelope.name}: per-phase checks need exactly one "
                         "continuous-operation band (min_s: continuous)")
    v_low = np.asarray(v_low, dtype=float).ravel()
    v_high = np.asarray(v_high, dtype=float).ravel()
    mid = 0.5 * (cont.low + cont.high)
    low_side = np.where(cont.contains(v_low) | (v_low > cont.high), mid, v_low)
    high_side = np.where(cont.contains(v_high) | (v_high < cont.low), mid, v_high)
    r_lo = ride_through_exposure(t, low_side, envelope, label, ignore, counting)
    r_hi = ride_through_exposure(t, high_side, envelope, label, ignore, counting)
    ratio = max(r_lo.ratio or 0.0, r_hi.ratio or 0.0)
    for r in (r_lo, r_hi):
        if r.passed is False:
            return CriterionResult(r.name, False, r.value, r.limit, r.detail, ratio=ratio)
    for r in (r_lo, r_hi):
        if r.passed is None:
            return CriterionResult(r.name, None, detail=r.detail, ratio=ratio)
    return CriterionResult(r_lo.name, True, detail=r_lo.detail, ratio=ratio)


# ---------------------------------------------------------------- settings

@dataclass(frozen=True)
class CriteriaSettings:
    """All screening limits in one place. Unset (None) limits are not evaluated."""

    angle_limit_deg: float = DEFAULT_ANGLE_LIMIT_DEG
    v_recovery_min_pu: float | None = None
    v_recovery_time_s: float | None = None
    f_min_hz: float | None = None
    f_max_hz: float | None = None
    rocof_limit_hz_s: float | None = None
    rocof_window_s: float | None = None
    #: Bus frequency is measured over this window (see measured_frequency).
    #: Frequency checks skip the fault-on period plus one window after
    #: clearing. [Assumption: 0.1 s = six cycles; PRC-029-1 Attachment 2
    #: note 2 says frequency is measured over typically 3-6 cycles, and R3
    #: excludes the fault period from RoCoF.]
    freq_window_s: float = 0.1
    envelopes: tuple[Envelope, ...] = field(default_factory=tuple)
    #: How time is counted against the ride-through tables (see RT_COUNTING).
    ride_through_counting: str = "per_band"
    #: Voltage used for the ride-through tables during SLG faults (see RT_VOLTAGE).
    ride_through_voltage: str = "phase_to_neutral"

    def __post_init__(self):
        if self.ride_through_counting not in RT_COUNTING:
            raise ValueError(f"ride_through_counting must be one of {RT_COUNTING}")
        if self.ride_through_voltage not in RT_VOLTAGE:
            raise ValueError(f"ride_through_voltage must be one of {RT_VOLTAGE}")


def _envelope_from_dict(d):
    bands = tuple(Band(float(b["low"]), float(b["high"]),
                       math.inf if str(b["min_s"]).lower() in ("inf", "continuous") else float(b["min_s"]),
                       closed=b.get("closed", "left"))
                  for b in d["bands"])
    window = d.get("window_s")
    return Envelope(name=str(d["name"]), quantity=d["quantity"], source=str(d["source"]),
                    bands=bands, method=d.get("method", "continuous"),
                    window_s=None if window is None else float(window))


def load_criteria(path: str | Path) -> CriteriaSettings:
    """Read CriteriaSettings from a YAML file (see examples/criteria_example.yaml)."""
    d = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    text_keys = {"ride_through_counting", "ride_through_voltage"}
    known = {k for k in CriteriaSettings.__dataclass_fields__} - {"envelopes"}
    unknown = set(d) - known - {"envelopes"}
    if unknown:
        raise ValueError(f"unknown criteria settings: {sorted(unknown)}")
    values = {k: (None if d.get(k) is None else float(d[k])) for k in known - text_keys if k in d}
    for k in text_keys:
        if d.get(k) is not None:
            values[k] = str(d[k]).strip().lower().replace("-", "_")
    if "freq_window_s" in values and values["freq_window_s"] is None:
        values.pop("freq_window_s")
    envs = tuple(_envelope_from_dict(e) for e in d.get("envelopes") or [])
    return CriteriaSettings(**values, envelopes=envs)


#: The PRC-029 criteria file shipped with the package (transcribed tables;
#: illustrative angle, voltage-recovery and frequency limits).
def default_criteria_path():
    from importlib.resources import files
    return files("ibr_faultscreen").joinpath("data", "criteria_prc029.yaml")


def default_criteria() -> CriteriaSettings:
    return load_criteria(default_criteria_path())
