# Run the verification workflow

Run from the repository root with Python 3.11 or later. For a one-command setup
and the default archived integration:

```sh
./workflow/setup.sh
./workflow/start.sh
```

The launcher forwards explicit arguments to `python -m workflow.run` when supplied.
`WORKFLOW_PYTHON` selects the bootstrap interpreter; `WORKFLOW_ENV` selects the
virtual-environment directory. The default is `.venv-workflow` in this checkout.
Neither wrapper invokes a paid model, a new simulation or a merge by default.

 A clean environment is
recommended; do not inherit older NumPy/Pandas installations.

```sh
python3 -m venv .venv-workflow
.venv-workflow/bin/python -m pip install -r workflow/requirements.txt
.venv-workflow/bin/python -m unittest discover -s workflow/tests -v
```

The shared dependency file includes the pump MCP runtime, NumPy required by
PyArrow 26, SciPy for native case postprocessing, and optional PDF ingestion.
Surrogate neural-network training has separate dependencies and is not invoked.

## Offline integration with actual archived measurements

```sh
.venv-workflow/bin/python -m workflow.run preflight \
  --claim workflow/op05_unbalance_archive.json --simulation mcp --literature none

.venv-workflow/bin/python -m workflow.run run \
  --claim workflow/op05_unbalance_archive.json --simulation mcp --literature none \
  --out local_runs/archive_op05_001
```

Each invocation starts the official SDK's local stdio session, queries exact
healthy and fault records, qualifies the pair, and passes it to the judge. The
sample explicitly selects the archived **Y-axis** 1x feature and its recorded
threshold and bounds. It is a different claim from the original X-axis sample;
no axis or feature is silently substituted. The expected archived L1 outcome
is `NOT_DETECTABLE`, with model/final verdict `INCONCLUSIVE`.

`--literature none` explicitly omits that stage. The summary has
`scope=OFFLINE_OR_REPLAY` and `full_acceptance_passed=false`. Lookup and
interpolation never become newly executed simulations. Interpolated, partial,
cancelled and out-of-domain records cannot supply a numerical vote. Archive
thresholds require explicit `threshold_policy: "archive"`; they are retained
historical criteria, not newly preregistered thresholds. A configured numeric
threshold and source can instead use `threshold_policy: "configured"` (default).

The adapter checks source/model revisions, operating conditions, variant,
linked healthy case, exact feature identity, location, unit, numerical status,
paired values/errors and budgets. Missing errors are not zero-filled. The two
runs may have different export/batch versions only when their model/code revision,
linked baseline and measured values/errors agree. Relation summaries and their
post-hoc aggregated conclusions are retained upstream and are not directional
feature votes. Archive flags cannot establish physical or intended-use validation.

## Live literature and a new MATLAB pair

Use `op05_unbalance_registered.json` to evaluate the frozen ACC_ORD formula
from qualified native X/Y 1x readings and their independent numerical errors.
Its `threshold_policy: "registered_ACC_ORD"` propagates those errors through the
monotone threshold formula and checks the existing Z design bound. It is
conditional on the registered demo instrument/installation assumptions and
cannot establish physical or intended-use validation. It rejects missing
orthogonal readings/errors, inconsistent Z bounds and changed registry formulas.
The registry SHA and assumptions are recorded with the computed threshold.

For a separately calibrated instrument instead, use a copy of
`op05_unbalance.json` with a documented, positive `threshold` and
`threshold_source` for that exact X-axis feature. Supply numerical threshold
bounds when applicable. The runner does not infer a suitable instrument threshold
from a different feature or choose a value to force a conclusive result.

Copy `literature.live.example.json` outside the tracked examples and configure
the actual backend/model/base URL. For remote Chat Completions backends, set the
key named by `model_key_env` in the execution environment; keep secrets out of
JSON, Git, command arguments and chat. Ollama and local compatible servers may
run without a key. Configured local corpus paths resolve relative to the config.

```sh
.venv-workflow/bin/python -m workflow.run preflight \
  --claim workflow/op05_unbalance_registered.json \
  --literature live --literature-config /absolute/path/literature.json \
  --simulation matlab --matlab /Applications/MATLAB_R2026b.app/bin/matlab

.venv-workflow/bin/python -m workflow.run run \
  --claim workflow/op05_unbalance_registered.json \
  --literature live --literature-config /absolute/path/literature.json \
  --simulation matlab --matlab /Applications/MATLAB_R2026b.app/bin/matlab \
  --out local_runs/live_op05_001
```

Preflight checks configuration without invoking paid models or MATLAB. It reports
all missing requirements and exits 2 when blocked. Placeholder/no-model configs
cannot silently fall back to dry-run mode. It does not verify provider connectivity
or the MATLAB license; the actual execution must verify those.

