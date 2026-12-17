# Output recovery and implementation review

Static review during the healthy run found that MATLAB jsondecode converts JSON keys such as `1x_peak` and `2x_peak` to valid structure fields. The development code now calls matlab.lang.makeValidName before lookup. A contract test covers the conversion. The active run retained its original source.

Only a healthy run that passed every physical and numerical check could recover from steady_complete.mat. Recovery preserved the failure response and receipts, reused the accepted refinement and left thresholds, features, waveforms and Z assumptions unchanged. Fault execution waited for successful healthy output.

[MATLAB jsondecode](https://www.mathworks.com/help/matlab/ref/jsondecode.html) maps scalar null to an empty array. The adapter restores NaN for missing leaves so JSON serialization returns null. Tests cover the round trip. Valid readings remain unchanged.

Each relation retains its frozen_definition alongside the active steady-state observation method. Metadata records speed, load, temperature, preload, fault registration and sampling rate.

The healthy solve passed all gates in 987.849 s before serialization failed and blocked fault execution. An offline audit identified the key issue and an empty provenance structure without declared fields. Explicit path and sha256 fields fixed assignment. Recovery used only accepted saved data.

The first recovery harness attempted to write an existing immutable STATIC receipt and stopped before fault execution. Recovery receipts now have distinct names STATIC_POSTOUTPUT / HEALTHY_OUTPUT_FIXED / OUTPUT_RECOVERY_COMPLETE. Original receipts remain untouched. This only changes acceptance bookkeeping.
