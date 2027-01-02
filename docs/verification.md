# Independent verification record

Hand checks by Shaibu Ibrahim, P.E., done without looking at the code's numbers
first. Record your own values, then compare.

## 1. Single-machine (SMIB) critical clearing time (equal-area criterion)

**Data** (ANDES `smib/SMIB.xlsx`, 100 MVA base, from Sauer, Pai & Chow):
generator terminal voltage 1.05 pu; infinite bus 1.0 pu ∠0°; mechanical power
0.9 pu; X'd = 0.245 pu; line bus 1–3 = 0.15 pu; two parallel lines bus 2–3 of
0.4 pu each; M = 5.7512 s, so H = 2.8756 s; 60 Hz; damping set to zero.
Fault: bolted three-phase at bus 3. During the fault the generator delivers no
power; clearing restores the original network.

**Steps**
1. Network reactance X = 0.15 + 0.4/2.
2. Terminal-voltage angle θ from P = V·1·sin θ / X.
3. Current I = (V∠θ − 1∠0) / jX.
4. E' = V∠θ + jX'd·I; record |E'| and δ₀ = angle of E'.
5. δ_cr from cos δ_cr = (π − 2δ₀) sin δ₀ − cos δ₀ (radians).
6. t_cr = √(4H(δ_cr − δ₀) / (ω_s·P_m)), with ω_s = 2π·60 rad/s.

| Quantity | Your value | Code value (tests/test_smib_clearing_time.py) | Match? |
|---|---|---|---|
| \|E'\| (pu) | | 1.1368 | |
| δ₀ (deg) | | 28.10 | |
| δ_cr (deg) | | 82.20 | |
| t_cr (s) | | 0.1789 | |
| Simulated CCT (s) | — | 0.177 (bisection) | within ±1 cycle? |

Date: ________  IBR-FaultScreen version: ______  Method: hand calculator / own spreadsheet

## 2. Ride-through boundary cases

Test envelope (made-up test values, **not** from any standard), voltage in pu:
[0, 0.5) for at most 0.15 s; [0.5, 0.9) for at most 2.0 s; [0.9, 1.1)
continuous; [1.1, 9.9) 0 s. Rule: time **equal** to the limit counts as inside;
a band includes its lower edge, not its upper edge.

For each case, decide **inside** (must ride through) or **outside** (may trip):

| Case | Trajectory | Your answer | Code (tests/test_criteria.py) |
|---|---|---|---|
| a | 0.30 pu for 0.149 s | | inside |
| b | 0.30 pu for 0.150 s | | inside |
| c | 0.30 pu for 0.151 s | | outside |
| d | 0.50 pu for 0.300 s | | inside |
| e | 0.4999 pu for 0.300 s | | outside |
| f | 1.15 pu for 0.010 s | | outside |
| g | two 0.1 s dips to 0.30 pu, 0.5 s apart: continuous / cumulative | | inside / outside |

Date: ________

## 3. Equal-area areas for the same single-machine case

Same data and fault as check 1, cleared in **0.15 s** (9 cycles). During the
fault P_e = 0, so the machine accelerates at a constant rate.

**Steps**
1. Angle at clearing: δ_c = δ₀ + ω_s·P_m·t_c² / (4H) (radians).
2. Accelerating area: A_acc = P_m·(δ_c − δ₀) (pu·rad).
3. After clearing, P_e = P_max·sin δ with P_max = |E'|·1.0 / (X'd + X).
4. Maximum angle δ_m: solve P_max·(cos δ_c − cos δ_m) − P_m·(δ_m − δ_c) = A_acc
   (the decelerating area equals the accelerating area; use goal seek or trial
   values in a spreadsheet).
5. Stable if δ_m exists below δ_u = π − asin(P_m / P_max).

| Quantity | Your value | Code value (tests/test_equal_area.py) | Match? |
|---|---|---|---|
| P_max (pu) | | 1.9106 | |
| δ_c (deg) | | 66.13 | |
| A_acc (pu·rad) | | 0.597 (simulated 0.597) | |
| δ_m (deg) | | 101.4 (simulated 101.6) | within 1°? |
| Stable? | | yes | |

Date: ________  IBR-FaultScreen version: ______  Method: hand calculator / own spreadsheet

## 4. Ride-through counting and the time ratio (PRC-029 Table 2)

Built-in Table 2 bands used here: 0.50–0.70 pu for at most 3.00 s; 0.70–0.90 pu
for at most 6.00 s; 0.90–1.05 pu continuous. Trajectory: 2.5 s at 0.60 pu, then
4.0 s at 0.80 pu, then back to 1.0 pu (all inside one 10 s window).

1. Per band: time in 0.50–0.70 = ____ s (limit 3 s); time in 0.70–0.90 = ____ s
   (limit 6 s). Inside or outside? ____
2. Nested (time below 0.90 pu counts toward the 0.70–0.90 band too): time below
   0.90 pu = ____ s (limit 6 s). Inside or outside? ____
3. Ratio = time spent / time allowed, largest over the bands: per band ____ ;
   nested ____ . A near miss is 0.8 to 1.

| Quantity | Your value | Code value (tests/test_ride_through_counting.py) | Match? |
|---|---|---|---|
| Per band verdict | | inside (2.5 < 3, 4.0 < 6) | |
| Nested verdict | | outside (6.5 > 6) | |
| Ratio, per band | | 0.833 (near miss) | |
| Ratio, nested | | 1.083 | |

