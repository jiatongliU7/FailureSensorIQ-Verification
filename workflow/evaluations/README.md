# Pump80 experiments

All runs cover the same 80 claims. A decisive answer is either supported
or refuted. Label agreement counts matches against the dataset across all
80 attempts, including abstentions and errors in the denominator.

| Run | Decisive | Inconclusive | Errors | Label matches | Verify time |
|---|---:|---:|---:|---:|---:|
| [Local abstract pilot](2026-12-16-pump80/) | 44 | 32 | 4 | 31 | ~41 min |
| [L4 serial control](2026-12-17-pump80-l4/) | 46 | 27 | 7 | 34 | 58m 54s |
| [L4 optimized](2026-12-17-pump80-l4/) | 47 | 27 | 6 | 34 | 22m 16s |
| [Adaptive retrieval](2026-12-17-wide80/) | 37 | 27 | 16 | 26 | 74m 10s |
| [Adaptive with selective retries](2026-12-17-wide80/retry16/) | 50 | 30 | 0 | 34 | 12m 45s extra for 16 |

Only the serial and optimized L4 runs form a matched performance comparison.
The adaptive run changed the evidence pool and prompt constraints. The final
row combines 64 unchanged records with 16 fresh decisions.

## Verify the results

Download the [versioned data archive](https://github.com/jiatongliU7/FailureSensorIQ-Verification/releases/tag/pump80-data-v1)
with the following commands from the repository root. Python 3.11 or later,
curl, shasum and unzip are sufficient. No model, GPU or cloud account is required.

```bash
mkdir -p local_runs
curl -fL https://github.com/jiatongliU7/FailureSensorIQ-Verification/releases/download/pump80-data-v1/pump80-evidence-v1.zip -o local_runs/pump80-evidence-v1.zip
echo 'ba63b02ae233663bb0ff85446d3ccdb927346bfb5ec6dbd2148ffa3f1391135b  local_runs/pump80-evidence-v1.zip' | shasum -a 256 -c - && \
  unzip -oq local_runs/pump80-evidence-v1.zip -d local_runs/pump80-data
python3 workflow/evaluations/2026-12-17-pump80-l4/verify.py
python3 workflow/evaluations/2026-12-17-wide80/verify.py
```

The archive contains claim-level outcomes, source identifiers, summaries
and configuration records. Its folders mirror the reports here. It excludes
paper text, model weights, raw prompts and private run directories.
Reproducing inference requires the original inputs described in the
[fixed-candidate protocol](../PUMP80.md) and [adaptive protocol](../WIDE.md).
