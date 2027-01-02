# IBR-FaultScreen

[![tests](https://github.com/ishaibu/ibr-faultscreen/actions/workflows/tests.yml/badge.svg)](https://github.com/ishaibu/ibr-faultscreen/actions/workflows/tests.yml)
[![PyPI](https://img.shields.io/pypi/v/ibr-faultscreen?cacheSeconds=3600)](https://pypi.org/project/ibr-faultscreen/)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](https://pypi.org/project/ibr-faultscreen/)
[![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-green)](https://github.com/ishaibu/ibr-faultscreen/blob/main/LICENSE)
[![Interactive demo](https://img.shields.io/badge/demo-open%20in%20browser-0a9396)](https://ishaibu.github.io/ibr-faultscreen/demo/)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/ishaibu/ibr-faultscreen/blob/main/examples/colab_quickstart.ipynb)
[![Software DOI](https://img.shields.io/badge/software%20DOI-10.5281%2Fzenodo.23290219-blue)](https://doi.org/10.5281/zenodo.23290219)
[![Dataset DOI](https://img.shields.io/badge/dataset%20DOI-10.5281%2Fzenodo.23290449-blue)](https://doi.org/10.5281/zenodo.23290449)

**Fault-scenario screening for grids with inverter-based resources (solar, wind, battery storage).**

IBR-FaultScreen simulates many fault scenarios (three-phase and single-line-to-ground, cleared
with the network restored or by opening a branch), labels each one RISKY or OK by failure mode
(rotor-angle instability, slow voltage recovery, IBR ride-through exposure under NERC PRC-029,
frequency), and trains a classifier that ranks new scenarios so engineers know which
contingencies to study in detail first. Every RISKY result shown to a user is verified
by simulation. An equal-area view shows why the synchronous machines stay in step, or do not.

<p align="center">
  <a href="https://ishaibu.github.io/ibr-faultscreen/demo/"><img src="https://raw.githubusercontent.com/ishaibu/ibr-faultscreen/main/docs/images/network-map.gif" width="760"
  alt="Network map of the IEEE 39-bus system: buses shade from light to dark orange as more synchronous machines are replaced by IBRs and more fault scenarios become RISKY"></a>
</p>
<p align="center"><em>20,000 simulated faults on the IEEE 39-bus system: press Play and the share of
RISKY faults grows from 18% with no IBRs to 58% with four. <a href="https://ishaibu.github.io/ibr-faultscreen/demo/">Open the interactive demo</a>.</em></p>

> **Screening only.** It prioritizes detailed studies; it does not replace an
> interconnection study. RMS positive-sequence simulation (ANDES), generic WECC IBR models;
> single-line-to-ground faults through the positive-sequence equivalent with assumed sequence
> data.

Version 0.5.0. Author: Shaibu Ibrahim, P.E. License: GPL-3.0-or-later.

## Try it

- **[Build your own grid](https://ishaibu.github.io/ibr-faultscreen/demo/#explore)**, in your browser, nothing to install: pick which
  generators become IBRs, the fault type (three-phase or single-line-to-ground), where the fault
  is, how fast it clears and whether clearing opens a line, and see the result at once. All
  258,048 combinations were simulated in advance. Every case has its own link to share, for
  example [IBRs on generators 8 and 9, SLG fault at bus 16, 6 cycles, line opened](https://ishaibu.github.io/ibr-faultscreen/demo/#explore=g89-b16-c6-slg-trip).
- **[Quiz: guess first](https://ishaibu.github.io/ibr-faultscreen/demo/#quiz)**: RISKY or OK? Ten real cases, scored against you and
  the screening model.
- **[Interactive dashboard](https://ishaibu.github.io/ibr-faultscreen/demo/)**: the 20,000-scenario dataset with filters (fault type, load, line trip), a zoomable
  network map, failure modes, ride-through exposure by band and bus, the machine-learning (ML)
  screening model, trajectories you can replay, and the equal-area view. Works on a phone. The
  [printable report](https://ishaibu.github.io/ibr-faultscreen/demo/report/) has the same results as one document.
- **[Run real simulations in Google Colab](https://colab.research.google.com/github/ishaibu/ibr-faultscreen/blob/main/examples/colab_quickstart.ipynb)**, free, nothing to install: example
  faults, the interactive report, your own fault bus, clearing time and IBRs with sliders,
  two-scenario comparison, a clearing-time sweep and a critical clearing time. Needs a Google
  account.
- **On your computer:** `pip install ibr-faultscreen`, then `ibr-faultscreen example`. It runs
  six scenarios (one of them an SLG fault) in about a minute and opens the same kind of report (and writes a dashboard).

<p align="center">
  <img src="https://raw.githubusercontent.com/ishaibu/ibr-faultscreen/main/docs/images/trajectories.gif" width="760"
  alt="Trajectory panel: voltage and rotor-angle spread draw themselves for three scenarios: post-fault overvoltage, rotor-angle instability, and a bolted fault the solver could not settle">
</p>
<p align="center"><em>Each scenario plays out when selected: here post-fault overvoltage at IBR buses,
rotor-angle instability, and a bolted fault the solver could not settle (shown honestly).</em></p>

<p align="center">
  <a href="https://ishaibu.github.io/ibr-faultscreen/demo/#explore"><img src="https://raw.githubusercontent.com/ishaibu/ibr-faultscreen/main/docs/images/explorer.gif" width="760"
  alt="Build your own grid: turning generators 2, 6, 8 and 9 into IBRs and lengthening the clearing time to 12 cycles turns more fault buses on the map from OK (green) to RISKY (orange)"></a>
</p>
<p align="center"><em>Build your own grid: every fault bus is colored by its simulated result for the
IBRs, fault type, clearing time and line trip you pick; tap a bus for the reason, the
critical clearing time range and the screening model's view.</em></p>

### Equal-area view

<p align="center">
  <img src="https://raw.githubusercontent.com/ishaibu/ibr-faultscreen/main/docs/images/equal-area.gif" width="760"
  alt="Equal-area view: the accelerating area (orange) fills while the fault is on; after clearing the decelerating area (blue) is too small, so the machines lose step; in a second case the two areas balance">
</p>

For each scenario the synchronous machines are reduced to one equivalent machine (the group
that swings ahead against the rest, built from the simulated trajectories) and the energy it
gains while the fault is on (orange) is compared with the energy it gives back after clearing
(blue). If they balance, the swing stops; if not, the machines lose step. On the textbook
single-machine case it matches the hand calculation within 1% (`docs/verification.md` §3). IBRs
have no rotor, so they are not machines in this view: they change it through the network, by
removing the inertia of the machines they replace and by the current they inject. It covers
rotor-angle stability only. `ibr-faultscreen cct` shows it just below and just above the
critical clearing time.

## What it found on the IEEE 39-bus test system

From the 20,000-scenario training dataset of version 0.5.0 (IEEE 39-bus; generic WECC IBR
models; illustrative limits; default criteria; load scaled 0.70 to 1.10; clearing 2 to 30
cycles; half three-phase and half single-line-to-ground (SLG) faults; about two thirds cleared
by opening a line). Shares below are of the 19,358 scenarios with a known outcome. The data
card and model card are in the [demo](https://ishaibu.github.io/ibr-faultscreen/demo/).

- **Risk grows with IBR share.** 16% of faults were RISKY with no IBRs, 31% with one, 40% with
  two, 48% with three and 56% with four.
- **SLG faults are milder than three-phase faults, but not harmless.** 57% of three-phase
  faults were RISKY against 21% of SLG faults. Both rise with clearing time.
- **Ride-through exposure is still mostly overvoltage.** 5,158 scenarios had PRC-029 exposure;
  4,522 of them went above 1.1 pu after the fault cleared, and 636 had undervoltage exposure
  only (long faults close to an IBR). This depends strongly on the generic IBR parameters.
- **Load level pulls two ways.** Rotor-angle instability rose with load, while ride-through
  exposure fell with load: the post-fault overvoltage is worst at light load.
- **The learned model ranks much better than a simple rule** (clearing time and lowest SCR),
  tested only on fault buses it never saw: AUC 0.945 vs. 0.712, average precision 0.906 vs.
  0.538 (5 repeats; the other candidate models did not beat gradient boosting by more than
  their spread, so it stays the default).

| Share of RISKY scenarios caught (recall) | Gradient boosting sends to simulation | Simple rule sends to simulation |
|---|---|---|
| 90% | 45% | 68% |
| 95% | 53% | 78% |
| **99% (default)** | **68%** | 92% |

**Why the default recall target is 99%.** Recall is the share of truly RISKY scenarios the
screen sends to simulation; anything it skips is never simulated. The threshold is set on the
training data, so recall on a different mix of scenarios can be lower. On the exhaustive
explorer grid (258,048 runs at base load; each fault bus scored by a model that never saw it),
the 95% target caught only 89.7% of RISKY cases (59,568 of 66,372) and 78% of the
unknown-outcome cases, simulating 40%. The 99% target caught 98.1% (65,096 of 66,372) and 96%
of the unknown-outcome cases, simulating 62%. A missed RISKY case is never studied, while a false
alarm costs one simulation, so 0.99 is the default; `--recall 0.95` simulates less.

No fault bus met the solver-hard rule in this dataset, so `screen` relies on the model alone.
On the training dataset, at the 99% target it would have sent 97% of the 624 unknown-outcome
scenarios to simulation. These numbers are for one test system with generic models: retrain on
your own network before relying on them.

## How it works

```mermaid
flowchart LR
    A[Case: IEEE 39-bus<br/>or PSS/E .raw + .dyr] --> B[Scenarios<br/>IBRs, load, fault, clearing time]
    B --> C[ANDES simulation]
    C --> D[Labels<br/>angle, voltage recovery,<br/>PRC-029 ride-through, frequency]
    B --> E[Pre-fault features<br/>SCR, distance, inertia]
    D --> F[(Labeled dataset)]
    E --> F
    F --> G[Classifier<br/>evaluated on unseen fault locations]
    G --> H[Screen new scenarios]
    H --> I[Re-simulate predicted RISKY]
    I --> J[HTML report<br/>and dashboard]
```

## Install

Python 3.11 or newer.

```
pip install ibr-faultscreen
```

From source:

```
git clone https://github.com/ishaibu/ibr-faultscreen
cd ibr-faultscreen
python -m venv .venv
.venv\Scripts\activate             # Windows (macOS/Linux: source .venv/bin/activate)
pip install -e ".[dev]"
```

## Quick start

```
ibr-faultscreen example
```

Runs six scenarios on the IEEE 39-bus case, five three-phase faults and one SLG fault (about a
minute; the very first run takes longer while ANDES prepares its models) and opens an HTML report. Results go to
`example_output/`, with `dashboard.html` next to the report (`ibr-faultscreen example
--dashboard` opens both). Every output folder ignores itself in Git.

## Dashboard

`simulate`, `screen` and `example` write `dashboard.html` next to the report, and
`ibr-faultscreen dashboard results.csv` builds one from any results, dataset or screening file.
It is one HTML file that works offline: views for the overview, network map, scenarios,
failure modes, ride-through, trajectories, the equal-area view and the machine-learning (ML)
screening model; filters by number of IBRs,
clearing time, outcome and failure mode; a zoomable map with "Find bus" and details for any bus;
the criteria and settings used, shown under the title; search, sort and CSV download; print to PDF;
an Auto / Light / Dark switch (Auto follows the device, the choice is remembered in the browser);
laid out for phones. Every dashboard and report ends with a footer line giving the version and the
software and dataset DOIs (Digital Object Identifiers) to cite. It shows the results exactly as
the report does and calculates nothing new: the filters only choose which scenarios are counted.

<p align="center">
  <a href="https://ishaibu.github.io/ibr-faultscreen/demo/"><img src="https://raw.githubusercontent.com/ishaibu/ibr-faultscreen/main/docs/images/dashboard.png" width="760"
  alt="IBR-FaultScreen dashboard: navy sidebar of views, Auto, Light and Dark theme buttons, the settings used, filters, six summary cards, the IEEE 39-bus network map shaded by RISKY share, and the riskiest fault buses"></a>
</p>

## Commands

| Command | What it does |
|---|---|
| `ibr-faultscreen check CASE` | Is a case ready? Lists unsupported PSS/E dynamic models, generators that can become IBRs, power flow status |
| `ibr-faultscreen simulate SCENARIOS.yaml` | Runs your scenarios; writes results, figures, a report and a dashboard |
| `ibr-faultscreen cct --bus 16` | Critical clearing time at one or more buses, with the equal-area view just below and above it (`--fault-type slg`, `--trip 16-17`) |
| `ibr-faultscreen dataset --n 5000` | Generates a labeled dataset in parallel (resumable, with a data card); `--scenarios LIST.csv` runs your own list instead |
| `ibr-faultscreen train dataset.csv` | Evaluates rule, logistic and gradient-boosting models on unseen fault locations; trains one (`--compare` adds five candidate models over repeated runs) |
| `ibr-faultscreen screen --model model.joblib` | Ranks new scenarios and verifies the risky ones by simulation |
| `ibr-faultscreen report results.csv` | Builds the HTML report from any results file |
| `ibr-faultscreen dashboard results.csv` | Builds the interactive dashboard from any results, dataset or screening file |

Add `--help` to any command for its options. A scenario file looks like this:

```yaml
- scenario_id: my_case_1
  load_scale: 1.0
  ibrs: [{gen: 2, kind: solar}, {gen: 6, kind: bess}]
  fault: {bus: 16, clear_time: 0.10}     # seconds; bolted three-phase by default
- scenario_id: my_case_2
  ibrs: [{gen: 2, kind: solar}]
  fault: {bus: 16, clear_time: 0.10, type: slg, trip: 16-17}   # SLG fault; line 16-17 opens at clearing
```

From Python:

```python
from ibr_faultscreen.criteria import default_criteria
from ibr_faultscreen.label import label
from ibr_faultscreen.scenario import FaultSpec, IBRSpec, Scenario
from ibr_faultscreen.simulate import simulate

scenario = Scenario("my_case", ibrs=(IBRSpec(2), IBRSpec(6, kind="bess")),
                    fault=FaultSpec(16, clear_time=0.10))
result = simulate(scenario)                  # ANDES time-domain run
verdict = label(result, default_criteria())  # PRC-029 ride-through and other checks
print(result.status, "RISKY" if verdict.risky else "OK", verdict.reasons)
```

Your own model: `ibr-faultscreen check mycase.raw` (the `.dyr` file with the same name is
picked up automatically, or pass `--dyr`), then use `case: mycase.raw` in the scenario file.

## Fault types, clearing and stability margin

- **Three-phase or single-line-to-ground (SLG).** ANDES simulates the positive sequence
  only, so an SLG fault is represented by its standard symmetrical-component equivalent: a
  shunt Z2 + Z0 + 3Zf at the faulted bus. The negative- and zero-sequence networks are built
  from the case with typical assumptions (line X0 = 3 X1, delta / grounded-wye step-up
  transformers, machine X2 = X''d, and others) listed in
  `src/ibr_faultscreen/data/sequence_data.yaml` and printed on every report; use your own
  with `--sequence-data`. Checked against a hand calculation and against pandapower's
  IEC 60909 single-phase short circuit (`tools/check_sequence_pandapower.py`). IBRs inject no
  negative-sequence current (generic WECC models), so treat SLG results as screening
  estimates.
- **Clearing.** By default the fault is removed and the network restored. With `trip: a-b`
  (or `--trip` for `cct`) the branch between buses a and b opens at the clearing instant, as
  for a fault on that branch cleared by its breakers: the network after the fault is weaker.
  The branch must connect to the faulted bus, and branches whose opening would split the
  network (such as generator step-up transformers) are refused. NERC TPL-001-5.1 Table 1
  category P1 is the loss of a single element with a three-phase fault and Normal Clearing,
  and Requirement R4 part 4.1.1 says no generating unit shall pull out of synchronism for P1;
  this is a screening view of such events, not a TPL-001 assessment. Breaker failure (delayed
  clearing, category P4), reclosing and damping are not modeled, and an IBR with a
  ride-through exposure is flagged but not tripped in the simulation.
- **Stability margin.** Every results file has `angle_spread_max_deg` (largest rotor-angle
  spread between machines) and `angle_ratio` (that spread divided by the angle limit). Above 1
  the angle check fails; 0.8 to 1 is a near miss, as for ride-through.
- **Load.** `--load-model` chooses how loads respond to voltage during the simulation
  (constant impedance by default).

## Criteria

Screening limits live in a YAML file. The built-in file
(`src/ibr_faultscreen/data/criteria_prc029.yaml`) holds the NERC PRC-029 voltage and
frequency ride-through tables (Table 2, "All Other IBR", which covers PV and BESS; and
Table 3), transcribed from the NERC PDF and checked row by row. PRC-029-2 (filed with FERC in
August 2026) has the same Tables 2 and 3 as PRC-029-1; confirm the version in force for your
study. The file's angle, voltage-recovery and frequency limits are **illustrative**: replace
them with your transmission provider's criteria (`--criteria myfile.yaml`). See
`examples/criteria_example.yaml` for the format.

Ride-through time is counted per band by default. PRC-029 Attachment 1 note 7 ("add the
duration within each band") can also be read so that time in a deeper band counts toward the
shallower ones too; `--rt-counting nested` (or `ride_through_counting: nested` in the file)
uses that more conservative reading. For SLG faults the tables are applied to the
per-phase voltage, as PRC-029 Attachment 1 note 5 asks ("the voltage max/min of
phase-to-neutral or phase-to-phase" voltage at the high side of the main power transformer):
the low-voltage bands use the lowest phase and the high-voltage bands the highest
(`--rt-voltage`, default phase-to-neutral). Every results file has an `rt_ratio_max` column: the
largest share of an allowed ride-through time used by any IBR. Above 1 is exposure; 0.8 to 1 is
a near miss worth a look.

## IBR models

Each IBR uses the WECC generic models REGCA1 + REECA1 + REPCA1 in ANDES. Parameter
profiles live in `src/ibr_faultscreen/data/ibr_profiles.yaml`:
`andes_example` (ANDES's example case) and `wecc_mvwg_2019` (the illustrative values
in the WECC MVWG Solar PV Plant Modeling and Validation Guideline, 2019). Neither
represents a specific plant. Choose one per IBR in a scenario file
(`{gen: 2, profile: wecc_mvwg_2019}`) or for a whole dataset (`--ibr-profile`).

**Weak grids.** REGC_A (REGCA1 here) is a current-source model. WECC lists it as approved but
not suitable where the short-circuit ratio (SCR) at the point of interconnection is about 2 to
3 or less; its voltage-source successor REGC_B suits weak grids better
([WECC model summary](https://www.wecc.org/sites/default/files/documents/meeting/2024/Summary%20of%202nd%20Generation%20Generic%20RES%20Models%20%20Rev5.pdf)).
ANDES 2.0.0 does not include REGC_B. In the demo dataset many scenarios are in that range (of
the 4,011 with an IBR, 68% have a lowest SCR below 3 by the tool's conservative estimate), so
treat weak-grid results with extra care.

## Honest handling of solver failures

ANDES cannot solve some bolted faults close to large units, and sometimes "solves" them with
buses stuck at 0 V after clearing (non-physical). IBR-FaultScreen detects both, reruns the case
at milder faults, and labels it **RISKY (confirmed)** when the milder fault is already RISKY or
**RISKY (unresolved)** when it is not, so it never reports a guess as a result. Unresolved
scenarios are left out of model training, and `screen` always simulates scenarios at fault
buses where the solver often fails. See "Unsolvable bolted faults" in `docs/design-spec.md`.

## Validation

The validation tests in `docs/design-spec.md` §14 run on every push (GitHub Actions),
including a single-machine critical clearing time checked against the equal-area criterion,
determinism of the dataset, evaluation on unseen fault locations, and "no RISKY verdict from a
prediction alone". Hand checks are recorded in `docs/verification.md`. Abbreviations are
explained in `docs/glossary.md`.

## Documents

- `docs/design-spec.md`: scope, decisions, methods, tests, limitations
- `docs/verification.md`: independent hand checks
- `docs/glossary.md`: abbreviations and terms
- `CHANGELOG.md`: what changed in each version
- `examples/colab_quickstart.ipynb`: run in the browser with Google Colab
- `examples/walkthrough.ipynb`: step-by-step notebook
- `tools/build_demo.py`: rebuilds the interactive demo from a dataset
- `tools/explorer_scenarios.py`, `tools/explorer_data.py`: the scenario list and the data behind the explorer and quiz

## Contributing

Questions, bug reports and ideas are welcome: open an
[issue](https://github.com/ishaibu/ibr-faultscreen/issues) (templates help you include what is
needed). Please never attach confidential network models; an anonymized description or the
IEEE 39-bus case is enough. See `CONTRIBUTING.md`.

## How to cite

If you use IBR-FaultScreen, please cite the software, and the dataset if you use it:

> Ibrahim, S. (2027). *IBR-FaultScreen: fault-scenario screening for grids with
> inverter-based resources* (Version 0.5.0) [Computer software]. Zenodo.
> https://doi.org/10.5281/zenodo.23290219

> Ibrahim, S. (2027). *IBR-FaultScreen fault-screening datasets: 20,000 sampled and 258,048
> exhaustive fault scenarios on the IEEE 39-bus system with inverter-based resources*
> (Version 3.0) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.23290449

These DOIs always point to the latest version; each version also has its own DOI on its
Zenodo page. GitHub's "Cite this repository" button (from `CITATION.cff`) gives APA and
BibTeX.
