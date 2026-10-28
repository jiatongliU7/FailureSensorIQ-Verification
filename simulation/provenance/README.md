# Source and exclusion record

Team document: https://docs.google.com/document/d/1qyncmguN2JFotcqdmkx58J4BglJqRQrORE0QRZPW0-I/edit?tab=t.l4m5ezm56si6

Read through the authenticated browser on 2026-10-28 (America/New_York). The connector returned 403; browser access succeeded. The full shared-document export is retained locally and is not uploaded to this repository. Pengyu You had registered centrifugal pumps, rolling-element bearings, and power transformers. Xuanyi Zhang and Jiatong Liu rows were empty. Those three recorded classes were excluded. This does not establish whether unrecorded teammate work exists.

## Upstream code

- Battery: https://github.com/pybamm-team/PyBaMM — SPMe with solvent-diffusion-limited SEI; built-in OKane2022 parameters. Library implementation is reused directly.
- Induction and permanent-magnet synchronous machines: https://github.com/Aalto-Electric-Drives/motulator — native machine classes and their electrical state derivatives; local SciPy integration and excitation wrappers.
- Gas turbine: https://github.com/OpenMDAO/pyCycle — the official 4.4.0 example downloaded without modification from https://raw.githubusercontent.com/OpenMDAO/pyCycle/4.4.0/example_cycles/simple_turbojet.py and imported as a module. Local wrapper runs its `Turbojet` design model, not the multipoint off-design example. Upstream license: https://github.com/OpenMDAO/pyCycle/blob/4.4.0/LICENSE.txt
- Robot actuator: https://github.com/google-deepmind/mujoco — native rigid-body solver with a locally authored one-link MJCF model. Engine reuse, not reuse of a validated industrial robot model. Joint damping semantics: https://mujoco.readthedocs.io/en/stable/XMLreference.html#body-joint

The robot plan originally used PyBullet. Its source build failed because the local Xcode C++ toolchain was unavailable; MuJoCo wheels were used instead. MATLAB and OpenModelica executables were not found on PATH during initial setup. No MATLAB or OpenModelica model is claimed as executed.

Package versions are recorded in `results/environment.json` and `requirements-lock.txt`. SHA-256 hashes of local experiment sources and outputs are recorded in `manifest.sha256` after verification.