A live run retrieves/verifies literature through the existing agent, saves its
report, and requires manual applicability review when evidence is present. It
stops before spending time on MATLAB and emits `review-needed.json`. Review the
actual quotations and scope; create a review file identifying `claim_id`,
`report_run_id` and the applicable `evidence_id` list. Empty selection must be
explicitly reviewed too; IDs cannot be invented or taken from another report.

Resume in a new output directory after review:

```sh
.venv-workflow/bin/python -m workflow.run run \
  --claim workflow/op05_unbalance_registered.json \
  --literature live --resume-literature local_runs/live_op05_001 \
  --review /absolute/path/review.json \
  --simulation matlab --matlab /Applications/MATLAB_R2026b.app/bin/matlab \
  --out local_runs/live_op05_reviewed_001
```

The saved live report must match its SHA-256 receipt, run ID and configured input.
The receipt preserves the model identity and origin without storing credentials.
This resumes a previously executed live literature stage; it does not claim a
new model call or certify the quotations' scientific correctness. The claim's
reviewed ID allowlist may also be supplied directly when it is already known for
that exact report. No model automatically approves its own evidence.

MATLAB runs healthy and fault cases sequentially through `v8_run`, with unique
run IDs, shell-free subprocess arguments, per-case timeouts and retained logs.
The Python executable running the workflow is supplied as `V8_PYTHON`. Only
primary-variant pairs are supported currently; fault-only variants cannot be
silently assigned to the healthy request. A successful MATLAB process exit is
insufficient: both native response statuses and feature gates must qualify.

## Saved reports and recovery

```sh
.venv-workflow/bin/python -m workflow.run run \
  --claim /absolute/path/claim.json --simulation saved \
  --healthy-report /absolute/path/healthy.json --fault-report /absolute/path/fault.json \
  --literature saved --literature-report /absolute/path/literature-report.json \
  --review /absolute/path/review.json --out local_runs/replay_001
```

Saved simulation inputs may be native V8 reports or exact MCP responses. Saved
literature still needs a completed, non-demo, error-free report matching the
claim and its reviewed evidence. Arbitrary replay cannot satisfy live acceptance.
For direct judge use, the existing CLI also accepts exact MCP pairs with the same
explicit archive threshold policy.

Each run creates a new directory containing input and effective claims, preflight,
raw literature/pump responses, review/receipts when applicable, judgment and
summary. Native requests/logs/responses are retained too. Existing directories
are never overwritten. After a blocked/error run use a fresh directory; there is
no automatic retry of paid calls or automatic reuse of unfinished simulations.

Exit codes: 0 = requested workflow completed, 2 = missing requirements, review or
qualified data, 1 = execution failure. `COMPLETED` can legitimately produce
`INCONCLUSIVE`. `full_acceptance_passed` requires the live literature stage
(including an intact resumed live receipt with recorded model calls), a new
qualified MATLAB pair and completion of the decision step. It is a software
execution receipt, not a real-pump validation or diagnostic-accuracy claim.
Nothing in this runner merges pull requests or changes validation flags.

## Information needed from the operator

- MATLAB: execution machine, executable path and version, confirmation it starts
  with a valid license. For a remote machine, run this checkout there or provide
  the approved execution method. No license key needs to be pasted into chat.
- Literature model: backend (Ollama or Chat Completions compatible), model ID,
  base URL, supported response format, and the environment variable used for an
  already configured key. Also choose genuine local literature or public search
  providers; corpus paths and any search API credentials are environment-owned.
- Claim: the native X-axis example now includes the explicit frozen ACC_ORD
  formula policy. A different instrument needs its own threshold and source.
  Human review of the returned citations is still required. Native MATLAB qualification still needs to
  be executed on the selected machine before full acceptance can pass.

## MATLAB Online

MATLAB Online can run the native model without a desktop MATLAB installation.
Upload the repository (or the pump_simulator and workflow directories) to MATLAB
Drive, add `workflow` to the MATLAB path, and run `run_matlab_online`. It creates
unique healthy/fault OP05 cases, retains native responses, and writes a zip under
`local_runs/` containing both reports and `native_receipt.json` with SHA-256 hashes,
run IDs, MATLAB version and timestamps. A failed numerical case yields a failed
receipt and cannot pass import validation.

The Online Python must have NumPy and SciPy available to `python3` for complete
case postprocessing. Set up those dependencies in that environment before
starting the pair; local Python installation does not install Online packages.
The export helper sets V8_PYTHON to the Online executable found on PATH.

Download and unpack the result zip using the MATLAB Files panel, then import it:

```sh
./workflow/start.sh run --claim workflow/op05_unbalance_registered.json \
  --simulation online-export --native-export /absolute/path/unpacked-export \
  --literature none --out local_runs/online_check_001
```

