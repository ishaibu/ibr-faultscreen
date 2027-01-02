# Changelog

All notable changes are listed here. Versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.5.0] - 2027-01-02

### Added
- Demo explorer: fault type (three-phase or SLG) and "after clearing" (network
  restored, or the most heavily loaded branch at the fault bus opened) controls,
  nine clearing times (2 to 30 cycles), and a rotor-angle critical clearing time
  range for each case. Links such as `#explore=g26-b16-c6-slg-trip`; older links
  still open. Buses where no branch can be opened without splitting the network
  (19 and 20) show "no line-trip case".
- Single-line-to-ground (SLG) faults (`fault_type: slg` in scenario files,
  `--fault-type slg` for `cct`). ANDES is a positive-sequence simulator, so an
  SLG fault is represented by the standard symmetrical-component equivalent: a
  shunt Z2 + Z0 + 3 Zf at the faulted bus. The negative- and zero-sequence
  networks are built from the case with typical assumptions in a new
  sequence-data file (`data/sequence_data.yaml`; `--sequence-data` to use your
  own). Checked by a two-bus hand calculation and against pandapower's IEC 60909
  single-phase short circuit on all 29 load buses of the IEEE 39-bus case
  (`tools/check_sequence_pandapower.py`; largest difference 3e-6 %).
- Per-phase ride-through check for SLG faults. PRC-029-1 and PRC-029-2,
  Attachment 1, note 5, apply the tables to "the voltage max/min of
  phase-to-neutral or phase-to-phase" voltage at the high side of the main
  power transformer. The phase voltages are rebuilt from symmetrical components
  while the fault is on; the low-voltage bands use the lowest phase and the
  high-voltage bands the highest. New setting `ride_through_voltage`
  (`phase_to_neutral` default, `phase_to_phase`, `positive_sequence`) and
  option `--rt-voltage`.
- Faults cleared by opening a branch (`trip: a-b` in scenario files,
  `--trip a-b` for `cct`): the branch between buses a and b, which must connect
  to the faulted bus, opens at the clearing instant, so the network after the
  fault is weaker. Branches whose opening would split the network (such as
  generator step-up transformers) are refused. Checked against a hand-calculated
  single-machine critical clearing time with a weaker post-fault network
  (0.142 s simulated vs. 0.1425 s by the equal-area criterion). The sampled
  dataset clears two thirds of its faults this way (`--trip-share`); the
  explorer adds, at each fault bus, the branch with the largest base-case flow.
  New column `trip_branch`; two new features (`line_trip`,
  `post_fault_sc_ratio`).
- Rotor-angle stability margin: `angle_spread_max_deg` (largest rotor-angle
  spread between machines) and `angle_ratio` (that spread / the angle limit;
  0.8 to 1 is a near miss) in every results file, with an "Angle use" column
  and a "Rotor-angle margin" chart in the dashboard.
- `--load-model` for the simulation: constant impedance (default, unchanged),
  constant current, constant-current P with constant-impedance Q, or your own
  ZIP shares.
- Dataset sampling: fault type (`--slg-share`, default 0.5), clearing time 2 to
  30 cycles (was 3 to 18), load 0.70 to 1.10 × base (was 0.90 to 1.10). New
  columns `fault_type`, `clear_cycles_nearest`, `sequence_data`, `load_model`.
- New features for the screening models: fault type, negative- and
  zero-sequence Thevenin impedance at the fault bus, X0/X2, the fault shunt
  impedance and the zero-sequence distance to the nearest IBR. Datasets made
  with earlier releases still train with the earlier feature set.
- `train --compare`: compares the rule, logistic and gbm models with five
  candidates (monotonic gbm, calibrated gbm, random forest, one model per
  failure mode, and a margin model) over repeated runs, and states which
  default the decision rule picks.
- Explorer scenario list: both fault types and nine clearing times (2, 3, 5,
  6, 9, 12, 18, 24 and 30 cycles).
