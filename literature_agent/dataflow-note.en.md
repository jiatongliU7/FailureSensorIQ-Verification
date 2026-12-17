# Literature Agent Note: From a Claim to an Evidence-Based Judgment

> **Reading guide:** The input is a claim to verify. The agent retrieves literature, extracts traceable evidence, and produces a judgment with applicable conditions. An evaluator then checks the result against a separately stored reference answer.
>
> This note uses actual SciFact experiment records; no new model calls were made. The main example is **claim 400 / single mode**, with **claim 858 / iterative mode** as a second example. These examples demonstrate scientific literature verification, not accuracy in the industrial equipment domain.

## 1. What is being verified?

**Input claim:**

> Exposure to fine particulate air pollution is unrelated to anxiety prevalence.

The agent must determine: **Does the literature support the claim, refute it, or provide insufficient evidence?**

The actual run produced the following results:

| Item | Observed result |
|---|---|
| Search scope | Local SciFact corpus of 5,183 abstracts |
| Candidate documents | 5 |
| Extracted evidence | 1 contradicting evidence card and 4 background evidence cards |
| Final verdict | **REFUTED** |
| Reference label | REFUTED, matching the prediction |
| Model calls | 6: 5 extraction calls + 1 synthesis call |
| Total time | 22.67 seconds |
| Tokens | 8,783 input; 2,765 output |
| Monetary cost | Pricing was not available for calculation; `null` does not mean free |

## 2. The data flow at a glance

```mermaid
flowchart TD
    A["Input: Pollution exposure is unrelated to anxiety"] --> B["Query planning: Generate 1 search query"]
    B --> C["Local retrieval: Select 5 of 5,183 abstracts"]
    C --> D["Evidence extraction: Read each abstract, 5 model calls"]
    D --> E["Citation validation: Check documents and sentences, reconstruct quotations"]
    E --> F["Evidence cards: 1 contradicting + 4 background"]
    F --> G["Evidence synthesis: Model call 6"]
    G --> H["Output: REFUTED + evidence + conditions + resource usage"]
    H --> I["Independent evaluation: Prediction matches reference label"]
    J["Reference answer held by evaluator"] --> I
```

**The reference answer is used only for evaluation.** In this example, the ordinary retrieval and judgment stages receive neither the correct label nor the manually annotated evidence sentences.

## 3. What new data does each step produce?

### Step 1: Receive and normalize the claim

The input includes the claim text and identifier `400`. The system also reserves fields for equipment, faults, sensors, and operating conditions. These fields are empty because this example does not provide them.

```json
{
  "question_id": "400",
  "claim": "Exposure to fine particulate air pollution is unrelated to anxiety prevalence.",
  "asset": "",
  "fault": "",
  "sensor": "",
  "conditions": ""
}
```

**Output of this step:** A consistently structured claim object for downstream modules. No truth judgment has been made yet.

### Step 2: Generate a query and retrieve candidate documents

This example uses the original claim as the query and searches the local abstract corpus. It does not call an online search API or download PDFs.

**Output of this step:** Five candidate documents, including their document IDs, titles, abstracts, and ranking information.

| Document ID | Topic summary | Why the content still needs examination |
|---|---|---|
| **791050** | Observational cohort study of fine particulate air pollution and anxiety | Directly addresses the relationship in the claim |
| 471921 | Air pollution and cardiovascular disease | Discusses pollution, but a different outcome |
| 42387637 | Traffic particles and DNA methylation | Discusses pollution, but a different outcome |
| 21003930 | Walking on a polluted road and cardiopulmonary responses | Discusses pollution, but a different outcome |
| 13770184 | Global burden of disease risk factors | Must be checked for direct evidence |

**Retrieval rank represents textual relevance; it does not establish whether a paper supports or refutes the claim.**

### Step 3: Extract evidence from each document

Each of the five abstracts forms one selected text chunk. The model reads them separately in five calls. It identifies relevant sentences, their stance toward the claim, and the conditions under which the findings apply.

