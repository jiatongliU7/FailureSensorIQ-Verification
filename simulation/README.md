# Five-Model Physics Simulation and Feasibility Assessment

Completed five asset classes: lithium-ion batteries, induction motors, permanent-magnet synchronous motors (PMSMs), gas turbines, and robot actuators. Each model includes one baseline and two degradation conditions, for 15 cases in total. All numerical and physical consistency checks passed.

## Reports and artifacts

- [Combined HTML report](reports/five_model_report.html): standalone English report with embedded plots. Download and open it in a browser.
- [Combined Markdown report](reports/five_model_report.md): English report suitable for reading on GitHub or copying into the shared document.
- Individual reports: [battery](reports/battery_report.md), [induction motor](reports/induction_motor_report.md), [PMSM](reports/pmsm_report.md), [gas turbine](reports/gas_turbine_report.md), and [robot actuator](reports/robot_report.md).
- [results/](results/): raw CSV data, metric tables, plots, final execution log, verification results, and environment versions.
- [scripts/](scripts/): simulation, verification, and report-generation scripts.
- [provenance/](provenance/): duplicate-avoidance rationale, upstream source code, robot model, and source references.

## Duplicate avoidance

The shared document's Simulation model tab was checked again before execution on October 28, 2026. Pengyu had registered **centrifugal pumps, rolling-element bearings, and power transformers**; all three were excluded from this assessment. The Xuanyi and Jiatong fields were empty. This check relies on the shared register and cannot rule out unrecorded work. No assignment entries in the shared document were modified.

## Scope of the results

- **Battery:** PyBaMM SPMe with SEI modeling; tests the effect of initial SEI thickness on discharge voltage.
- **Induction motor:** motulator symmetric machine model; tests stator-resistance changes. These results do not verify broken rotor bars or inter-turn short circuits.
- **PMSM:** motulator uniform demagnetization model; tests torque reduction at constant q-axis current.
- **Gas turbine:** official pyCycle turbojet design model; performs a compressor-efficiency sensitivity scan. This is not a fixed-geometry fault trajectory.
- **Robot actuator:** MuJoCo single-link joint-damping experiment using a local minimal plant, rather than a calibrated industrial robot.

These reproducible experiments assess model feasibility and conditional physical trends. They do not replace validation against real measurements or expert review. The reports document complete configurations, numerical results, limitations, and recommended next steps.

## Reproduction

From the repository root, enter the simulation directory and run the following commands with Python 3.12:

```sh
cd simulation
python3 -m venv .venv
.venv/bin/pip install -r requirements-lock.txt
.venv/bin/python scripts/run_models.py
.venv/bin/python scripts/verify_results.py
.venv/bin/python scripts/build_reports.py
```

Dependencies are installed in the local `.venv`. NumPy is pinned to `2.3.5` for pyCycle compatibility. The initial PyBullet build failed because the local C++ toolchain was unavailable, so MuJoCo was used instead. No MATLAB or OpenModelica simulations were executed. Early failed-attempt logs and the full shared-document export are not included in this repository. The final execution record is [results/final_run.log](results/final_run.log), together with each model's status JSON.