- Dashboard: Fault type and Load filters; the clearing-time slider snaps to the
  nine standard steps; RISKY share by fault type and by load level; failure
  modes by fault type; fault type and load columns; settings chips for fault
  types, clearing range, load range, load model, sequence data and the
  ride-through voltage. Trajectories of an SLG fault add a per-phase voltage
  panel at the IBR buses.
- Report: settings line and a fault-type column.
- Equal-area view: move the cursor over the chart (or touch it) to read the
  equivalent rotor angle, time, Pe, Pm, Pm − Pe and the accelerating and
  decelerating areas accumulated so far, with markers on both curves.

### Changed
- Default recall target raised from 0.95 to 0.99 (`train --recall`). On the
  exhaustive explorer grid, scored by models that never saw each fault bus, 0.95
  caught 89.7% of RISKY cases while simulating 40%; 0.99 caught 98.1% while
  simulating 62%. `--recall 0.95` keeps the earlier behavior.
- `screen --borderline` now defaults to 0 (was 0.15). With the lower 0.99
  threshold, a fixed 0.15 band would send nearly every scenario to simulation;
  the recall target now sets the safety margin.
- `ibr-faultscreen example` runs six scenarios (adds one SLG fault).
- Results from 0.5.0 (20,000-scenario dataset, 258,048-run explorer) replace the
  0.4.0 numbers in the README, the demo and the Colab notebook.
- Bad input values (for example a tripped branch that does not connect to the
  faulted bus, or duplicate scenario ids) now end with a one-line
  `error: ...` message and exit code 2 instead of a Python traceback.

### Fixed
- Equal-area view: when the electrical power just after clearing is still below
  the mechanical power, the machines keep gaining energy until the two meet. That
  piece is now part of the accelerating area (the textbook construction) instead
  of being netted out of the decelerating area, and a point is inserted exactly
  where Pe crosses Pm. The shading no longer shows a blue sliver above a curve
  that is still below Pm. The energy balance (accelerating minus decelerating) is
  unchanged.
- Printing the dashboard or report: bars and colors print without the
  browser's "Background graphics" option; light colors in print also in dark
  mode; views with no data no longer print as empty pages; the first view
  starts on page 1; long tables continue across pages instead of overlapping
  the content below; the browser's own print command draws every view first.

## [0.4.0] - 2026-12-12

Results are unchanged: the same simulations, labels, model and demo dataset
(dataset version 2.0). This release brings the dashboard and report in line
with the other grid screening tools by the same author.

### Added
- Dashboard and report: an Auto / Light / Dark color theme switch. Auto follows
  the device setting; a Light or Dark choice is remembered in the browser.
  Printing always uses the light theme.
- Dashboard: the criteria and settings used (case, number of scenarios,
  criteria file, ride-through counting, simulator version) shown as chips under
  the title.
- Dashboard: "Find bus" box next to the map zoom buttons; it zooms to the bus
  and selects it.
- `tools/prerelease_check.py` now also checks the README version line, the
  README "How to cite" version and that the changelog date matches
  `CITATION.cff`.

### Changed
- Dashboard and report footer: "Screening only · IBR-FaultScreen vX.Y.Z ·
  Developed by Shaibu Ibrahim, P.E. · Cite: doi:… · Dataset: doi:… ·
  GPL-3.0-or-later", with the software and dataset DOIs as links.
- Result colors follow the shared palette of the tool suite: red #d92d20
  (RISKY), amber #dc6803 (watch), green #079455 (OK).
- Report: neutral gray palette and the system font (no web font download), as
  in the dashboard; the header shows the theme switch.
- The dashboard header has a teal underline, as in the other tools.
- Colab quick start installs `ibr-faultscreen>=0.4.0`.

## [0.3.1] - 2026-11-29

### Fixed
- Dashboard: a ride-through exposure in the frequency envelope was also counted
  as a frequency failure. Failure modes are now read from the name that starts
  each reason. The demo data had no such case, so its counts are unchanged. The
  same fix in the demo's explorer-data builder.
