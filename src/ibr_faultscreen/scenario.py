"""Scenario definitions: an operating point plus a disturbance.

A scenario says which case to use, how to scale the load, which generators
become IBRs, and which fault to apply. Scenarios are validated on creation,
so bad inputs fail early with a clear message.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

import yaml

IBR_KINDS = ("solar", "bess")


def _positive(name, value):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f"{name} must be a number, got {value!r}")
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero, got {value}")


@dataclass(frozen=True)
class IBRSpec:
    """Replace the synchronous machine on generator `gen` with an IBR."""

    gen: int | str
    kind: str = "solar"
    #: Inverter current limit, pu on the IBR's MVA rating. The default 1.1 pu
    #: is a screening assumption; use the manufacturer's value when known.
    imax_pu: float = 1.1
    #: Control-parameter profile (see data/ibr_profiles.yaml). None = the
    #: package default (case.DEFAULT_IBR_PROFILE).
    profile: str | None = None

    def __post_init__(self):
        if self.kind not in IBR_KINDS:
            raise ValueError(f"IBR kind must be one of {IBR_KINDS}, got {self.kind!r}")
        _positive("imax_pu", self.imax_pu)


#: Fault types: balanced three-phase, or single-line-to-ground (phase a).
FAULT_TYPES = ("3ph", "slg")

#: Default fault reactance (pu, system base) when none is given. A three-phase
#: fault needs a small nonzero value (an exactly zero shunt cannot be solved), so
#: 1e-4 pu models a bolted fault. For an SLG fault the reactance is the fault
#: impedance Zf in Z2 + Z0 + 3 Zf, so a bolted SLG fault is exactly 0.
DEFAULT_FAULT_X_PU = {"3ph": 1e-4, "slg": 0.0}


@dataclass(frozen=True)
class FaultSpec:
    """A bus fault, cleared by removing it (and opening a branch if `trip` is set).

    kind "3ph": balanced three-phase fault through r_pu + j x_pu.
    kind "slg": single-line-to-ground fault on phase a through the fault
    impedance r_pu + j x_pu (see sequence.py for how it is simulated).
    """

    bus: int | str
    t_start: float = 1.0
    #: Fault duration in seconds (clearing time measured from fault start).
    clear_time: float = 0.1
    r_pu: float = 0.0
    #: Fault reactance, pu on the system base. None = DEFAULT_FAULT_X_PU[kind].
    x_pu: float | None = None
    kind: str = "3ph"
    #: Branch opened when the fault is cleared: "a-b" (the line or transformer
    #: between buses a and b) or the case's branch idx. None = cleared without a
    #: topology change. The branch must connect to the faulted bus, and opening
    #: it must not split the network (checked when the case is built). This is
    #: a fault on that branch next to the bus, cleared by opening the branch.
    trip: str | None = None

    def __post_init__(self):
        if self.kind not in FAULT_TYPES:
            raise ValueError(f"fault type must be one of {FAULT_TYPES}, got {self.kind!r}")
        if self.x_pu is None:
            object.__setattr__(self, "x_pu", DEFAULT_FAULT_X_PU[self.kind])
        _positive("t_start", self.t_start)
        _positive("clear_time", self.clear_time)
        for name in ("r_pu", "x_pu"):
            v = getattr(self, name)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
                raise ValueError(f"{name} must be zero or positive, got {v!r}")
        if self.kind == "3ph" and self.r_pu == 0 and self.x_pu == 0:
            raise ValueError("fault impedance cannot be exactly zero; use a small x_pu (e.g. 1e-4)")
        if self.trip is not None:
            t = str(self.trip).strip()
            object.__setattr__(self, "trip", t or None)

    @property
    def bolted(self) -> bool:
        """True for a fault at the default (bolted) impedance or below."""
        return self.r_pu == 0 and self.x_pu <= DEFAULT_FAULT_X_PU["3ph"]


@dataclass(frozen=True)
class Scenario:
    """One screening case: operating point + optional fault."""

    scenario_id: str
    case: str = "ieee39"
    load_scale: float = 1.0
    ibrs: tuple[IBRSpec, ...] = field(default_factory=tuple)
    fault: FaultSpec | None = None
    t_end: float = 10.0
    #: PSS/E dynamic data file for a .raw case (optional; see case.read_case).
    dyr: str | None = None
    #: Sequence-data YAML for SLG faults (None: the package default).
    sequence_data: str | None = None
    #: How loads respond to voltage in the simulation (see LOAD_MODELS).
    load_model: str = "z"

    def __post_init__(self):
        if not str(self.scenario_id).strip():
            raise ValueError("scenario_id cannot be empty")
        _positive("load_scale", self.load_scale)
        _positive("t_end", self.t_end)
        gens = [str(s.gen) for s in self.ibrs]
        if len(gens) != len(set(gens)):
            raise ValueError(f"scenario {self.scenario_id}: a generator is listed twice as an IBR")
        if self.fault and self.t_end <= self.fault.t_start + self.fault.clear_time:
            raise ValueError(f"scenario {self.scenario_id}: t_end must be after the fault is cleared")
        load_model_shares(self.load_model)          # validates


#: Load models for the time-domain simulation. Shares are (impedance, current,
#: power) for active power P, then for reactive power Q.
#: "z"     constant impedance for P and Q (ANDES's default; the tool's default)
#: "i"     constant current for P and Q
#: "ip_zq" constant current P, constant impedance Q
#: "zip:PZ,PI,PP/QZ,QI,QP"  your own shares; each set must add up to 1
#: The power flow is the same for every model. In the negative-sequence network
#: (SLG faults) loads are always constant impedance at the power-flow voltage.
LOAD_MODELS = {"z": ((1.0, 0.0, 0.0), (1.0, 0.0, 0.0)),
               "i": ((0.0, 1.0, 0.0), (0.0, 1.0, 0.0)),
               "ip_zq": ((0.0, 1.0, 0.0), (1.0, 0.0, 0.0))}


def load_model_shares(text: str):
    """((PZ, PI, PP), (QZ, QI, QP)) for a load-model name or 'zip:...' string."""
    t = str(text).strip().lower()
    if t in LOAD_MODELS:
        return LOAD_MODELS[t]
    if t.startswith("zip:"):
        try:
            p, q = t[4:].split("/")
            ps = tuple(float(x) for x in p.split(","))
            qs = tuple(float(x) for x in q.split(","))
        except ValueError:
            ps = qs = ()
        if len(ps) == 3 and len(qs) == 3 and all(x >= 0 for x in ps + qs) \
                and abs(sum(ps) - 1) < 1e-6 and abs(sum(qs) - 1) < 1e-6:
            return ps, qs
    raise ValueError(f"load model must be one of {sorted(LOAD_MODELS)} or "
                     f"'zip:PZ,PI,PP/QZ,QI,QP' with each set adding up to 1, got {text!r}")


def _number(value, name):
    try:
        return float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number, got {value!r}") from None


def _gen_id(text):
    text = str(text).strip()
    return int(text) if text.isdigit() else text


def scenario_from_dict(d: dict) -> Scenario:
    """Build a Scenario from a plain dict (as read from YAML)."""
    ibrs = tuple(IBRSpec(gen=_gen_id(i["gen"]), kind=i.get("kind", "solar"),
                         imax_pu=_number(i.get("imax_pu", 1.1), "imax_pu"),
                         profile=i.get("profile") or None)
                 for i in d.get("ibrs") or [])
    f = d.get("fault")
    fault = None if not f else FaultSpec(
        bus=_gen_id(f["bus"]),
        t_start=_number(f.get("t_start", 1.0), "t_start"),
        clear_time=_number(f.get("clear_time", 0.1), "clear_time"),
        r_pu=_number(f.get("r_pu", 0.0), "r_pu"),
        x_pu=None if f.get("x_pu") is None else _number(f["x_pu"], "x_pu"),
        kind=_fault_kind(f.get("type", f.get("kind", "3ph"))),
        trip=str(f["trip"]) if f.get("trip") not in (None, "") else None)
    return Scenario(scenario_id=str(d["scenario_id"]), case=d.get("case", "ieee39"),
                    load_scale=_number(d.get("load_scale", 1.0), "load_scale"),
                    ibrs=ibrs, fault=fault, t_end=_number(d.get("t_end", 10.0), "t_end"),
                    dyr=d.get("dyr") or None, sequence_data=d.get("sequence_data") or None,
                    load_model=str(d.get("load_model") or "z").strip().lower())


def _fault_kind(text):
    t = str(text).strip().lower().replace("-", "").replace("_", "")
    aliases = {"3ph": "3ph", "3phase": "3ph", "threephase": "3ph", "abc": "3ph",
               "slg": "slg", "1ph": "slg", "lg": "slg", "singlelinetoground": "slg"}
    if t not in aliases:
        raise ValueError(f"fault type must be one of {FAULT_TYPES}, got {text!r}")
    return aliases[t]


def _row_to_dict(row: dict) -> dict:
    """CSV row -> dict. `ibrs` column: '2:solar;6:bess' (kind optional)."""
    def get(key, default=None):
        v = (row.get(key) or "").strip()
        return v if v else default

    ibrs = []
    for item in (get("ibrs", "") or "").split(";"):
        if item.strip():
            gen, _, kind = item.partition(":")
            ibrs.append({"gen": gen, "kind": kind.strip() or "solar",
                         "imax_pu": get("imax_pu", 1.1)})
    fault = None
    if get("fault_bus"):
        fault = {"bus": get("fault_bus"), "t_start": get("fault_start_s", 1.0),
                 "clear_time": get("clear_time_s", 0.1), "r_pu": get("fault_r_pu", 0.0),
                 "x_pu": get("fault_x_pu"), "type": get("fault_type", "3ph"),
                 "trip": get("trip_branch")}
    return {"scenario_id": get("scenario_id", ""), "case": get("case", "ieee39"),
            "load_scale": get("load_scale", 1.0), "ibrs": ibrs, "fault": fault,
            "t_end": get("t_end_s", 10.0), "dyr": get("dyr"),
            "sequence_data": get("sequence_data"), "load_model": get("load_model", "z")}


def load_scenarios(path: str | Path) -> list[Scenario]:
    """Read scenarios from a .yaml/.yml file (a list) or a .csv file (one per row)."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".yaml", ".yml"):
        items = yaml.safe_load(path.read_text(encoding="utf-8")) or []
        if not isinstance(items, list):
            raise ValueError("YAML scenario file must contain a list of scenarios")
        rows = items
    elif suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            rows = [_row_to_dict(r) for r in csv.DictReader(fh)]
    else:
        raise ValueError(f"unsupported scenario file type {suffix!r}; use .yaml or .csv")
    scenarios = []
    for n, item in enumerate(rows, start=1):
        try:
            scenarios.append(scenario_from_dict(item))
        except (KeyError, ValueError) as err:
            raise ValueError(f"{path.name}, scenario {n}: {err}") from None
    ids = [s.scenario_id for s in scenarios]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path.name}: scenario_id values must be unique")
    return scenarios
