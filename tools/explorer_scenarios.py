"""Write the scenario list behind the "Build your own grid" explorer on the demo page.

Every combination is simulated in advance, so the page can show a real result
for whatever the visitor picks:

* IBRs: every set of 0 to 4 of generators 1 to 9 (256 sets; generator 10 is
  the slack). All solar: in this version a battery uses the same models, so it
  would give the same result.
* Fault: a bolted three-phase fault and a bolted single-line-to-ground (SLG)
  fault at each of buses 1 to 29.
* Clearing time: 2, 3, 5, 6, 9, 12, 18, 24 and 30 cycles at 60 Hz.
* Load: the base case (load scale 1.0).
* Clearing: without a topology change, and (unless --no-trips) also by opening
  one branch at the faulted bus: the branch with the largest active-power flow
  in the base case among those whose opening does not split the network. Buses
  19 and 20 have no such branch, so they have no line-trip scenarios.

Without line trips: 256 x 29 x 9 x 2 = 133,632 scenarios; with them about
twice as many (258,048). Measure your computer's speed with a pilot run first
(see the user guide). Run them with:

    python tools/explorer_scenarios.py
    ibr-faultscreen dataset --scenarios explorer_run/explorer_scenarios.csv --out explorer_run

The run is resumable: if it stops, run the same dataset command again.
"""

from __future__ import annotations

import argparse
import csv
from itertools import combinations
from pathlib import Path

GENS = range(1, 10)
MAX_IBRS = 4
BUSES = range(1, 30)
CYCLES = (2, 3, 5, 6, 9, 12, 18, 24, 30)
FAULT_TYPES = ("3ph", "slg")
FN_HZ = 60.0
T_END_S = 6.0
FAULT_X_PU = {"3ph": 1e-4, "slg": 0.0}     # bolted


def ibr_sets():
    for k in range(MAX_IBRS + 1):
        yield from combinations(GENS, k)


def scenario_id(gens, bus, cycles, kind="3ph", trip=None):
    """E<generators>_b<bus>_c<cycles>, plus _slg for an SLG fault and _t<a>-<b>
    for a line trip. Three-phase ids without a trip are the same as in the 0.2
    to 0.4 explorer."""
    sid = f"E{''.join(map(str, gens)) or '0'}_b{bus:02d}_c{cycles:02d}"
    return sid + ("_slg" if kind == "slg" else "") + (f"_t{trip}" if trip else "")


def heaviest_trips(case="ieee39"):
    """{fault bus: "a-b"}: the branch with the largest base-case active-power
    flow among the branches whose opening clears a fault there."""
    import numpy as np

    from ibr_faultscreen.case import build_system, read_case, remove_events, trip_candidates
    sheets = read_case(case)
    remove_events(sheets)
    system = build_system(sheets)
    if not system.PFlow.converged:
        raise RuntimeError("base-case power flow did not converge")
    pos = {b: i for i, b in enumerate(system.Bus.idx.v)}
    v = np.asarray(system.Bus.v.v) * np.exp(1j * np.asarray(system.Bus.a.v))
    L = system.Line
    flow = {}
    for k, idx in enumerate(L.idx.v):
        i, j = pos[L.bus1.v[k]], pos[L.bus2.v[k]]
        y = 1 / complex(L.r.v[k], L.x.v[k])
        m = L.tap.v[k] * np.exp(1j * L.phi.v[k])
        ysh = 1j * L.b.v[k] / 2
        i_from = (y + ysh) / L.tap.v[k] ** 2 * v[i] - y / np.conj(m) * v[j]
        flow[str(idx)] = abs((v[i] * np.conj(i_from)).real)
    out = {}
    for bus in BUSES:
        cands = trip_candidates(sheets, bus)
        if cands:
            out[bus] = max(cands, key=lambda c: (flow[c[0]], c[1]))[1]
    return out


def rows(trips=None):
    """All explorer scenarios. trips: {bus: "a-b"} from heaviest_trips, or None."""
    trips = trips or {}
    for gens in ibr_sets():
        for bus in BUSES:
            for trip in [None] + ([trips[bus]] if bus in trips else []):
                for kind in FAULT_TYPES:
                    for c in CYCLES:
                        yield {"scenario_id": scenario_id(gens, bus, c, kind, trip), "case": "ieee39",
                               "load_scale": 1.0, "ibrs": ";".join(f"{g}:solar" for g in gens),
                               "fault_bus": bus, "fault_type": kind, "trip_branch": trip or "",
                               "clear_time_s": round(c / FN_HZ, 6),
                               "fault_x_pu": FAULT_X_PU[kind], "t_end_s": T_END_S}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default="explorer_run/explorer_scenarios.csv")
    ap.add_argument("--no-trips", action="store_true",
                    help="leave out the line-trip scenarios (about half the runs)")
    a = ap.parse_args(argv)
    from ibr_faultscreen.cli import make_output_dir   # the folder ignores itself in Git
    make_output_dir(Path(a.out).parent)
    trips = None if a.no_trips else heaviest_trips()
    if trips:
        print("Line trips (branch with the largest base-case flow at each fault bus): "
              + ", ".join(f"bus {b}: {t}" for b, t in sorted(trips.items())))
    out = list(rows(trips))
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print(f"Wrote {len(out):,} scenarios to {Path(a.out).resolve()}")


if __name__ == "__main__":
    main()