- Dashboard: a fault bus is called solver-hard only when it has at least 10
  faults in the file (one unresolved run no longer marks a bus solver-hard), and
  the wording no longer says `screen` will simulate it.
- `dataset`: resuming a `progress.csv` started by a different version kept the
  new column order under the old header, shifting the columns of the new rows.
  It now resumes with the file's own columns and prints a note.
- `dashboard` and `report` with a mistyped file name print
  `error: file not found: …` instead of a Python traceback.
- `dashboard --note` text is shown as text, not as HTML.

### Changed
- `dashboard` and `report` of an existing file: the criteria come from
  `--criteria-note`, else from `data-card.md` next to a dataset, else read
  "criteria not stated (add --criteria-note)" instead of "not recorded". The
  network comes from `--case`, else the file's `case` column, else IEEE 39-bus.
- `screen`: the dashboard's ML screening model view now includes the evaluation
  (recall, precision, AUC, AP, study effort) from `evaluation.json` next to the
  model.
- GitHub workflows run on `ubuntu-24.04` instead of `ubuntu-latest`.
- README: Python and License badges link to PyPI and the license; a note on
  weak grids and the REGC_A model.

## [0.3.0] - 2026-11-15

### Added
- **Dashboard**: `ibr-faultscreen dashboard FILE.csv` turns a dataset, results or
  screening file into one self-contained HTML page (works offline): a sidebar of
  views (Overview, Network map, Scenarios, Failure modes, Ride-through,
  Trajectories, Equal-area view, ML screening model, Critical clearing time,
  Method & assumptions),
  filters that stay in place (number of IBRs, clearing time, outcome, failure
  mode), summary cards, a zoomable network map with details for any bus, a
  searchable and sortable scenario table with CSV download, print to PDF, and a
  dark mode. Laid out for phones, tablets, desktops and wide screens (two
  trajectory charts per row). `simulate`, `screen` and
  `example` write `dashboard.html` next to `report.html` (`--open-dashboard`, or
  `example --dashboard`, opens it). The report is unchanged.
