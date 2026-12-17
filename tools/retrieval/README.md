# Retrieval engine

BGE-M3 dense retrieval, BM25 and reciprocal rank fusion share a Qdrant index.
The experimental text API searches lesson evidence first when a cache is bound,
then uses one answering call with one optional full-corpus recovery. It checks
citation integrity without a separate planner, classifier or LLM judge.
Python voice orchestration composes these services with STT/TTS and automatic
lesson caching. Website routes, browser playback and persistence remain separate.

## Current corpus

The frozen local input is root `.cache/retrieval/cleaned-v4/passages.jsonl`:
75,873 chunks, each <=512 model tokens, with 64-token overlap where needed.
`validation.json`, `quality-summary.json` and `deduplication.json` record counts,
source hashes and rule versions. Raw sources are unchanged. Numeric specifications,
conflicting detail candidates, acquisition-error material and missing circuit/visual
context are withheld by the preparation rules where detected. Structural validation
is not proof that every source statement is factually correct.

`prepare.py --whole-records` -> `map.py` -> `rechunk.py` -> `deduplicate.py` ->
`validate_corpus.py` produces versioned artifacts. Mapping normalizes formatting and
theory/practical delivery labels; unrelated topics are not fuzzy-mapped. Deduplication
preserves provenance, case-sensitive units, negation and distinct source contexts.
Near-duplicate search is approximate; candidate records remain available for review.
Use `deduplicate.py SOURCE OUTPUT --parents WHOLE_RECORD_PASSAGES` to apply source
exclusions to all derived chunks. `audit.py` checks raw inventory hashes and quality
markers. Evidence-backed exclusions can be supplied with `rechunk.py --decisions`;
corrections require separately sourced content rather than overwriting raw facts.

## Gold set and evaluation order

`build_gold.py` uses fixed source-linked scenario seeds, saves every generation and
validation response, applies corrections, and resumes accepted batches. The target
is 300 questions in 100 families: English, Urdu and mixed variants, balanced into
150 development/150 test questions. Families cover single-topic, cross-topic,
follow-up, refusal and ambiguity scenarios. `validate_gold.py` verifies exact
evidence references, scenario uniqueness and family/topic/source split separation.

Finish corpus preparation and gold validation before the full index build. A
full-corpus BM25 baseline can run immediately with `evaluate_lexical.py`; dense and
hybrid evaluation requires completed vector indexing. Use the development split
for iteration, then run the held-out test comparison. `report.py` gives language
slices, fact-group recall, complete evidence, MRR/nDCG and family-bootstrap intervals.
It separates different planner models/configurations.
Retrieval runs save a `.manifest.json` beside the result JSONL and validate the
exact gold rows, corpus fingerprint, split and configuration before resuming.
Successful planner responses are saved in `.plans.jsonl` before Qdrant searches,
so a network failure does not require another model call. Rerun the same command
to skip completed questions and reuse pending plans. Changed inputs require a new
output path. Earlier output files without manifests cannot be resumed this way.
Reports separate cached-plan retrieval latency from full-query latency.
The historical offline planner ablation uses this query selection: search each requested facet first,
then the resolved standalone question; retain the original query only when no
conversation history needs resolving. The planner writes English corpus-search
queries while final answers still follow the user's language. Ambiguous singular
references require clarification, not an expanded question about every candidate.
Planner output containing Devanagari is rejected before retrieval.
Plans record plausible `reference_candidates` for singular references. Two or
more distinct reported candidates force clarification even when the model's
`clarification` field is empty. Explicitly named comparison facets are not
reference candidates. This guard still depends on the model identifying the
alternatives; evaluate missed and unnecessary clarifications separately.
The CLI waits 13 seconds before each new hosted plan (`--pace-seconds` overrides
this); this wait is excluded from query latency. Actual quota responses still
control fallback and stopping. Pacing does not promise any free-tier allowance.
`--capacity-retries` defaults to two 60-second checkpoint resumes for HTTP 503,
and never retries HTTP 429 automatically. Sanitized status/quota fields are saved
alongside results in `.provider-events.jsonl`; response bodies and credentials are
not logged.

`evaluate.py --planned --project-root ROOT --free-tier-confirmed` runs the historical
planner ablation, not the current answering orchestration; omitting `--planned` is the raw-question ablation.
`evaluate_answers.py` checkpoints full answers, citations, exact contexts, model
identities and outcome agreement. Outcome agreement is not answer correctness.
`ragas_eval.py` measures faithfulness, context precision/recall and response relevancy
on applicable saved answers; refusal/clarification cases require separate outcome
assessment. Actual models are recorded; do not pool differing judge models.
No full-corpus dense retrieval or answer-quality target has yet been established.