The key document is **791050**:

*The relation between past exposure to fine particulate air pollution and prevalent anxiety: observational cohort study*

Its abstract contains 13 sentences. The model selects the following two sentences, using **zero-based** indices:

| Original sentence index | Content summary (paraphrase) | Relevance to the claim |
|---|---|---|
| **7** | Higher PM2.5 exposure is significantly associated with higher odds of elevated anxiety symptoms | Contradicts the assertion of no relationship |
| **11** | The study concludes that PM2.5 exposure is associated with elevated anxiety symptoms | Directly contradicts the claim |

Extracted conditions include a population of **71,271 women aged 57–85** in the US Nurses’ Health Study, estimated PM2.5 exposure, and an outcome defined as elevated anxiety symptoms measured by a questionnaire scale.

**Output of this step:** One `CONTRADICTS` extraction and four `BACKGROUND` extractions, with selected sentences, conditions, and explanations.

An association does not establish that pollution causes anxiety. A symptom-scale result is also different from a clinical diagnosis.

### Step 4: Validate citations and build evidence cards

The code checks that the cited text chunks and sentences exist, then reconstructs quotations from the supplied source text. Valid results become evidence cards with source identifiers.

Key fields of the main evidence card are:

```json
{
  "evidence_id": "ev_893bd3f8ef98a701b443949ec5cb",
  "doc_id": "791050",
  "sentence_ids": [7, 11],
  "stance": "CONTRADICTS",
  "text_source": "abstract"
}
```

**Output of this step:** Evidence cards traceable to the original abstract sentences. This example has no citation-validation errors.

Two checks must be distinguished: **Code can confirm that a sentence exists in the source, but this check alone cannot establish that the model has interpreted it correctly.** Interpretation must still be assessed against human annotations or an independent review.

### Step 5: Synthesize evidence into a judgment

The sixth model call reads the extracted evidence and quotations and reaches a judgment:

> The claim says “unrelated” → the directly relevant study reports an association → the verdict is **REFUTED**.

The other four documents provide background and do not directly test the anxiety relationship. Therefore, retrieving five papers must not be described as five independent sources refuting the claim.

**Output of this step:** A final verdict, explanation, citations, and limitations. The agent reaches a conclusion in one round, with stop reason `conclusive_evidence`.

### Step 6: Produce the report and evaluate separately

The final report records both execution status and the substantive judgment:

| Category | Field and meaning |
|---|---|
| Execution outcome | `status=completed`: The workflow completed |
| Claim judgment | `verdict=REFUTED`: The evidence contradicts the claim |
| Traceable evidence | Document 791050, original sentence indices 7 and 11 |
| Limitations | One directly relevant study; abstracts only; observational association; a specific population and measurement method |
| Resource usage | 1 retrieval round, 1 query, 6 model calls, 22.67 seconds, and token counts |

The evaluator then reads the separately stored reference answer: the label is **REFUTED**, and the annotated document is **791050**. Sentences 7 and 11 each constitute an alternative valid reference rationale; both are not required together.

Thus, the prediction matches the reference label, and the agent also finds the annotated document and evidence sentences. A single correct example does not establish the reliability of the entire method.

## 4. What did literature verification change in this example?

The same claim produced the following results across four methods:

| Method | Information available to the model | Verdict | Time | Input / output tokens |
|---|---|---|---:|---:|
| Direct | Claim only; relies on internal knowledge | REFUTED | 1.34 s | 134 / 90 |
| Oracle | Reference-relevant abstracts supplied in advance | REFUTED | 2.75 s | 1,252 / 326 |
| Single | Independent retrieval, one verification round | REFUTED | 22.67 s | 8,783 / 2,765 |
| Iterative | Independent retrieval, with follow-up retrieval when needed | REFUTED | 22.40 s | 9,068 / 2,892 |

Direct already answered correctly, so **this example does not demonstrate an accuracy improvement from verification**. It illustrates traceable evidence, explicit conditions, and the additional time and tokens required.

