# Retrieval engine

BGE-M3 dense retrieval, BM25 and reciprocal rank fusion share a Qdrant index.
The experimental text API searches lesson evidence first when a cache is bound,
then uses one answering call with one optional full-corpus recovery. It checks
citation integrity without a separate planner, classifier or LLM judge.
The local lecture player can use this engine through `serve_voice.py`; the older
relay-only bootstrap remains available separately.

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
Qdrant Cloud strict mode also requires payload indexes for `unit_ids` (keyword)
and `publication_eligible` (bool). New notebook builds create these automatically.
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
end a volatile session and cancel its active turn. Explicit legacy SQLite and
PostgreSQL modes remain separate options; no database migration is needed for
lesson memory. PostgreSQL requires its existing explicit migration.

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

Each answering phase makes at most one provider request. Provider failures stop
the turn; they do not trigger hidden model fallback or repair calls. Configure
`RAHBAR_RAG_MODELS` centrally (`RAHBAR_RAG_JUDGE_MODELS` is only for offline evaluation); free-tier confirmation
is required for hosted CLI runs. All-exhausted, authentication and malformed-output
errors stop rather than retry forever. No full voice or hosted acceptance is claimed.
The exact `gemini-2.5-flash` and `gemini-2.5-flash-lite` routes use a 512-token
thinking budget, leaving room in the output budget for structured answers.
Other models retain their own defaults; truncated responses remain rejected.
See Google's [thinking-budget documentation](https://firebase.google.com/docs/ai-logic/thinking).
Remote Qdrant queries use a 30-second request timeout; this is a failure bound,
not a latency acceptance target.

## Local voice integration

`serve_voice.py` connects the course AnswerService to the existing lecture HTTP and
WebSocket endpoints. Both typed and spoken questions use the same answering loop.
It uses the supplied-content policy and makes no separate planning or checking LLM
call. Normal turns use one answering inference; recovery uses at most two.

From the retrieval worktree, with the existing prepared relay lesson and model cache:

```bash
PYTHONPATH=app/server \
HF_HOME=/home/hunain/Rahbar/.cache/retrieval/huggingface \
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
RAHBAR_RAG_MODELS=gemini-3.5-flash-lite \
/home/hunain/Rahbar/.cache/retrieval/venv/bin/python tools/retrieval/serve_voice.py \
  /home/hunain/Rahbar/.cache/retrieval/cleaned-v4 \
  --project-root /home/hunain/Rahbar \
  --lecture-directory /home/hunain/Rahbar/.cache/relay-lecture \
  --revision 5617a9f61b028005a4858fdac845db406aefb181 \
  --free-tier-confirmed
```

The existing web player proxies `/dev` to this service on port 8000. Configure
speech and retrieval credentials through the central `.env`/`.env.local` loaders.
Starting the server does not synthesize narration; use the existing prepared lesson.
Learner voice interactions call the configured STT/TTS providers and may incur their
normal costs. This launcher uses the existing local session store, without a schema
migration or remote database writes.

The committed voice launcher still uses an explicit `--lesson-unit CORPUS_UNIT_ID`
for startup prefetch. Automatic application lifecycle wiring is a separate handoff
for the application owner; it is not enabled by this Python-backend-only change.

The Python backend exposes `LessonCacheLifecycle` for application integration:
- `source_units(records, topics, source_hash)` joins normalized source topics and
  source-file provenance without fuzzy guessing. Multiple matching units share
  one bounded cache, capped at 128 chunks.
- Call `acquire(owner)` from the application's event loop when a lesson connection
  or turn starts; use unique owner IDs. Bind `manager.search` as the answering
  service's `cached_search`. An unmapped lesson logs and returns no cached hits.
- Call `release(owner)` when that connection or turn ends. The last owner releases
  the cache; late results from a released generation are discarded.
- Await `close()` on application shutdown before closing the shared index client.

While owners remain, refresh starts at 80% of the default 30-minute TTL. A failed
refresh logs its error type and retries after 30 seconds. Expired or unavailable
cache evidence returns no hits, allowing AnswerService's full-corpus fallback.
The cache stores source evidence and existing vectors; it makes no prediction or
answering-model calls. Shared index-lock contention and live latency remain
unmeasured. Application session routing and voice playback remain separate work.

A multi-sentence answer is spoken as one bounded utterance (maximum 60 seconds),
with the union of its validated evidence IDs. Per-sentence citations are checked
before synthesis. The player records history only after playback starts and ends;
interrupted or failed replies are not added. Source quotes are not read aloud.
Normalization is limited to Unicode NFC/whitespace; technical pronunciation,
unit expansion and incremental first-audio streaming remain future work.

Clarification is a distinct event outcome and does not resume the lesson. Its
original question and resume intent remain in volatile session memory even when
older conversation turns leave the bounded history window. A follow-up receives
that pending question plus delivered history. A completed answer/refusal clears
it; a social reply retains it. Explicit pause disables pending automatic resume.
Questions asked while already paused stay paused after their answers, including
spoken questions. Cancellation fences model results and speech playback.

The legacy `ApprovedSentence` event name means released for playback here; it does
not claim expert review or semantic entailment. No bulk expert review/authoring is
required for supplied corpus retrieval. Citation integrity remains a mechanical
check, with factual support instructed in the answer prompt.

Regression coverage exercises the actual WebSocket session flow and HTTP model/
speech adapters with mocked providers. This establishes integration behavior,
not live voice quality, latency, or production readiness. The gateway still hosts
the existing prepared relay lesson; general lesson selection is subsequent work.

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
acquire it. The committed voice/text launchers still use `--lesson-unit UNIT_ID`
for startup-only prefetch until the separate application wiring is applied.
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

Clarification uses server-owned history and volatile pending-question state in the
voice path. Both pipeline and retrieval logs share session/turn/generation identity.
Cache-first operation has local/mock regression coverage; latency and answer-quality
improvements have not been measured live.