- **Ride-through near misses**: a new `rt_ratio_max` column (results, dataset and
  screening files) gives the largest share of an allowed ride-through time used
  by any IBR (time spent in a band / the band's minimum ride-through time). Above
  1 is exposure, 0.8 to 1 a near miss, `inf` time in a band where tripping is
  permitted at once.
- **Ride-through counting option** for the open reading of PRC-029 Attachment 1
  note 7: `per_band` (default, unchanged results) or `nested` (more
  conservative: time at 0.6 pu also counts toward the 0.70-0.90 pu band).
  Set `ride_through_counting` in a criteria file or use `--rt-counting` on
  `example`, `simulate`, `cct`, `dataset` and `screen`.
- `check` warns when a generator's bus has no step-up transformer, or more than
  one, because its ride-through is then checked at its own bus.
- Tests run on Python 3.11, 3.12 and 3.13.

### Changed
- Criteria file and documentation cover **PRC-029-2** (adopted by the NERC Board
  on August 18, 2026; filed with FERC on August 28, 2026). Its Tables 2 and 3
  have the same values as PRC-029-1, so the envelopes and results are
  unchanged. Confirm the version in force and its effective date for a study.
- A scenario whose bolted fault cannot be solved but whose milder fault is
  already RISKY ("confirmed") now takes its failure-mode flags from the milder
  fault, so counts by failure mode include it (`sim_fail` stays set). Labels
  (RISKY / OK) are unchanged.
- `screen`: a borderline or solver-hard scenario left unsimulated because the
  `--max-verify` budget ran out now reads "needs simulation (...), not yet
  verified" instead of a plain OK.
- Report: the "riskiest fault buses" line counts only buses with a RISKY
  scenario and gives the count ("bus 6 (135 of 172 RISKY)"); unverified
  verdicts are marked in amber; the trajectory animation also starts when the
  browser does not report the section as visible.
- IBR current plots show the reactive current after its lower limit, as the
  converter applies it, and the axis extends when a current is above 1.15 pu.
- `cct`: when a milder fault is still stable at the search limit, the text says
  its CCT is above that limit.
- `pandas` is capped below version 4 (pandas 3.1 already warns about changes
  that ANDES 2.0.0 relies on).
- Demo: the dashboard is the main page (with the explorer and quiz); the report
  moves to `demo/report/`. Its overview says which counts come from the 5,000
  sampled scenarios and which from the 37,120-run explorer set. Built from the same 5,000-scenario dataset (made
  with 0.2.0), so it has no near-miss figures; the failure modes of confirmed
  scenarios are read from their milder fault's reasons.
- Colab notebook: the clearing-time sweep shows the tool's verdicts without the
  solver's own log messages.
- Documentation: maintainer working notes removed from the repository;
  `examples/README.md` lists the examples.

### Fixed
- Pre-fault features (SCR, short-circuit level, electrical distances) now
  convert line, transformer and machine impedances to the system base using the
  equipment's rated voltage, as ANDES does. Cases where a rating differs from the
  bus voltage (some PSS/E imports) gave wrong features; the IEEE 39-bus case is
  unaffected (identical values).
- Replacing a generator with an IBR checks the slack, the dispatch and the
  step-up transformer before anything is removed, so a rejected request leaves
  the case unchanged.

## [0.2.0] - 2026-10-24

### Added
- **Equal-area view** of every simulated scenario: the machines are reduced to a
  single-machine equivalent built from the simulated trajectories (the leading
  group is the machines that swing furthest during the first swing), and the
  accelerating and decelerating areas are drawn (fifth panel of each PNG figure,
  animated in the interactive report). Checked against the textbook
  single-machine case (`tests/test_equal_area.py`, `docs/verification.md` §3).
- `cct` shows the equal-area view just below and just above the critical
  clearing time and saves a side-by-side figure with `--out`
  (`--no-equal-area` skips it).
- `dataset --scenarios LIST.csv` runs any list of scenarios in parallel,
  resumably, with a data card.
- `tools/explorer_scenarios.py`: the scenario list behind the demo's explorer.
- Python: `ibr_faultscreen.equal_area.equal_area(result)`.
- Demo page: **Build your own grid**. Pick which generators become IBRs, the
  fault bus and the clearing time; every one of the 37,120 combinations (base
  load) was simulated in advance (`tools/explorer_scenarios.py`,
  `tools/explorer_data.py`). Each case shows its reason and the screen view: the
  score of a model trained without that fault bus and whether `screen` would
  simulate it. Every case has a shareable link (`#explore=g26-b16-c6`).
- Demo page: **quiz** (guess RISKY or OK for ten real cases, scored against the
  screening model).
- `examples/colab_quickstart.ipynb`: run in Google Colab with nothing to install
  (sliders, equal-area view, two-scenario comparison, clearing-time sweep,
  critical clearing time).
- README: animations of the explorer and the equal-area view; Colab badge.

### Changed
- Network map: the IEEE 39-bus case uses a fixed drawing that follows the usual
  one-line arrangement (shared with SCR-Screen); transformers are dashed; the
  map says whether positions are fixed, from the case, or automatic (never
  geographic). On phones the drawing is turned, not mirrored.
- Simulation records each synchronous machine's electrical and mechanical torque
  and inertia (needed for the equal-area view).
- The 5,000-scenario demo dataset was regenerated with this version (same
  scenarios, seed 2026); README numbers, demo and model card are from it. Only
  111 of 5,000 outcomes changed: the 107 of the fix below, 3 whose milder-fault
  rerun was itself a false collapse (now unresolved), and 1 former timeout. Model
  AUC on unseen fault buses 0.86 vs. 0.78 for the rule (0.87 before).
- GitHub workflows use the Node 24 versions of the checkout, setup-python and
  artifact actions.

### Fixed
- A run in which a bus snapped to exactly 0 V at the clearing instant and stayed
  there (or the faulted bus never recovered) was reported as angle instability
  when it stopped on the angle limit before the 0.1 s false-collapse rule
  applied. It now counts as non-physical, and the milder-fault check handles
  it. A bus that only decays toward zero as machines slip apart is not flagged. In the 5,000-scenario dataset
  published with 0.1.0 this affected 107 of the 391 angle-unstable scenarios
  (now 82 RISKY confirmed, 25 RISKY unresolved).

## [0.1.0] - 2026-10-09

First public release.

### Added
- Scenario definitions (YAML/CSV) and IBR conversion: synchronous machines on the
  IEEE 39-bus case (or a PSS/E `.raw` + `.dyr` case) replaced by WECC generic IBR
  models REGCA1 + REECA1 + REPCA1, with selectable parameter profiles.
- Simulation wrapper (ANDES): every run ends as completed, stopped on angle,
  power-flow failure or simulation failure; finer-step retry; detection of
  non-physical solutions (negative voltage, buses held at 0 V).
- Milder-fault check: bolted faults that cannot be solved are rerun at milder faults and labeled
  RISKY (confirmed) or RISKY (unresolved).
- Screening criteria: rotor-angle spread, voltage recovery, frequency and RoCoF,
  and ride-through exposure against NERC PRC-029-1 Tables 2 and 3 (built in).
- Critical clearing time by bisection, reported as a lower bound when bolted runs fail.
- Labeled dataset generator (seeded, parallel, resumable, with timeouts) and an
  automatic data card.
- Screening models (fitted rule, logistic regression, gradient boosting) evaluated on
  unseen fault locations; screen-then-verify; explanations; model card.
- Self-contained HTML report that works on phones, tablets and desktops: animated
  network map with a Play button, ranked table that becomes cards on narrow screens,
  and interactive trajectories drawn in the browser (hover read-out, PNG download).
- Review figures (PNG) for every simulated scenario.
- Interactive demo report on GitHub Pages (IEEE 39-bus, 5,000 scenarios), built by
  `tools/build_demo.py`; animated previews in the README.
- Contributing guide and issue templates.
- Command line: `ibr-faultscreen example | check | simulate | cct | dataset | train | screen | report`.
- Validation tests (design spec §14), run on Python 3.11 and 3.13 for every push.

### Fixed before release
- An IBR's lower reactive-current limit is now -Imax (the ANDES example's 0 stopped
  an IBR from absorbing reactive power, so generator 8 failed to initialize).
