# IBR-FaultScreen design spec (v0.3)

*Updated 2026-10-23. Author: Shaibu Ibrahim, P.E. License: GPL-3.0-or-later.
Abbreviations are explained in `docs/glossary.md`.*

Labels used in this document:
**[Fact]** verified, with how it was verified ·
**[Assumption]** a working choice to confirm or replace ·
**[To verify]** must be checked before relying on it.

---

## 1. Purpose

IBR-FaultScreen simulates many fault scenarios on a grid with solar, wind, and
battery storage (inverter-based resources, IBRs). It flags risky scenarios
(instability, slow voltage recovery, ride-through exposure), and it trains a
fast classifier, so engineers know which contingencies to study in detail first.

It is a **screening** tool. It prioritizes detailed studies; it does not replace
them.

## 2. Users and use cases

| User | Question the tool answers |
|---|---|
| Interconnection study engineer (developer or consultancy) | Which contingencies near my point of interconnection (POI) are riskiest, and why? |
| Utility planning or protection engineer | How do critical clearing times (CCTs) change as IBR penetration grows? |
| Researcher | A reproducible, labeled IBR fault dataset and baseline models. |
| Manager or non-engineer stakeholder | A one-page, plain-language summary of where the risk is. |

## 3. Scope

**In v0.1**
- IEEE 39-bus system with IBRs at selectable buses and penetration levels.
- User-supplied models in PSS/E `.raw` + `.dyr` format, loaded through ANDES.
- Balanced three-phase faults (bolted and through an impedance); CCT per location.
- Multi-label risk outcome per scenario, plus an overall RISKY / OK label.
- Labeled dataset with a data card; classifier with honest held-out evaluation.
- Outputs: tables, plots, an animated network map, a CCT table, and a one-page summary.

**Added in v0.2**
- Equal-area view of each scenario (single-machine equivalent) and around the CCT.
- Fixed IEEE 39-bus map layout; run any scenario list in parallel (`dataset --scenarios`).
- Demo page: "Build your own grid" explorer (every combination simulated in
  advance), shareable links, quiz mode.

**Added in v0.3**
- Dashboard (`ibr-faultscreen dashboard`, and `dashboard.html` from `simulate`,
  `screen` and `example`): the same results as the report, as an application with
  views, filters and a zoomable map. It calculates nothing new.
- Ride-through near misses (`rt_ratio_max`) and a counting option for PRC-029
  Attachment 1 note 7 (`per_band` or `nested`).
- PRC-029-2 noted (same Tables 2 and 3 as PRC-029-1).

**Added in v0.5**
- Single-line-to-ground (SLG) faults through the positive-sequence equivalent
  (shunt Z2 + Z0 + 3Zf), with sequence networks built from the case and a
  replaceable sequence-data file (§7a).
- Per-phase ride-through check for SLG faults (PRC-029 Attachment 1 note 5).
- Faults cleared by opening a branch at the faulted bus (§6), and a rotor-angle
  stability margin (`angle_ratio`).
- Load range 0.70–1.10 × base, clearing times 2–30 cycles, a load-model option,
  candidate screening models compared over repeated runs.

**Later (not in v0.5)**
- A settings file per IBR (study settings vs. as-left settings), and comparing two
  runs side by side.
- Breaker failure (delayed clearing), reclosing, and damping of post-fault
  oscillations.
- Grid-forming vs. grid-following comparison (first confirm which grid-forming
  models ANDES provides).
- IEEE 118-bus scalability demo (needs documented assumed dynamic data).
- PSLF and other formats; faults part-way along a line; N-1-1.

**Out of scope**
- EMT simulation; unbalanced-fault IBR behavior (negative-sequence current).
- Relay coordination and protection settings.
- Proprietary (OEM) inverter models.

## 4. Key decisions

| Topic | Decision |
|---|---|
| Base test system | IEEE 39-bus (ANDES `ieee39/ieee39_full.xlsx`) |
| Simulation engine | ANDES (Python, RMS positive-sequence) |
| License | GPL-3.0-or-later |
| Meaning of "fault classification" | Scenario risk classification by failure mode |
| Criteria | All four in §8; every threshold user-editable; defaults entered by the author from the standard texts |
| IBR models | Grid-following solar + BESS (discharging or idle only, see §5); grid-forming later |
| Fault types | Three-phase (bolted + impedance) only in v0.1 |
| Users' own models | PSS/E `.raw/.dyr` import in v0.1 |
| Machine-learning approach | Gradient boosting (scikit-learn) plus rule and logistic baselines |
| Unsolvable bolted faults (the **milder-fault check**) | Bolted (1e-4 pu) stays the default. If it cannot be solved, rerun at 0.001 then 0.003 pu as a diagnostic: milder fault RISKY → "RISKY (confirmed)"; milder fault OK → "RISKY (unresolved)", study in a commercial RMS tool or EMT. NERC TPL-001-5.1 specifies no fault impedance |
| Default IBR parameter profile | `andes_example` (decided 2026-10-09). `wecc_mvwg_2019` stays available (`--ibr-profile`, or `profile:` per IBR). On the same 28 scenarios `andes_example` solved far more often (4 vs. 15 failures, all 15 unresolved) and the labels agreed on every scenario both solved (13 of 13). See §16 item 1 |
| Default time step and retries | One cycle (1/60 s) instead of ANDES's two cycles (decided 2026-10-10): the two-cycle step overstates post-clearing IBR overvoltage (§5). Non-physical answers are retried at finer steps like solver errors. Slower, especially for hard cases |
| Unknown outcomes in screening (**solver-hard fault buses**) | `screen` always simulates scenarios at fault buses where at least 20% of the training dataset's scenarios had an unknown outcome, and at buses not in the dataset (decided 2026-10-10). The model alone would pass about 40% of unknown-outcome scenarios unsimulated, and solver failure is not predictable from the features (AUC 0.56 on unseen buses) |