## GPU notebook and remote Qdrant

The old CPU build is stopped. Use `remote_index.ipynb` with the secret-free ZIP made
by `package_notebook.py`. Root `NOTEBOOK_RUN.md` contains the short run guide. Free
Colab/Kaggle GPU availability is external; the notebook refuses CPU fallback and
never provisions paid resources. Put `RAHBAR_QDRANT_URL` and
`RAHBAR_QDRANT_API_KEY` in notebook Secrets. The model revision is pinned to
`5617a9f61b028005a4858fdac845db406aefb181`.

Each batch writes directly to remote Qdrant with `wait=True`. Deterministic point
IDs and corpus/model fingerprints allow reruns to skip acknowledged points even
when batch size changes or a runtime dies after the server applied a batch.
Different corpus/model versions use different collections. Existing incompatible
points are rejected, not overwritten. A completion manifest is written only after
the exact point-count check. `attach_remote.py` independently verifies every remote
point and writes the local manifest, so losing notebook storage is recoverable.
Website and WhatsApp course mode require Qdrant 1.20+ with BM25 scoring on
`canonical_text`, keyword indexes on `unit_ids`, `topics`, and
`provenance[].source_hash`, and a boolean filter on `publication_eligible`.
The notebook creates these indexes. The runtime only reads the hosted collection
pinned in `native_index.py`; local files are for data preparation and baseline
evaluation. The server sends each search query to Cloudflare BGE-M3 or the configured Space. Qdrant ranks 30 dense and
30 BM25 candidates and fuses them with zero-based RRF k=61. A lesson caches
up to 128 eligible point IDs, and both searches use the same filter.
For a collection built with an older bundle, attach with `--ensure-filter-indexes`
to create missing indexes after verification; existing incompatible index types
are rejected. This preserves the corpus and its vectors. Local credentials accept
either `QDRANT_URL`/`QDRANT_API_KEY` or their `RAHBAR_`-prefixed equivalents.

From the retrieval worktree, using the project-local retrieval interpreter:

```sh
PYTHONPATH=app/server python tools/retrieval/attach_remote.py \
  ../../.cache/retrieval/cleaned-v4 --project-root ../.. \
  --revision 5617a9f61b028005a4858fdac845db406aefb181 --ensure-filter-indexes
```

Local `index.py` supports `--device cpu|cuda`, `--batch-size` and
`--bucket-by-length`. `benchmark_embedding.py` measures CPU settings if needed.
Use server Qdrant for real runs; embedded Qdrant is for tests. Do not query and build
the same embedded directory concurrently. Requirements are pinned in the two
requirements files; keep caches and environments project-local.

## Development text API

Run from this worktree with `PYTHONPATH=app/server` and the retrieval environment:

```sh
python tools/retrieval/serve.py INDEX --project-root ROOT --revision REVISION --free-tier-confirmed
```

Central configuration reads the remote URL/key; keys cannot be redirected via a
mismatching `--url` override. The API binds to loopback port 8010. Create a session
with `POST /dev/rag/sessions`, then submit question/revision to
`POST /dev/rag/sessions/{session_id}/turns`. History is server-owned, bounded to four
turns, with a 30-minute idle TTL and optimistic concurrency. Memory storage is the
default; closing or restarting the process clears it. DELETE the session URL to
end a volatile session and cancel its active turn. No database migration is needed;
persistent application history is outside this local test harness.

`--content-policy supplied` is the default following the supplied-corpus decision.
It accepts cleaned, traceable source passages without requiring human review;
excluded/withheld or untraceable records remain ineligible. Existing review metadata
is preserved, not fabricated. Exact citation IDs and quotes are checked; semantic support is instructed in the
answer prompt, not independently established by code.

`--content-policy prepared-facts` remains an optional narrow diagnostic policy: only mapped,
traceable, unflagged conceptual Q&A qualifies, excluding procedural terms and
numerical specifications. The same mechanical citation checks apply.
`--content-policy reviewed` retains the stricter publication-metadata path. The
core AnswerService defaults to supplied content; reviewed-only remains an explicit option.
This avoids making bulk manual review a prerequisite while keeping uncertain or
procedural evidence out of the prepared-fact path.