The importer checks receipt status, fixed filenames, report hashes, distinct run
identities, matching native source digests/resolved parameter scenarios and native
success statuses before applying the ordinary judge gates. Compact historical
previews without that source proof cannot be presented as fresh exports.
It does not change validation flags. `simulation_executed=false` correctly means
this local Python invocation did not execute MATLAB; a separate
`external_native_receipt_verified=true` records the supplied execution evidence.
Hashes bind the supplied receipt to the files; they do not authenticate an
operator or certify physical validity. Plain saved reports cannot claim this
export status. Pair with live or hash-resumed live literature and manual review
for `LIVE_WITH_NATIVE_EXPORT` acceptance, without requiring desktop MATLAB.

## Local Ollama service

A project-local Ollama installation can be restarted with
`./workflow/start_ollama.sh`. It binds 127.0.0.1:11434, stores weights under the
ignored `.runtime/models` directory, and disables Ollama cloud inference. Set
`OLLAMA_EXECUTABLE` when using an existing official installation elsewhere.
Keep the terminal running while verifying literature. The runtime executable
and multi-gigabyte weights are local installation artifacts, not Git content.

`ollama.local.example.json` selects Qwen3 4B and a bounded one-document/two-call
run against a genuine local corpus. Its corpus path must exist; it is not a
fallback to the repository's synthetic demo. Model inference, evidence syntax
validation and independent applicability review remain separate steps. An
article describing general imbalance does not establish this project's exact
OP05/L1/X-axis claim. More papers and held-out evaluation are required for any
scientific performance claim.


## One command: fresh literature + fast simulation

Requirements: Python 3.11+ and official [Ollama](https://ollama.com/download)
installed (or an already-running local Ollama server with qwen3:4b). From a
fresh checkout:

```sh
./workflow/auto.sh
```

The launcher installs declared Python dependencies into `.venv-workflow` when
missing, starts local Ollama if necessary, pulls qwen3:4b when missing, and writes
a new `local_runs/auto_<id>` directory. First use needs network access for packages
and model weights and can take several minutes. Later runs use installed weights
but make fresh uncached model calls. No API key or MATLAB is required. An existing
Ollama service is reused; an automatically started local service remains running.
Windows users can run the shell entry in an appropriate shell/WSL environment.

The tracked `workflow/ollama.auto.json` and `workflow/corpus/unbalance_excerpt.jsonl`
replace any dependence on private `local_runs` files. The corpus is one attributed
background sentence from Chen et al., Sensors 2022, DOI 10.3390/s22062106, section
2.1.3. It is intentionally insufficient to prove the precise claim; expect an
INCONCLUSIVE result. This is a portable integration example, not a comprehensive
literature search. To use a larger local corpus or supported search sources,
provide your own config:

```sh
./workflow/auto.sh --config /absolute/path/config.json --claim /absolute/path/claim.json
```

Set `model_cache: false`. Config file corpus paths are relative to that config.
The automatic launcher supports a local Ollama backend only. A missing dependency,
provider failure, invalid citation report or unqualified simulation returns a
nonzero exit; it never silently changes to demo data. Outputs include
`literature.json`, `literature-receipt.json`, `review.json`, `healthy.json`,
`fault.json`, `judgment.json`, and `summary.json`.

The launcher explicitly chooses `--review-policy model`: it uses the upstream
model's scope assessment of non-synthetic SUPPORTS/CONTRADICTS evidence with
nonempty quotations. It retains conflicts and never upgrades upstream
INCONCLUSIVE from background support. The review record states
`human_domain_validation: false`; the judgment states
`MODEL_ONLY_NOT_HUMAN_REVIEWED`. This is not independent human scientific review.
The ordinary workflow CLI still defaults to manual scope review.

### What goes into each branch

The default `op05_unbalance_archive.json` supplies both branches with the same
OP05/L1 unbalance Y-axis 1x acceleration claim. The literature branch receives the
claim, asset, fault, sensor, operating conditions and configured source texts.
The MCP branch receives matched healthy (severity 0) and unbalance (severity 1)
requests at OP05, 25 C, NOM, primary. It retrieves existing exact-case measurements;
it does not rerun a physical simulation. The judge checks the exact
`vibration.housing_y_1x_peak` in m/s2, paired numerical bounds and archived threshold,
then combines its qualified simulation vote with the literature vote. Literature
outputs do not automatically set simulation coefficients.

`pipeline_status: COMPLETED` means that this fast joint software path completed.
`full_acceptance_passed` stays false for archived MCP runs because that legacy flag
specifically requires a new native simulation pair. This is expected and does not
mean the fast workflow failed. Neither flag establishes physical-pump accuracy.