## 5. Engine facts (ANDES 2.0.0)

- **[Fact]** The IEEE 39-bus case ships with full dynamic data: 10 GENROU machines,
  TGOV1N governors, IEEEX1 exciters, IEEEST stabilizers. Verified by running it
  in a sandbox and on the author's laptop (2026-10-07, exit code 0 at tf = 20 s).
- **[Fact]** WECC generic IBR models are available: REGCA1, REECA1, REECB1, REPCA1;
  wind models WTDTA1, WTARA1, WTPTA1, WTTQA1; grid-forming REGF1–3.
- **[Fact]** The `ieee14_solar` case (REGCA1 + REECA1 + REPCA1) runs cleanly,
  including a line trip at 1.0 s and reclose at 1.1 s.
- **[Fact]** PSS/E RAW versions 32, 33 and 34 are parsed. Other versions fall back
  to the v33 format with a warning. **[To verify]** behavior on v35 files, which
  many transmission providers now use.
- **[Fact]** 41 `.dyr` model names are parsed, including GENROU, GENSAL, GENCLS,
  common exciters and governors, REGCA1, REECA1, REECB1, REPCA1 and the WT models.
  Unlisted models (including OEM user-written models) are not supported. The
  `check` command lists them for the user.
- **[Fact]** A replaced machine is converted to REGCA1 + REECA1 + REPCA1 by
  editing the case tables: the machine and every control linked to it
  (governor, exciter, stabilizer) are removed, not just disabled. Flat runs of
  20 s then hold steady state exactly, with one to three IBRs.
- **[Fact]** ANDES's REECA1 fixes its minimum active current at zero, and
  REECC1 (the WECC battery controller) is not in ANDES 2.0.0. So a BESS uses the
  same models as solar and must be discharging or idle; a charging dispatch is
  rejected with a clear error. Charging BESS waits for a battery controller in ANDES.
- **[Fact]** IBR parameters are copied from ANDES's `ieee14_solar` example.
  The voltage-dependent current limit tables are capped at the inverter current
  limit, which ANDES needs for a consistent initialization.
- **[Assumption]** Inverter current limit 1.1 pu on the IBR rating (user-editable).
- **[To verify]** IBR control parameters. With the example converter time
  constant (Tg = 0.1 s), reactive current reached only about 0.6 of the current
  limit during a 0.1 s bolted fault. Review Tg, Kqv and Vdip against typical
  plant settings and IEEE 2800 expectations.
- **[Fact, corrected during development]** ANDES 2.0.0 sometimes shrinks its
  final time step to zero exactly at the end time and returns exit code 1,
  although the run reached the end. It is not caused by the case's disabled
  event (the first explanation was wrong). Running to the end time plus 1 µs
  fixes it, and also made short runs about 10 times faster in testing.
- **[Fact]** ANDES stops a run when the rotor-angle spread exceeds
  `ddelta_limit` (180° by default); the tool records this as `stopped_angle`.
- **[Fact]** Near the stability boundary, a coarse step can fail to converge at
  the clearing instant; a finer-step retry fixed the cases tested. A step study
  at bus 16 (steps from 1/30 s to 1/480 s) gave the same peak angle spread.
- **[Fact, dataset review 2026-10-10]** The two-cycle step does NOT give the same
  IBR high-side voltage right after clearing. In 18 rechecked dataset scenarios,
  2 of 8 labeled RISKY only for a one-sample excursion above 1.2 pu were OK at
  1/2 and 1/4 cycle (peaks up to 0.04 pu lower); sustained 1.1–1.2 pu cases and
  OK cases did not change. One cycle matched the half-cycle results in all 6
  cases rechecked. The default step is therefore one cycle (1/60 s), about 1.6
  times slower; retries use 1/120 and 1/480 s.
- **[Fact, dataset review 2026-10-10]** A non-physical answer (negative voltage,
  bus held at 0 V) used to be marked `sim_fail` without the finer-step retry that
  solver errors get; 317 of the 875 failures in the two-cycle dataset were of
  this kind. It is now retried like any failure. Rerunning 80 dataset scenarios
  with both changes: 6 of 16 "unresolved" scenarios solved (all OK; their RISKY
  label had come from the solver), 15 of 16 "confirmed" stayed RISKY, all 16
  angle-unstable stayed unstable, and 4 of 32 completed ones changed label
  (post-clearing overvoltage near 1.2 pu, both directions). Bolted faults at
  buses 19 and 20 without IBRs, which failed before, now solve.