Each answering phase tries up to three distinct models in configured order
on quota, availability or transport failures. Each process tracks minute and
Pacific-day usage estimates in memory. Restarting resets local counters.
Configure `RAHBAR_RAG_MODELS` centrally (`RAHBAR_RAG_JUDGE_MODELS` is only for offline evaluation); free-tier confirmation
is required for hosted CLI runs. All-exhausted, authentication and malformed-output
errors stop rather than retry forever. No full voice or hosted acceptance is claimed.
The exact `gemini-2.5-flash` and `gemini-2.5-flash-lite` routes use a 512-token
thinking budget, leaving room in the output budget for structured answers.
Other models retain their own defaults; truncated responses remain rejected.
See Google's [thinking-budget documentation](https://firebase.google.com/docs/ai-logic/thinking).
Remote Qdrant queries use a 30-second request timeout; this is a failure bound,
not a latency acceptance target.

## Python/application boundary

Hunain owns the Python backend: retrieval, bounded Gemini answering, STT →
AnswerService → TTS orchestration, automatic lesson caching, cancellation, tracing,
corpus/index tooling and evaluation. Arfa owns website routes, authentication,
website persistence, browser playback, pause/resume and frontend event contracts.
The website and WhatsApp share the remote index in course mode.

`build_course_pipeline(...)` in `rahbar.bootstrap` composes the speech adapters,
answer service and cache manager. It maps lesson source topics plus source-file
hash to corpus units and binds cache search automatically. The website adapter
supplies the selected lesson and signals `enter_lesson(teaching, owner)` and
`leave_lesson(owner)`; Python handles warming, refresh and release. Turns also
acquire/release ownership automatically. Await `pipeline.close()` before closing
shared HTTP/index clients during service shutdown.

`TurnContext` carries volatile history and the pending original clarification
question into the Python pipeline. `AnswerService.answer(...)` receives both;
the website adapter supplies confirmed conversation state and handles playback
acknowledgements. This does not require persistent lesson history or a DB change.

The website cache shares up to 128 source point IDs across active owners, refreshes at 80%
of its default 30-minute TTL, and discards late results after release. Unmapped,
empty or expired caches fall back to full-corpus retrieval. The answering LLM can
request one expanded full-corpus search batch. No extra classifier or answer-checking
LLM call is added.

The standalone `serve.py` harness stores only volatile sessions and optionally
warms a cache at startup with `--lesson-unit`. Persistent session adapters and SQL
migration files are outside this Python retrieval scope. This cleanup does not
execute any database migration or delete persisted data.

## Generalization evaluation discipline

Freeze planner code, data and comparison settings before model calls. Compare the
historical and candidate planners on identical development families outside the
prompt-tuning subset, and report source/topic overlap. Keep held-out test families
unused until the candidate is selected. Synthetic contrasts test mechanisms such
as aliases, explicit topic selection, ambiguous references and independent turns;
they do not establish technical answer correctness.

The evaluator records invalid plans as failures and checkpoints them without
retrying into success. Provider availability failures are separate. Preserve
reference labels when inspecting results; potentially equivalent evidence needs
independent review. Report retrieval coverage separately from publication-policy
coverage and end-to-end answer quality. A turn having history does not by itself
mean the question depends on that history.


## Cache-first answering and traceability

The cache lifecycle library supports automatic refresh when application owners
acquire it. The text launcher uses `--lesson-unit UNIT_ID` for startup-only prefetch.
Both paths load at most 128 supplied source chunks and their existing vectors into volatile
memory. No prediction model or new document embedding is called. The actual learner
question searches that cache with dense/BM25 RRF. An empty, expired or ineligible
cache falls directly back to full-course retrieval before the answering call.
No cache score is interpreted as evidence completeness.

The answering LLM returns exactly one action: `answered`, `social`, `clarification`,
`retrieve`, or `refused`. A `retrieve` action can request at most three queries in
one full-corpus batch. Its new evidence takes priority when packing context, then
one final answering call must answer, clarify or refuse. The recovery path cannot
search again. Normal turns use one answering call; recovery uses two. Malformed
or mixed actions fail without a repair call, and no partial answer is released.

Code checks enforce shapes, bounds, known citation IDs, exact nonblank quotes,
release/turn identity and cancellation. They do not prove factual correctness or
semantic entailment of generated explanations. A greeting is handled by the same
answering call. An empty context cannot support a factual answer with valid citations.
The model's interpretation of relevance and ambiguity still needs live evaluation.

The CLI writes rotating `.cache/logs/retrieval.jsonl` under the project root.
Trace records include turn/session/index identity, stage timing, evidence IDs,
model request counts, outcomes and safe failure locations. Raw questions, audio,
credentials and exception payloads are excluded. Closing a memory session cancels
an active request. Already running blocking search workers may finish, but their
late results are discarded. The turn deadline is 100 seconds, not a latency target.

Clarification accepts server-owned history and an explicit pending question.
Retrieval traces carry the supplied session/turn/generation identity.
Cache-first operation has local/mock regression coverage; latency and answer-quality
improvements have not been measured live.
