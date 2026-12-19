# Steady-state parameter and time semantics

This note predates nonzero fault runs under V8-CASE-v2.0. Parameter ranges, PB44 ranking and thresholds remain unchanged.

- Thermal capacity drops out of thermal equilibrium. Inertia drops out of constant-speed torque balance. Keep all 40 parameters and report zero effects where appropriate. Pump inertia still affects TIME.
- Oil volume may still affect level and drag through the registered mapping.
- Seeds initialize the solver. Each healthy and faulty case reaches its own equilibrium under matched settings.
- The [steady-state registration](case_steady_REGISTRATION.en.md) supersedes the 1,800 s and final 300 s observation definitions for this run. The original snapshots, thresholds, length definitions and rules for all 80 relationships remain unchanged.
- Slow variables stay empty. Use the band-limited, anti-aliased window without added measurement noise. Repeating steady values would create artificial time series.
- Housing Z stays null. The cross-axis bound is design metadata with no validation evidence.