- **[Fact]** With near-bolted faults close to large units, ANDES can reach a
  solution with a negative voltage magnitude and then a false voltage collapse
  (bus 19, three-cycle fault, no IBRs, two-cycle step). Such runs are flagged
  `sim_fail` if no finer step solves them.
- **[Fact]** ANDES can also "solve" the post-clearing network with non-faulted
  buses stuck at 0 V (bus 16 fault cleared at 0.19–0.2 s: buses 15, 17, 18 and 24
  at 0.000 pu while bus 16 sits at 0.25 pu, which is impossible through the lines
  between them). Such runs looked like instability. A bus held at or below
  0.01 pu for 0.1 s after clearing (plus 0.05 s settling) is treated as a
  non-physical solution. A genuine pole slip passes through low voltage; it does
  not hold neighbouring buses at exactly zero.
- **[Fact]** ANDES's BusFreq measurement spiked to about 76 Hz after clearing at
  a generator bus while machine speeds moved less than 1 Hz. Bus frequency is
  therefore computed from the voltage angle over a six-cycle window instead.

## 6. Scenario model

A scenario = **operating point** + **disturbance**.

| Part | Parameters |
|---|---|
| Operating point | Load level (fraction of base case); IBR buses; IBR penetration (% of dispatched generation); IBR type (solar or BESS) and control mode; which synchronous machines are displaced |
| Disturbance | Faulted bus; fault type (three-phase or SLG); fault impedance (0 = bolted); fault start time; clearing time; branch opened at clearing (optional) |

**[Assumption]** Until v0.4 every fault was cleared without a topology change
(bus fault, cleared in place). From v0.5 a fault can also be cleared by opening
one branch connected to the faulted bus at the clearing instant: a fault on that
branch next to the bus, cleared by both of its breakers at the same time. Only
branches whose opening keeps the network in one piece are allowed (this leaves
out generator step-up transformers, whose loss is a generator trip, and radial
branches; in the IEEE 39-bus case buses 19 and 20 have no such branch).
**[Fact]** NERC TPL-001-5.1 (checked against the NERC PDF on 2026-12-28):
Table 1 category P1 (single contingency, normal system) is the loss of a
generator, transmission circuit, transformer or shunt device with a 3Ø fault
(SLG for a single pole of a DC line); Table 1 note d says "Simulate Normal
Clearing unless otherwise specified". Requirement R4 part 4.1.1: "For planning
event P1: No generating unit shall pull out of synchronism." Footnote 2: "Single
line to ground (SLG) or three-phase (3Ø) are the fault types that must be
evaluated in Stability simulations for the event described. A 3Ø or a double line
to ground fault study indicating the criteria are being met is sufficient evidence
that a SLG condition would also meet the criteria." Category P4 is a fault plus a
stuck breaker (SLG, delayed clearing); part 4.1.3 asks for acceptable damping of
power oscillations; part 4.3.1.1 for high-speed reclosing where it is used; part
4.3.1.2 for tripping generators whose high-side voltage falls below their known or
assumed low-voltage ride-through capability. The tool's line-trip scenarios are a
screening view of P1-type events, not a TPL-001 assessment: delayed clearing,
reclosing and damping are not modeled, and a ride-through exposure is flagged
but the IBR is not tripped in the simulation. NERC Glossary of Terms (checked
2026-12-28): Normal Clearing is "A protection system operates as designed and the
fault is cleared in the time normally expected with proper functioning of the
installed protection systems." The tool's clearing time is a user or sampled
value, not a protection model, so it stands in for that "time normally expected".
The sampled dataset clears two thirds of its faults by opening a
random allowed branch at the bus; the explorer uses, at each fault bus, the
allowed branch with the largest base-case active-power flow.

**Contingency set.** Normally cleared faults at the POI and nearby buses first,
ranked by electrical distance, then system-wide. This mirrors common
interconnection-study practice. **[To verify]** with users.

## 7. Simulation

1. Load the case (built-in 39-bus or user `.raw/.dyr`).
2. Apply the operating point: redispatch, add IBRs, remove displaced machines and
   their controls completely (not just disabled; see §5).
3. Run the power flow. If it fails, label the scenario `pf_fail` (never crash).
4. Run the time-domain simulation with the fault, to the end time plus 1 µs
   (see §5), with a one-cycle step. Default end time 10 s. **[Assumption]**
5. Save trajectories: bus voltage magnitudes and angles, machine angles and
   speeds, IBR active and reactive current.
6. Every run ends as `completed`, `stopped_angle` (ANDES stopped it at the angle
   limit), `pf_fail` or `sim_fail`. A numerical failure or a non-physical answer
   (negative voltage magnitude, or a bus held at 0 V after clearing) is retried
   with finer steps (1/120 s, then 1/480 s); if every step fails, the run is
   `sim_fail`. Failed runs are kept in the dataset and shown in the report. The
   parallel dataset runner adds a wall-clock timeout per scenario.