- A failed dynamic initialization is always reported as a simulation failure
  (ANDES keeps simulating afterwards; such runs were counted as completed).
- Default time step is one cycle (1/60 s) instead of two: the two-cycle step
  overstated IBR overvoltage right after fault clearing and flipped some
  ride-through labels.
- A non-physical answer (negative voltage, bus held at 0 V) is now retried at
  finer steps like any solver failure, instead of being reported as a failure
  at once. Many bolted faults that looked unsolvable now solve.
- `screen` always simulates scenarios at solver-hard fault buses and at buses not
  in the training data; the model card reports this, the study effort at
  recall 0.90/0.95/0.99, and how many unknown-outcome scenarios the model alone
  would have passed.
- Gradient-boosting settings re-chosen on the full dataset (AUC 0.87 on fault
  buses never seen in training, for the published 5,000-scenario dataset).
- The data card shows ride-through exposure by envelope band and unknown
  outcomes by fault bus.

### Known limitations
- RMS positive-sequence simulation; balanced faults only.
- Generic IBR models; parameter profiles are illustrative, not a specific plant.
- Some bolted faults close to large units cannot be solved by ANDES 2.0.0 (see the
  milder-fault check).
- Angle, voltage-recovery and frequency limits in the built-in criteria file are
  illustrative; replace them with your transmission provider's criteria.
