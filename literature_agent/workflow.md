> The diagram below describes the independent `verify` baseline. The additional `prepare` path retains bounded parameter retrieval and adds a deterministic main case 3.0 output adapter. Native request fields and literature evidence requirements are separate; see [the operator manual](README.md#from-a-relation-to-a-simulator-request).

# Literature Agent: Evidence-Based Verification Workflow

**Objective:** Verify an asset–fault–sensor claim against retrieved scientific literature and produce a traceable assessment with explicit operating conditions and limitations.

## Workflow diagram

```mermaid
flowchart TD
    A["1. Claim Input<br/>Asset · Fault · Sensor · Operating Conditions"]
    B["2. Query Planning — Code<br/>Generate structured search queries"]
    C["3. Literature Retrieval — Code / APIs<br/>Search enabled sources · Deduplicate · Rank with BM25"]
    D["4. Evidence Preparation — Code<br/>Read abstracts or optional PDF text<br/>Select chunks · Preserve sentence IDs and page references"]
    E["5. Evidence Extraction — LLM<br/>Identify supporting, contradicting, or background evidence<br/>Describe conditions and limitations"]
    F["6. Citation Validation — Code<br/>Check document and sentence IDs<br/>Reconstruct quotations from source text"]
    G["7. Evidence Synthesis — LLM + Code<br/>Assess the claim using extracted quotations<br/>Retain conflicts across rounds"]
    H{"Continue searching?<br/>Inconclusive result + remaining budget<br/>+ available follow-up queries"}
    I["8. Follow-up Planning — Rule-based<br/>Target missing evidence, scope, or conditions"]
    J["9. Auditable Report<br/>SUPPORTED · REFUTED · INCONCLUSIVE<br/>Evidence cards · Limitations · Execution status<br/>Tokens · Estimated cost · Time · Stop reason"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Yes| I --> C
    H -->|No| J
    C -.->|No new documents or retrieval failure| J
    F -.->|Invalid output or citation| J
    classDef code fill:#EAF2FF,stroke:#3769A5,color:#122B49
    classDef llm fill:#F2EBFF,stroke:#8055B4,color:#34204C
    classDef output fill:#E7F5ED,stroke:#32845C,color:#163D2A
    classDef decision fill:#FFF4DC,stroke:#B98726,color:#554015
    class A,B,C,D,F,I code
    class E,G llm
    class H decision
    class J output
```

The diagram summarizes the normal verification path. Missing usable text leads to an inconclusive assessment; a dry run performs retrieval without model inference. Retrieval, model, or validation failures are recorded separately from scientific uncertainty. A PDF download failure may fall back to an available abstract and is reported as a limitation.

## Slide-ready workflow description

| Stage | What happens | Responsibility |
|---|---|---|
| 1. Define the claim | Specify the relationship, equipment type, fault, sensor measurement, and operating conditions. | User / dataset adapter |
| 2. Plan queries | Build search queries from the claim and structured fields. | Deterministic code |
| 3. Retrieve literature | Query configured sources, merge duplicate records, and rank candidates with BM25. | Code and literature APIs |
| 4. Prepare evidence | Use available abstracts or optionally extracted PDF text; select relevant chunks and retain source locations. | Code |
| 5. Extract evidence | Select source sentences, assign evidence stances, and describe conditions and limitations. | LLM |
| 6. Validate citations | Verify reference IDs and reconstruct exact quotations from the supplied text. | Code |
| 7. Synthesize findings | Assess the claim from quotations; preserve conflicting evidence across rounds. | LLM with code-enforced checks |
| 8. Search again if needed | Generate additional queries when evidence is missing, conflicting, or insufficient in scope, subject to stopping rules. | Rule-based controller |
| 9. Save the result | Store the verdict, evidence cards, provenance, execution status, resource usage, and simulation handoff information. | Code |

**Supported sources:** local literature corpora, OpenAlex, Semantic Scholar, and arXiv. Only configured sources are queried. The SciFact pilot uses a fixed local corpus.

**Interfaces:** Python model/search adapters, CLI, REST API, and optional MCP. The agent runs independently of DeepSeek Harness.

## Decision and stopping rules

- **SUPPORTED:** the assessed evidence supports the claim within its stated scope.
- **REFUTED:** the assessed evidence directly contradicts the claim within matching conditions.
- **INCONCLUSIVE:** evidence is insufficient, conditions do not match, or conflicting findings remain.
- Default per-claim limits: **3 search rounds, 8 queries, and 10 model-call attempts** shared across rounds. Each query may be sent to multiple configured sources.
- Stop when a conclusive assessment is reached without retained conflicts, no new documents or queries are available, a budget limit is reached, or an execution error occurs.
- Later rounds cannot erase earlier supporting or contradicting evidence. Conflicts force an inconclusive final verdict under the current conservative policy.

## Traceability and limitations

Every verification run records queries, source text hashes, model outputs, evidence references, round decisions, tool events, and the stopping reason. Token usage and elapsed time are recorded when available; monetary cost is estimated only when the required token counts and prices are configured.

**Citation validation establishes that a quotation exists in the supplied text; it does not independently establish scientific correctness.** Semantic interpretation still requires evaluation against reference answers and human review. Distinct publications are not automatically independent studies. Follow-up planning currently uses rules, not a freely acting LLM planner. Simulation handoff lists evidence conditions and missing parameters; it does not execute a physical simulation.

## Suggested speaking script (approximately one minute)

“Our literature agent starts with a specific claim about an asset, a fault, and a sensor, together with the operating conditions. It generates search queries, retrieves candidate papers, removes duplicates, and ranks the documents. The agent then prepares relevant text passages while preserving their source locations.

The language model identifies supporting and contradicting evidence. Our code checks the cited document and sentence IDs and reconstructs the quotations directly from the source text. A second model step synthesizes the evidence, while the controller retains conflicts across search rounds.

If the result remains inconclusive, a rule-based planner can request additional searches within a fixed budget. The final report includes the verdict, evidence, limitations, execution status, token usage, time, and estimated cost when available. This makes the assessment inspectable, while scientific accuracy still needs to be measured against trusted reference answers.”
