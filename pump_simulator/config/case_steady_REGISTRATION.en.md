> English reading copy. The [signed-off registration](case_steady_REGISTRATION.md) remains authoritative. Its checksum is recorded in [the registration metadata](case_steady_registration.json).

# V8-CASE-v2.0 steady-state features and vibration waveforms

Registered on 2026-11-08 before formal nonzero fault results for this interface. This observation protocol supersedes the suspended V8-CASE-v1.x transient. The original source, data, three frozen sets and schema 2.0 interface remain intact.

## Rationale

Compare stable healthy and faulty operation. Healthy OP05 ended its 1,800 s run within rounding error of the initial equilibrium. The planned fault transient would have started from the healthy state. See the [audit](case_TRANSIENT_AUDIT.md). Cost and research scope motivated this change before any fault-based tuning.

## Equilibrium and refinement

Each case solves the coupled pump, network, induction motor, friction and three temperatures independently using the registered constitutive models. Record configuration, environment and scenario.

- Iterate contact reactions at both stations, time-averaged SKF coefficients, torque, flow and thermal balance until the operating point stabilizes.
- Use whole revolutions spanning at least 5 s after 0.5 s warm-up. Retain strict state tolerances, MaxStep = 1/131072 s and up to 12 iterations. Record error and time per iteration. A 1 s window cannot replace the full friction average.
- Require changes ≤1e-5 rad/s, ≤1e-8 m³/s, ≤1e-4 K across all three temperatures and ≤1e-3 W for friction and shaft power. Derive viscosity from oil temperature and report its change. Energy and mass budgets remain 1e-3 W and 1e-12 + 1e-8 × Qref m³/s.
- Reuse the converged window as level one. Anchor levels two and three to its initial state with MaxStep = 1/262144 and 1/524288 s. Recheck equilibrium with fine-grid reactions. Stop on failure without repeating the refinement.
- Retain displacement, tilt, compression and modal guards and the documented constraint exception. Feature errors retain the tighter 0.0125 × primary threshold floor budget. Storage checks resample the fine trajectory without new solves.
- Omit 600/300/150 s communication intervals and the 1,800 s slow trajectory. Report equilibrium readings directly.

Only the approved load-to-SKF path feeds losses back to rotation. Structural damping and impact losses remain outside the slow balance. Parameters remain illustrative and realPumpValidated=false. CWRU evidence is unchanged.

## Waveforms and features

Retain whole-revolution order fitting, periodic Hann/Hilbert processing and the 2,250–3,750 Hz envelope band. Store high-rate trajectories locally.

- Band-limit X/Y housing acceleration to 0.5–10,000 Hz. Fourier-resample to N = ceil(T × 25600) over the full period and record fs = N/T. Retain the feature DC convention.
- Anti-alias relative X/Y and axial rotor position to 0–400 Hz. Use a 1 ms clock and return timestamps and units.
- Keep slow_variables empty. Return qualified speed, flow, head, pressures, power and temperatures. Simulated signals contain no added measurement noise.
- All ten classes have status fields. Missing values stay null. TIME retains its separate quasi-static protocol. This stage omits thresholds, effect ratios and relation verdicts.

## Assumed cross-axis bound

For each RMS, 1×, 2× and BPFO envelope feature, compute Bz(F) = max(abs(Fx), abs(Fy)) in the same window. Never substitute RMS for a peak. Z stays null.

Use Rperp = abs(Fy) + Bz for X and abs(Fx) + Bz for Y. Assume no phase cancellation. Only the auxiliary values are returned. Frozen threshold formulas remain unchanged.

Label this bound as an unvalidated design assumption. Misalignment and unbalance may produce greater axial vibration. X/Y values remain conditional on range and numerical checks. The assumption supplies no evidence for measured Z or amplitude accuracy.

## Acceptance and budget

Run healthy OP05 before L1 unbalance at NOM and 25 °C. Stop on healthy failure. Record initialization, integration, balance, postprocessing, storage and wall time. Test Z, empty slow variables, complete waveforms and backward compatibility.

Powered Stage 5 counts remain 1,431 for m=3, 2,079 for m=4–15 and 3,375 for m=16–31. Budget TIME separately. Extrapolate serial and 8/16-worker costs from both calls. Other faults, endpoint scenarios and parallel efficiency remain unknown. Preserve failure isolation and sensitivity rules.