Date: ________  IBR-FaultScreen version: ______


## 5. SLG fault, two-bus hand calculation (symmetrical components)

**Data** (made-up test values, pu on a common base): a source at bus 0 with
Z1 = Z2 = j0.10 and Z0 = j0.05 (grounded); a line from bus 0 to bus 1 with
Z1 = Z2 = 0.01 + j0.10 and Z0 = 3·Z1 = 0.03 + j0.30. Pre-fault voltage
1.0 pu ∠0°, no load. Bolted single-line-to-ground fault on phase a at bus 1
(Zf = 0).

**Steps**
1. Thevenin impedances at bus 1: Z1th = Z2th = j0.10 + (0.01 + j0.10);
   Z0th = j0.05 + (0.03 + j0.30).
2. Sequence currents (all equal for an SLG fault):
   I1 = I2 = I0 = 1.0 / (Z1th + Z2th + Z0th + 3·Zf).
3. Fault current in phase a: Ia = 3·I1 (pu).
4. Sequence voltages at bus 1: V1 = 1 − Z1th·I1; V2 = −Z2th·I1; V0 = −Z0th·I1.
5. Phase voltages, with a = 1∠120°: Va = V1 + V2 + V0;
   Vb = a²·V1 + a·V2 + V0; Vc = a·V1 + a²·V2 + V0.
6. Phase-to-phase voltages in pu of the nominal phase-to-phase voltage:
   |Va − Vb|/√3, |Vb − Vc|/√3, |Vc − Va|/√3.
7. Positive-sequence equivalent used in the simulation: a shunt
   Z_shunt = Z2th + Z0th + 3·Zf at bus 1. Check that 1.0 / (Z1th + Z_shunt)
   gives the same I1 as step 2.

| Quantity | Your value | Code value (tests/test_sequence.py) | Match? |
|---|---|---|---|
| Z1th (pu) | | 0.01 + j0.20 | |
| Z0th (pu) | | 0.03 + j0.35 | |
| I1 (pu) | | 0.0885 − j1.3274 | |
| \|Ia\| (pu) | | 3.9911 | |
| \|Va\| (pu) | | 0 | |
| \|Vb\| (pu) | | 1.1038 | |
| \|Vc\| (pu) | | 1.1246 | |
| \|Vb − Vc\|/√3 (pu) | | 1.0000 (unchanged, because Z1 = Z2) | |
| Lowest phase-to-phase (pu) | | 0.6373 | |

Date: ________  IBR-FaultScreen version: ______  Method: hand calculator / own spreadsheet

## 6. SLG sequence impedances on the IEEE 39-bus case, independent code

`tools/check_sequence_pandapower.py` builds the IEEE 39-bus case a second time
in pandapower, with the same sequence data, and runs pandapower's IEC 60909
three-phase and single-phase short-circuit calculations at all 29 load buses.
It compares them with IBR-FaultScreen's own sequence networks under the same
simplifications (no loads, no line charging, no fixed shunts, nominal tap
ratios, voltage factor c = 1.0, no transformer correction factor K_T).

Result recorded on 2026-12-28 (IBR-FaultScreen 0.5.0 development, pandapower
3.5.6): largest difference 2.9 × 10⁻⁶ % over the 58 values (29 buses, three-phase
and single-phase). A first run with pandapower's "max" case differed by up to
3.3 %; the difference was pandapower's IEC 60909 transformer correction factor
K_T, which applies to the max case only, so the check uses the "min" case.

Run it yourself: `python tools/check_sequence_pandapower.py` (needs
`pip install pandapower`). Largest difference: ______ %   Date: ________

## 7. Single-machine critical clearing time with a line trip

Same SMIB case and fault as section 1, but clearing opens one of the two
parallel 0.4 pu lines (bus 2–3). After clearing the network is weaker:
X = 0.15 + 0.4 = 0.55 pu instead of 0.35 pu. The generator still delivers no
power during the fault.

**Steps**
1. |E'| and δ₀ as in section 1 (same pre-fault network).
2. Post-fault peak power: P_max,post = |E'| · 1.0 / (X'd + 0.55).
3. Unstable equilibrium after clearing: δ_max = π − arcsin(P_m / P_max,post).
4. Equal areas (accelerating area during the fault = decelerating area after
   clearing, with P = 0 during the fault):
   P_m (δ_cr − δ₀) = ∫ from δ_cr to δ_max of (P_max,post sin δ − P_m) dδ, which gives
   cos δ_cr = [P_m (δ_max − δ₀) + P_max,post cos δ_max] / P_max,post.
5. t_cr = √(4H(δ_cr − δ₀) / (ω_s·P_m)), as in section 1 (P = 0 during the fault).

| Quantity | Your value | Code value (tests/test_smib_clearing_time.py) | Match? |
|---|---|---|---|
| P_max,post (pu) | | 1.4299 | |
| δ_max (deg) | | 140.99 | |
| δ_cr (deg) | | 62.42 | |
| t_cr (s) | | 0.1425 (shorter than 0.1789 without the trip) | |
| Simulated CCT (s) | — | 0.142 (bisection) | within ±1 cycle? |

Date: ________  IBR-FaultScreen version: ______  Method: hand calculator / own spreadsheet