7. A bus held at ~0 V after clearing counts as non-physical either when it lasts
   0.1 s (after a 0.05 s settling delay), or when it lasts until the run stopped
   early on the angle limit. **[Fact]** The second case was added in v0.2.0:
   re-simulating the 391 angle-unstable scenarios of the 5,000-scenario dataset
   (published with v0.1.0) showed 107 in which a bus (the faulted bus or
   another) snapped to exactly 0 V at the clearing instant and stayed there
   while the rotor-angle spread grew another 39–91° (median 66°; in the 101 of
   them that solve at the first step size). Clearing a fault cannot do
   that, so these are numerical. ANDES had reported them as angle instability
   because the run stopped before the 0.1 s rule could apply; finer steps
   (1/120, 1/480 s) did not change them. The added rule requires the artifact's
   signature: the bus is the faulted bus and never rose above ~0 V after
   clearing (it must recover once the fault is removed) or it snapped from a real voltage to ~0 V at the clearing instant,
   and the run stopped early. A bus that only decays toward zero as machines
   slip apart (a real pole slip) is not flagged. In v0.2.0 they go through the
   milder-fault check like any unsolvable bolted fault: 82 became RISKY
   (confirmed) and 25 RISKY (unresolved), which are left out of training.

## 7a. Single-line-to-ground faults (v0.5)

**[Fact]** ANDES 2.0.0 is a positive-sequence RMS simulator; its Fault model is a
three-phase shunt `rf + j xf`. An SLG fault on phase a at bus k is represented by
the standard symmetrical-component equivalent: the shunt is set to
Z2_th + Z0_th + 3Zf, the negative- and zero-sequence Thevenin impedances at k plus
three times the fault impedance. The current into it is the sequence current of
the SLG fault (I1 = I2 = I0). With Z2_th = Z0_th = 0 it reduces to a three-phase
fault through 3Zf (unit test).

