# Adaptive Pump80 literature verification

Each of the 80 pump claims starts with 25 candidate works. The first pass
selects five. When the agent reports insufficient evidence or conflicting
citations, it generates a gap-specific query and searches a separate local
reserve for up to five additional studies. A decisive first round ends the
search. Execution errors are recorded separately and stop that claim.
The maximum is ten selected papers and twelve model calls, including up
to two synthesis calls. The final synthesis can see the original quotations
from both rounds. Earlier contradictory evidence remains visible to the judge.

## Run

Install the workflow dependencies with `./workflow/setup.sh` and activate the
environment. Run the first command on a networked client before allocating
a GPU. Run Verify on the vLLM host. Run Compare with both result directories
in the same checkout.

```sh
source .venv-workflow/bin/activate
./workflow/run_wide.sh prepare
# Start bash workflow/serve_l4.sh separately in the vLLM environment.
./workflow/run_wide.sh verify
./workflow/run_wide.sh compare
```

The networked stage saves the initial and reserve candidate pools before
inference. OpenAlex is the initial provider. When its free quota is exhausted,
Crossref and Europe PMC supply missing pools. Records are deduplicated by
identifier, DOI or normalized title within each claim. Metadata-only and
retracted records are excluded from model evidence. Retrieval uses BM25,
a pump text filter, fault keywords and a 1.18 weight for article bodies.
The follow-up is a new search over pre-fetched local records, without a
second live web API request. This isolates inference from network delays.

The downloader attempts public PDF locations among the first ten ranked
initial and nine reserve candidates per claim. It also checks open-access
PMC XML. The selection stage indexes extracted text and supplies up to
6,500 characters of ranked passages per article, retaining original PDF
page or XML paragraph locators. It falls back to abstracts. Documents
may describe different pump designs or test regimes. Exact citations do
not independently establish that a finding applies to the target pump.

The GPU run uses a document-first prompt, vLLM prefix caching, four Verify
workers, four inference slots and reusable SQLite sessions. It restricts
single-document sentence IDs and limits each response to three evidence
items and three limitations. The simulation side uses the same archived
conditional Pump MCP results at L3 and 25 °C. Prepare and fresh waveform
processing are outside the timing scope.

## Inputs and checks

The GPU client needs the repository, the claim file and the prepared
`local_runs/integrated/wide/selected` snapshot. It writes new directories
`wide_probe` and `wide_l4` under `local_runs/integrated`. Use a fresh output
location for each experiment. The comparison reads the original private
`cloud_expanded` results alongside `wide_l4`, verifies the MCP records and
recomputes all judgments. It checks actual prompt hashes and extracted
sentences, then writes `comparison/summary.json` and `comparison/paired.json`
under the new run directory. Public metadata cannot recreate the exact
snapshot because search results and open-access locations change.

Use `python -m unittest workflow.tests.test_wide` to exercise early stopping
and cross-round synthesis. The full preflight forces abstention for all
claims to verify that retrieval returns distinct papers and stays within
the call budget. Its synthetic responses are discarded.

## Selective recovery

The original adaptive run used commit a12fee2. The revised client limits
each evidence item to one sentence and allows 360 seconds per model call.
With the original private inputs and a running server, reproduce the
[selective rerun](evaluations/2026-12-17-wide80/retry16/) from the repository root.

```bash
python -m workflow.wide_batch --name retry16 --ids PA053 PA062 PA073 PA003 PA008 PA013 PA015 PA033 PA040 PA043 PA002 PA036 PA034 PA012 PA005 PA017
python -m workflow.wide_retry_report
```

The report requires both original run directories. It verifies the retry
IDs against the original failures and writes a separate merged result.