Iterative reached a conclusion in the first round for this claim and did not enter a second round. Oracle uses reference-relevant abstracts, making it a diagnostic comparison for identifying bottlenecks rather than evidence of autonomous retrieval performance.

## 5. What happens if the first round is inconclusive?

A second real example, **claim 858**, demonstrates follow-up retrieval:

> Normal expression of RUNX1 causes tumorsupressing effects.

The original dataset spelling is retained above.

| Stage | What actually happened | New data produced |
|---|---|---|
| First round | Queried the original claim, retrieved 5 candidates, and made 6 model calls | `INCONCLUSIVE` judgment |
| Gap analysis | A rule-based planner identified insufficient scope or conditions | Gap flag `insufficient_scope_or_conditions` |
| Follow-up queries | Appended terms concerning conditions, experimental validation, limitations, and counterexamples | 2 new queries |
| Second round | Each query returned 5 candidates; results were deduplicated against the previous round | 2 new documents |
| Budget exhaustion | Made 4 more model calls, reaching the total limit of 10 while selected chunks remained unprocessed | `partial_error` and a budget-error record |

The follow-up queries used these two suffixes:

- `operating conditions experimental validation`
- `limitations counterexamples`

The final record has `verdict=INCONCLUSIVE`, `status=partial_error`, and `stop_reason=execution_error`. Across both rounds, the run took **50.49 seconds**, with **10,647 input tokens** and **6,753 output tokens**.

The reference label is `SUPPORTED`. This run should count as an **execution failure**, not as a successful determination that the literature contains insufficient evidence. Iterative retrieval creates opportunities to gather more evidence, while also exposing limitations in the current allocation of the model-call budget.

### English translation of the recorded extraction for document 9076196

The model classified the passage as **background**. The following translation preserves its reasoning. The [source record](docs/reporting/dataflow-examples.json) retains the original response for auditing.

The passage describes RUNX1 as a transcription factor required for the endothelial-to-hematopoietic transition (EHT) during embryonic blood development. It identifies Gfi1 and Gfi1b as downstream targets. It does not address whether normal RUNX1 expression suppresses tumors.

The model identified three limits on the evidence.

- The paper focuses on embryonic EHT and does not examine tumor formation, tumor suppressor function or tumor phenotypes.
- It provides no evidence for the direction or causality of a relationship between normal RUNX1 expression and tumor suppression.
- The claim omits the tumor type, tissue, model and expression level needed to match the study conditions.

## 6. Suggested presentation script

> We used a real SciFact example to illustrate the Literature Agent’s data flow. The input is a claim about air pollution and anxiety. The agent retrieves five abstracts from a local corpus of 5,183, extracts evidence from each, and checks that citations can be traced back to the source text. One study directly contradicts the claim, while the other four provide background. The model then synthesizes the evidence and returns REFUTED, together with sources, applicable conditions, and resource usage. The judgment matches the separately stored reference answer. This run used six model calls and took approximately 22.67 seconds. Because the direct model response was also correct, this example demonstrates traceability rather than an accuracy improvement. A second example shows that iterative verification can fail when the call budget is exhausted, so correctness, execution success rate, and runtime cost all need to be evaluated.

## Appendix: Source records and technical notes

- [Selected records for this note](docs/reporting/dataflow-examples.json): Selected experiment records for claims 400 and 858.
- [Complete prediction records](experiments/scifact_pilot_2026-10-29/deepseek_four_modes/predictions.jsonl): Original results for all four methods.
- [Experiment documentation and aggregate results](experiments/scifact_pilot_2026-10-29/README.md).

Main example run ID: `0e146c44d6784c27807a8e6c0cd08d6d`.

During synthesis, quotations within an evidence card are renumbered from zero. In this example, internal sentences `0` and `1` map to sentences `7` and `11` in original document 791050. The numbering schemes refer to different levels; they are not inconsistent citations.

The recorded response model name is `deepseek-flash`. This alias alone does not independently establish the exact model-weight snapshot.