The sequence networks are built after the power flow (`sequence.py`), with the
assumptions in `data/sequence_data.yaml` (all **[Assumption]**, typical screening
values, replaceable): line Z0 = 3 Z1 (R and X) and B0 = 0.6 B1; machine
X2 = X''d (the case's `xd2`, which the positive-sequence machine model also uses);
generator step-up and IBR main transformers delta on the generator side, grounded
wye on the high side (a zero-sequence path to ground at the high side); other
transformers grounded wye on both sides; a machine with no step-up transformer
(bus 39) treated as a grounded source with X0 = X2; fixed shunts grounded; loads
constant impedance in the negative sequence and absent from the zero sequence;
IBRs open in the negative sequence (no negative-sequence current, as in the
positive-sequence WECC models). The bundled IEEE 39-bus `xd2` values are small
(ANDES warns that xl > xd2), which makes SLG faults more severe than a larger X2
would.

While the fault is on, phase voltages at any bus m are rebuilt from V1m (simulated),
V2m = −Z2(m,k)·I1 and V0m = −Z0(m,k)·I1 (Fortescue). After clearing the network is
balanced and every phase equals V1. The ride-through tables use the lowest phase for
the low-voltage bands and the highest phase for the high-voltage bands, as PRC-029
Attachment 1 note 5 asks (phase-to-neutral by default; phase-to-phase or positive
sequence as options).

**Checks:** a two-bus hand calculation (`docs/verification.md` §5); an independent
recheck with pandapower's IEC 60909 single-phase and three-phase short-circuit
calculation on all 29 load buses (§6; largest difference 3 × 10⁻⁶ %); the limit
case; the faulted phase at 0 V at the faulted bus for a bolted fault. In the
500-scenario pilot (2026-12-28) SLG faults were less often RISKY than three-phase
faults at every clearing time (19% vs. 59% overall).

## 8. Screening criteria

Every threshold is user-editable. Defaults are stored in one settings file, and
every report records the values and the standard versions used.

| Criterion | Definition | Default |
|---|---|---|
| Angle stability | Maximum rotor-angle separation between any two synchronous machines during the simulation | 180° **[Assumption: common screening heuristic; replace with your organization's criterion]** |
| Voltage recovery | Each monitored bus voltage must return above a level within a time after clearing | Illustrative (0.8 pu within 1 s); replace with the transmission provider's criteria |
| Frequency | Frequency nadir/zenith and RoCoF at every bus, measured from the bus voltage angle over a six-cycle window. The fault-on period plus one window after clearing is not checked | Illustrative (59–61 Hz) |
| IBR ride-through exposure | Compare the voltage and frequency at the high side of each IBR's step-up transformer (where PRC-029-1 measures them) with the NERC PRC-029-1 envelopes (IEEE 2800-2022 to follow) | PRC-029-1 Tables 2 and 3 transcribed from the NERC PDF and checked row by row by the author (`src/ibr_faultscreen/data/criteria_prc029.yaml`) |

**Ride-through interpretation.** An RMS generic model does not reproduce how a
specific inverter's protection trips. So the tool reports **exposure**:
- *Inside the must-ride-through region:* the IBR is required to ride through.
  The scenario is reported with the region it reached.
- *Outside the region* (deeper or longer than required): the IBR may trip
  under the standard. The scenario is flagged as a **loss-of-IBR risk**.

**PRC-029-1 rules implemented** (from the NERC PDF, version approved October 8,
2024): time is counted per band, cumulative within any 10 s window for voltage
and any 10-minute window for frequency; band edges follow the table (for
example 0.90–1.05 pu closed, "> 1.05" open below). Not implemented: the
"more than four deviations in 10 s" rule, the frequency condition on the
voltage tables, and the phase-jump and V/Hz exemptions. **[Fact]** PRC-029-2
(adopted by the NERC Board on August 18, 2026; filed with FERC on August 28,
2026) has the same Tables 2 and 3; it changes the hardware-limitation exemption
and adds one for HVDC-connected IBRs with choppers. **[To verify]** the version
in force and its effective date for a given study.

**Counting (note 7).** "Add the duration within each band" is read per band by
default: time at 0.6 pu counts toward the 0.50–0.70 pu band only. The `nested`
option (more conservative) also counts it toward every shallower band (0.70–0.90
pu). Each result records the largest share of an allowed time used
(`rt_ratio_max`); 0.8 to 1 is reported as a near miss.

**Overall label:** RISKY if any criterion is violated, or if the simulation fails.
Otherwise OK. Each individual failure mode is kept as its own label.

## 9. Critical clearing time

- Bisection on clearing time for each fault location and operating point.
- Stable means rotor-angle stable: the run completes and the angle spread stays
  within the limit (the classical definition, checked by the single-machine
  clearing-time test). Voltage recovery and ride-through are judged by the
  labeler, not by the CCT.
- A failed (unsolvable) simulation counts as not stable. If the boundary falls
  on failed runs, the CCT is reported as a lower bound ("at least X ms"), with
  the milder fault's CCT as an upper estimate (milder-fault check).
- Bisection assumes a single stability boundary; every evaluated clearing time
  is kept so this can be checked.
- Default tolerance: half a cycle (8.33 ms at 60 Hz). **[Assumption]**
- Search bracket: user-set minimum and maximum clearing times. If the minimum is
  already unstable, report "CCT below minimum." If the maximum is stable, report
  "CCT above maximum."
- `cct` also shows the equal-area view just below and just above the CCT (two
  extra simulations; `--no-equal-area` skips them).

### Equal-area view (v0.2.0)

The classical equal-area criterion is exact only for one machine against an
infinite bus. For a multi-machine system the tool builds a single-machine
equivalent from the simulated trajectories, as in the SIME and extended
equal-area methods in the literature **[To verify: cite the exact references
before using them in a paper]**:

- Split the synchronous machines into a leading group C and the rest N at the
  largest gap between their angle CHANGES since the fault started (not their
  absolute angles: the 39-bus case already has a large pre-fault gap), at the
  moment of largest spread during the first swing (fault start to 1 s after
  clearing). A gap under 10° is reported as a small swing.
- δ = δ_C − δ_N (inertia-weighted group angles); M = M_C·M_N / (M_C + M_N);
  P_m = M·(ΣP_m,C/M_C − ΣP_m,N/M_N), and the same for P_e. Torques stand in for
  powers (speed near 1 pu), system base.
- First swing: from the fault until the equivalent angle stops increasing
  (stable) or the run ends (unstable). Accelerating area = ∫(P_m − P_e)dδ from
  the fault until P_e first reaches P_m after clearing (often at the clearing
  instant; when the post-fault P_e starts below P_m the machines keep gaining
  energy until the crossing, as in the textbook construction); decelerating
  area = −∫(P_m − P_e)dδ from that crossing to the end of the first swing. A
  point is inserted exactly where P_e crosses P_m (linear interpolation between
  samples), so the split is exact for the trapezoid rule. (Until 0.4 the
  accelerating area stopped at the clearing instant and the post-clearing piece
  was netted out of the decelerating area; the difference of the two areas, the
  energy balance, is the same either way.)
- In a stable first swing the two areas are equal by energy conservation, so the
  view explains stability; it is not a separate test of it. No stability margin
  is extrapolated: the view shows only what was simulated.
- "More than two groups" is noted for unstable cases when a second angle gap is
  at least half the largest and at least 30°.
- **[Fact]** Checked against the textbook single-machine case (ANDES SMIB,
  classical model, no damping): accelerating area within 1% and maximum angle
  within 1° of the hand calculation at 0.10, 0.15 and 0.17 s; unstable at 0.191 s
  (`tests/test_equal_area.py`). On the 39-bus case the areas balance within 3%
  in a stable case.
- It covers rotor-angle stability only. Voltage recovery, ride-through and
  frequency are separate checks.
- IBRs have no rotor angle and are never in either group. They act through the
  network: a converted machine's inertia, synchronizing power and mechanical
  power leave the equivalent, and the IBR's current during and after the fault
  shapes the machines' electrical power. **[Fact]** Example, bolted-like fault
  (x = 0.001 pu) at bus 16 cleared in 0.20 s: no IBRs, accelerating area
  6.53 pu·rad, swing stops at 108°; IBRs on generators 8 and 9, 7.35 pu·rad and
  115° (worse); IBRs on generators 3 and 7, 4.20 pu·rad and 81° (better)
  (v0.5.0 definition; 6.42 and 7.28 pu·rad with the earlier one).

## 10. Dataset

- **Sampling:** Latin hypercube over load level (0.9–1.1) and clearing time
  (0.05–0.30 s); fault buses spread evenly over the 29 network buses; 0–4 IBRs
  on random generators (1–9), 25% batteries. Fixed seed; the same seed gives a
  byte-identical `dataset.csv` (determinism test).
- **Runner:** parallel worker processes, a wall-clock timeout per scenario, and
  resume after interruption (`progress.csv`). Timeouts and errors are labeled
  RISKY, never OK.
- **Size:** 5,000 scenarios on the 39-bus system **[Assumption]**. With the
  two-cycle step, 5,000 took 45 minutes on the author's laptop; with the
  one-cycle step and retries, 59 minutes (v0.1.0). v0.2.0 regenerated it with the
  same seed: 111 outcomes changed (107 false collapses now caught, 3 whose
  milder-fault rerun was also a false collapse, 1 former timeout). Another 16
  rows kept their outcome but changed their reasons and milder-fault record
  (their 0.001 pu rerun is now caught as a false collapse and the 0.003 pu rerun
  confirms instead; one of them also lost its frequency flag); the other 4,873
  rows are identical. SHA-256 `e1b871d0…a2fa16a7`.
- **Explorer dataset (v0.2.0):** every set of 0–4 IBRs on generators 1–9 (256
  sets) × fault buses 1–29 × clearing times 3, 5, 6, 9, 12 cycles, base load:
  37,120 scenarios (`tools/explorer_scenarios.py`), 545 minutes on the author's
  laptop. Outcomes: 24,079 OK, 6,690 RISKY, 2,564 RISKY (confirmed), 3,778 RISKY
  (unresolved), 9 timeouts. Where a dataset scenario nearly matches an explorer
  one (load within 1%, clearing time within 0.15 cycle; 45 cases) the labels
  agree in 44; the other is on a boundary.
- **Dataset (v0.5.0):** 20,000 scenarios, seed 2026, load 0.70–1.10 × base,
  clearing 2–30 cycles, half three-phase and half SLG, two thirds cleared by
  opening a branch; 204.7 minutes on the author's laptop. Outcomes: 11,951 OK,
  4,297 RISKY, 2,023 RISKY (stopped on the angle limit), 1,087 RISKY (confirmed),
  624 RISKY (unresolved), 18 timeouts. SHA-256 `04c02204…5d77ab`.
- **Explorer dataset (v0.5.0):** the 256 IBR sets × fault buses 1–29 × both fault
  types × clearing times 2, 3, 5, 6, 9, 12, 18, 24, 30 cycles, base load, each with
  the network restored and, at the 27 buses that have one, with the heaviest
  branch at the bus opened: 258,048 scenarios, 4,297 minutes on the author's
  laptop. Outcomes: 179,370 OK, 34,989 RISKY, 18,752 RISKY (stopped on the angle
  limit), 12,631 RISKY (confirmed), 11,863 RISKY (unresolved), 443 timeouts.
- **Features (pre-fault only):** see `features.FEATURES`. SCR uses a
  short-circuit model built from the case (machines behind X'd, IBRs not
  contributing); it should be cross-checked against `scr-screen` **[To verify]**.
  Four extra candidate features (including the pre-fault voltage at IBR buses)
  were tried on the first full dataset and added nothing, so they were left out.
- **Labels:** the §8 failure modes, the overall label and, for failed bolted
  faults, the milder-fault check's resolution.
- **Unknown outcomes:** rows whose failure the milder-fault check could not
  resolve (and timeouts) are kept in the dataset but left out of training and
  evaluation by default, because their RISKY label reflects the solver, not the
  grid. The data card lists them by fault bus.
- **Files:** `dataset.csv` (CSV only; Parquet dropped to avoid another
  dependency) and an automatic `data-card.md`. Published on Zenodo with its own
  DOI (10.5281/zenodo.23290449), linked to the software DOI (10.5281/zenodo.23290219) and ORCID.
- **Withdrawn results:** the first demo run (240 scenarios) is withdrawn. Two
  bugs found before v0.1.0 made it unreliable: (1) with the ANDES example's
  Iolim = 0, generator 8 could not absorb reactive power and its dynamic
  initialization failed; (2) ANDES keeps simulating after a failed initialization,
  and the wrapper counted such runs as completed. Both are fixed and tested. The
  first full dataset (two-cycle step, 2026-10-10) is also not published: it was
  used for the review that led to the one-cycle step and the retry of
  non-physical answers (§5).

## 11. Machine learning

1. **Baselines:** fitted rule (RISKY if clearing time ≥ t* or lowest SCR ≤ s*)
   and class-balanced logistic regression.
2. **Main model:** scikit-learn HistGradientBoosting: up to 31 leaves per tree
   (no depth cap), at least 40 scenarios per leaf, 300 iterations, learning rate
   0.05, L2 = 1. Chosen on the first full dataset (depth 3 had suited the small
   demo set). Chosen on the same grouped folds that report the result, so the
   gain is slightly optimistic.
3. **Honest evaluation:** GroupKFold by fault bus with the threshold tuned inside
   each training fold (nested); extra test training on fewer IBRs and testing on
   more. Recall, precision, AUC, average precision (AP), Brier score,
   calibration bins.
4. **Threshold:** largest threshold giving the target recall on RISKY in
   out-of-fold predictions. **[Assumption: 0.99]** (0.95 until version 0.4; raised in
   0.5 because 0.95 caught only 90% of RISKY cases on the exhaustive explorer
   grid, against 98% at 0.99)
5. **Model check:** recall within 0.05 of the target, and better than the rule
   on BOTH AUC and AP (threshold-free, so a pass is not the luck of one cut-off).
6. **Screen-then-verify:** every predicted-RISKY scenario is simulated (and
   any within `--borderline` of the threshold; off by default since 0.5, because
   the 0.99 threshold is already low and a fixed 0.15 band would send nearly
   every scenario to simulation), and every scenario at a solver-hard or unseen fault bus (§4); a
   budget shortfall shows "predicted RISKY, not yet verified". The model card
   reports the study effort (share simulated) at recall 0.90, 0.95 and 0.99 and
   how many unknown-outcome scenarios the model alone would have sent to
   simulation.
7. **Explanations:** permutation importance on held-out fault locations; per
   scenario, the features whose move to the training median lowers P(RISKY) most.
8. **Model card:** written automatically by `ibr-faultscreen train`.
9. **Results:** reported from the dataset made with the one-cycle step. Earlier
   numbers (demo run, two-cycle dataset) are not to be reported (§10).

## 12. Outputs

| Output | Audience |
|---|---|
| Plain-language summary: traffic light, riskiest buses, top 5 risks, what to study next | Managers and non-engineers |
| Animated network map (risk share by bus, slider by number of IBRs) | Everyone |
| Ranked, sortable scenario table with source (simulated/predicted), CSV download | Engineers |
| CCT table (lower bound / milder-fault estimate where bolted runs fail) | Engineers |
| Risk versus IBR share chart | Engineers, managers |
| Interactive trajectories in the report, and PNG figures with criteria overlaid | Engineers, study reports |
| Equal-area view (animated in the report, fifth panel of each PNG, and in `cct`) | Engineers, students |
| Model card and data card | Reviewers |

**Network map layout.** The built-in IEEE 39-bus case uses a fixed drawing that
follows the usual one-line arrangement of that system
(`src/ibr_faultscreen/data/layout_ieee39.yaml`, shared with SCR-Screen so both
tools draw it the same way); transformers are dashed. Other cases use their own
bus coordinates when every bus has them, otherwise an automatic force-directed
layout. The map says which, and that positions are not geographic. On phones the
drawing is turned a quarter turn (not mirrored).

The report is one self-contained HTML file in the shared style of the tool suite
(neutral grays, teal rule, system font, result colors red #d92d20, amber #dc6803,
green #079455), with an Auto / Light / Dark switch (printing always uses light),
responsive on phones, tablets and desktops, with reduced-motion support. Its
trajectory player stays a light panel in both themes. Every dashboard and report
ends with the footer line "Screening only · IBR-FaultScreen vX.Y.Z · Developed by
Shaibu Ibrahim, P.E. · Cite: doi:… · Dataset: doi:… · GPL-3.0-or-later".

## 13. Inputs and commands

Cases: built-in `ieee39`, ANDES `.xlsx`, or PSS/E `.raw` + `.dyr` (RAW v32–34
parsed; v35 untested). `check` lists `.dyr` models ANDES cannot read.

```
ibr-faultscreen example
ibr-faultscreen check CASE [--dyr FILE]
ibr-faultscreen simulate SCENARIOS.yaml [--criteria FILE] [--open]
ibr-faultscreen cct --bus 16 [--ibr 2 6] [--x 0.001] [--out cct.csv] [--no-equal-area]
ibr-faultscreen dataset --n 5000 [--workers 7] [--seed 2026]
ibr-faultscreen dataset --scenarios LIST.csv [--workers 7]
ibr-faultscreen train dataset.csv [--recall 0.99]
ibr-faultscreen screen --model model.joblib [--n 200 | --scenarios FILE] [--open]
ibr-faultscreen report results.csv [--open]
```

## 14. Validation tests

| Test | What it checks | Pass criterion |
|---|---|---|
| Single-machine clearing time | SMIB critical clearing time, classical model, three-phase fault at the machine terminal, no topology change. Hand value from the equal-area criterion: cos δ_cr = (π − 2δ₀) sin δ₀ − cos δ₀, and t_cr = √(4H(δ_cr − δ₀) / (ω_s P_m)) | Simulated CCT within ±1 cycle of the hand value **[Assumption]** |
| Equal-area view | Single-machine equivalent on the SMIB case; energy balance on the 39-bus case | Accelerating area within 1% and maximum angle within 1° of the textbook values; stable/unstable on the right side of the CCT; areas balance within 3% in a stable 39-bus case |
| Map layout | Fixed IEEE 39-bus drawing against the case's branch list | Every bus placed, every branch drawn once, 12 transformers dashed, no crossing lines, no bus on a line it does not belong to |
| Flat run | No disturbance, 39-bus with and without IBRs, 20 s | Voltages and speeds within ±0.001 pu of initial values |
| Single-machine clearing time with a line trip | Same case; clearing opens one of the two parallel lines, so the post-fault network is weaker. Hand value from the equal-area criterion with different pre- and post-fault curves (`docs/verification.md` §7) | Simulated CCT within ±1 cycle of the hand value (0.142 s vs. 0.1425 s) |
| SLG sequence impedances | Two-bus hand calculation; pandapower IEC 60909 on the IEEE 39-bus case | Hand values to 1e-6 pu; pandapower within 0.5% (measured 3 × 10⁻⁶ %) |
| SLG limit case | Z2 = Z0 = 0 | Same trajectories as a three-phase fault through 3Zf |
| 39-bus clearing time | Bolted fault at bus 16, no IBRs | Bolted CCT is a lower bound: stable at 0.185 s, longer clearing times not solvable in ANDES 2.0.0. Milder fault (0.001 pu) CCT 0.256 s, bracketed within half a cycle. Regression values (model-specific, not a published benchmark). **Correction:** the earlier value 0.189 s, and the claim that an IBR on generator 2 lowers it to 0.159 s, came from non-physical runs and are withdrawn |
| IBR current limit | IBR current during a nearby bolted fault | Never exceeds its configured limit (plus numeric tolerance) |
| Ride-through boundaries | Ride-through checker with synthetic trajectories just inside, on, and just outside each envelope point | Correct result in every case; the on-the-line rule documented |
| Determinism | Dataset generation twice with the same seed | Identical file hashes |
| Model check | Evaluation on fault locations never seen in training | Recall on RISKY meets the target and the model beats the rule baseline on AUC and AP |
| Verified verdicts | Screen-then-verify | Every result marked simulated or predicted; no RISKY verdict from a prediction alone |
| PSS/E import | Round trip with ANDES's bundled `ieee14.raw` + `ieee14.dyr` | Loads and simulates (exit code 0) |
| No private labels | Every text file in the repository | No internal planning labels (see `tests/test_no_private_labels.py`) |
| Commercial cross-check (optional) | Comparison with a commercial tool on a few cases | Only with permitted license use |

## 15. Limitations (to state in every report)

- RMS positive-sequence models miss fast inverter control and EMT phenomena.
- Generic WECC models may not match a specific inverter's behavior.
- SLG faults use the positive-sequence equivalent with assumed sequence data; IBRs
  inject no negative-sequence current.
- Line trips open one branch at the clearing instant; no breaker failure, no
  reclosing, no faults part-way along a line.
- Results depend on user-entered criteria and envelope values.
- Screening only: it prioritizes detailed studies and does not replace them.

## 16. Open items

1. IBR control parameters (default profile decided 2026-10-09: keep
   `andes_example`). Profile comparison on the same 28 random scenarios
   (seed 11): `andes_example` 4 solver failures, 10 RISKY; `wecc_mvwg_2019`
   15 solver failures, 17 RISKY (all failures unresolved). Where both profiles
   solved (13 scenarios), the labels agreed 13 of 13 (run time 1.3 min vs.
   9.1 min with two workers). On 8 targeted cases the WECC profile removed the
   post-fault overvoltage at an IBR bus (generator 6, bus 6 at 1.08 pu before
   the fault) but failed more often; its reactive
   current during faults was lower (about 0.5 of the limit vs. 0.7). Both
   profiles are illustrative. The example parameters keep reactive current high
   after clearing, giving post-fault overvoltage of 1.1–1.2 pu at IBR buses. Charging BESS in a later version.
2. Solver robustness (milder-fault check implemented). Report the reproducible
   cases to the ANDES developers. With bolted faults (1e-4 pu), ANDES 2.0.0
   failed for faults at the high-side bus of IBRs on generators 4, 5 and 9, and
   near the stability boundary at the clearing instant; with 0.003 pu they
   solved, but the faulted bus keeps about 0.09–0.20 pu, so the fault is no
   longer bolted. Recheck with the one-cycle step.
3. PSS/E RAW v35 behavior.
4. PRC-029-1 tables and notes checked by the author (2026-10-09). The note 7
   reading is now a setting (per band by default, or nested). Check the
   PRC-029-2 table rows against its PDF. Enter IEEE 2800-2022 envelopes (author).
5. Voltage-recovery and frequency defaults (entered by the author).
