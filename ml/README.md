# Speech recognition adaptation

Scripts for adapting a Whisper-family model to Pakistani Urdu-English speech on
[ASLP-lab/UrduSpeech](https://huggingface.co/datasets/ASLP-lab/UrduSpeech) and for
scoring it against other systems on the dataset's human-corrected benchmark.

| File | Purpose |
|---|---|
| `asr/data.py` | Download the dataset, build the splits, convert audio to 16 kHz |
| `asr/split_long.py` | Split 30–35 s training clips into two transcript-aligned parts |
| `asr/train.py` | Fine-tune (all weights or LoRA), resumable, best checkpoint chosen on validation WER |
| `asr/transcribe.py` | Transcribe a split with any supported model |
| `asr/convert.py` | Turn the Hinglish model's Devanagari output into Urdu script (the proposal's default STT) |
| `eval/score.py` | Results table with bootstrap confidence intervals |
| `eval/sanity.py` | Checks on saved outputs: runaway repetition, over-long or empty outputs, stray tokens |
| `eval/text.py`, `eval/metrics.py` | Scoring normaliser and metric definitions |

Run every command from the repository root. `DATA` and `RUNS` stand for two
folders outside the repository, on a disk with enough space; nothing under them
is committed.

## Splits

All splits are fixed by `data.py manifest` with seed 0 on a pinned dataset revision.

| Split | Source | Code-switched hours | Used for |
|---|---|---|---|
| `train` | corpus | 72.7 | Training |
| `val` | corpus | 8.0 | Choosing checkpoints and settings |
| `heldout` | corpus | 5.0 | Kept out of training; later fine-tuned on with machine or human-corrected transcripts |
| `test` | benchmark | 6.0 | Final results only |
| `excluded` | corpus | 1.3 | Shares text or audio with the benchmark |

- **Test** is the benchmark, scored against its `ground_truth` field. It is never
  used to train, to choose a checkpoint or to choose a setting.
- **Benchmark overlap**: a corpus clip that shares a run of 8 words with any
  benchmark clip is excluded, and after `audio` so is any clip with identical samples.
- **Validation** is 10% of each content category, taken as contiguous runs of
  diarised speakers so that neighbouring speakers of one recording stay together.
- **Held-out** is a stratified random sample of code-switched training clips of at
  most 28 s: the same share of every content category, at least 5 hours in total.
- The dataset has no recording identifier, and the benchmark comes from the same
  programmes as the corpus, so speakers are not guaranteed disjoint between splits.
- Duplicate rows, rows without audio and rows with empty text are dropped.
- The benchmark has folders named both `PODCAST` and `Podcast`, each with its own
  transcript file. Both are read; they are stored as `.clash1` and `.clash2` files so
  that neither overwrites the other on a disk that ignores letter case.

## 1. Machine check

```
nvidia-smi
python --version
```

Note the GPU model, its memory and the free disk space. The steps below need
Python 3.10 or newer and about 80 GB free while downloading (about 10 GB after).
They were written for a 12 GB GPU.

## 2. Setup

Create an environment, install the PyTorch build for the machine's CUDA version
using the command from pytorch.org, then:

```
pip install -r ml/requirements.txt
python -m pytest ml/tests
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

All tests must pass and the last line must print `True`.

## 3. Data

```
python -m ml.asr.data download --root DATA
python -m ml.asr.data manifest --root DATA
```

`manifest` prints `split_fingerprint`. It must be `93e5ddfff5a87f3c`; any other
value means the splits differ from the ones above, so stop and find out why.

```
python -m ml.asr.data audio --root DATA --delete-raw
python -m ml.asr.split_long --root DATA
```

`download` fetches the transcripts of every subset and the audio of the
code-switched corpus and the benchmark (44.1 kHz stereo). `audio` writes 16 kHz
mono copies and, with `--delete-raw`, removes each original afterwards.
`DATA/manifests/stats.json` records what every step kept and dropped.

Whisper reads at most 30 s and corpus clips are capped at 35 s, so `split_long`
cuts each longer training and validation clip once, at the longest pause between
two neighbouring words that both have alignment times, leaving both parts within
30 s. Numbers and other words without letters get no alignment times, so a cut is
never placed next to one. It prints how many clips were split and how many were
left whole (those are not trained on). Each part records its alignment score,
pause length and loudness at the cut. Then check the split and copy 20 pairs for
listening (half with a number near the cut, half with the shortest pauses):

```
python -m ml.asr.split_long --root DATA --check --listen LISTEN
```

The check must print `all pairs pass`. Fill in the verdict column of
`LISTEN/pairs.tsv`.

To split again (after a change to `split_long`), rebuild the manifest first. The
16 kHz files already written are reused, so the original WAV files are not needed:

```
python -m ml.asr.data manifest --root DATA
python -m ml.asr.data audio --root DATA
python -m ml.asr.split_long --root DATA
python -m ml.asr.split_long --root DATA --check --listen LISTEN
```

## 4. Cost on a 12 GB GPU

Training all weights of these models needs more than 12 GB: the weights, their
gradients and the optimiser state of the 809M-parameter turbo model alone come to
about 13 GB. Every run therefore uses LoRA, which trains small added matrices and
keeps the original weights fixed.

`LORA` in the commands below stands for:

```
--method lora --gradient-checkpointing --batch-size 8 --grad-accum 2
```

Measured on an RTX 3060 with the turbo model: 10.2 s per step of 16 clips, so one
pass over the 26,127 training clips is 1,633 steps or 4.6 hours; scoring 600
validation clips takes 5.6 minutes. If the GPU runs out of memory, halve
`--batch-size` and double `--grad-accum`.

During training, 600 validation clips are scored with greedy decoding every 500
steps to pick the best checkpoint. Choices between runs are made on the whole
validation set with `transcribe` and `score`, as shown below.

Before every long run, add `--preflight` to the same command. It takes about five
minutes: 10 steps on the clips with the longest transcripts, validation on the 32
longest, then it prints peak GPU memory, seconds per step and the estimated time
of the full run, in `OUT/preflight`. Start the real run only if the memory is below
the GPU's size and the estimate is what you expect. On Windows, memory above the
GPU's size is lent from system memory without an error and makes every step far
slower; both scripts print a warning when that happens. A training run stops by
itself if the loss becomes not-a-number, and refuses to resume when its settings
or the manifest have changed.

## 5. Experiments

Every choice in this table is made on `val`. The step counts are fixed here,
before any result on `test` is seen.

| Run | Start from | Changes | Steps | Compared on |
|---|---|---|---|---|
| `lr-1e-4`, `lr-3e-4`, `lr-1e-3` | turbo | learning rate | 500 | `val` |
| `scope-decoder` | turbo | LoRA in the decoder only | 500 | `val`, against the chosen `lr-*` run |
| `base-large` | large-v3 | base model | 500 | `val`, against the chosen `lr-*` run |
| `full-seed0`, `full-seed1`, `full-seed2` | chosen base | seed | 4000 | `val`, then `test` |
| `rank-16`, `rank-32`, `rank-64`, `rank-128` (optional) | chosen base | LoRA rank | 1500 | `val` |
| `heldout-machine-seed0..2` | `full-seed0/best` | published transcripts | 400 | `test` |
| `heldout-human-seed0..2` | `full-seed0/best` | corrected transcripts | 400 | `test` |

Learning rate (repeat with `3e-4` and `1e-3`):

```
python -m ml.asr.train --root DATA --base openai/whisper-large-v3-turbo LORA --lr 1e-4 --warmup-steps 50 --eval-steps 250 --out RUNS/lr-1e-4 --max-steps 500
```

LoRA scope and base model, with the learning rate just chosen:

```
python -m ml.asr.train --root DATA --base openai/whisper-large-v3-turbo LORA --lora-scope decoder --lr <chosen> --warmup-steps 50 --eval-steps 250 --out RUNS/scope-decoder --max-steps 500
python -m ml.asr.train --root DATA --base openai/whisper-large-v3 LORA --lr <chosen> --warmup-steps 50 --eval-steps 250 --out RUNS/base-large --max-steps 500
```

Compare any two runs on the whole validation set:

```
python -m ml.asr.transcribe --root DATA --split val --subsets US-CS --name lr-3e-4 --model RUNS/lr-3e-4/best
python -m ml.asr.transcribe --root DATA --split val --subsets US-CS --name scope-decoder --model RUNS/scope-decoder/best
python -m ml.eval.score --root DATA --split val --systems lr-3e-4 scope-decoder --baseline lr-3e-4
```

Decoder-only LoRA is adopted only if its validation WER is not worse than the
full-scope run's by more than the interval `score` prints for their difference.
Record the seconds per step of each run; the base and scope comparisons are at
equal steps, not equal time.

The main model, once per seed:

```
python -m ml.asr.train --root DATA --base <chosen> LORA --lr <chosen> --out RUNS/full-seed0 --max-steps 4000 --seed 0 --keep-checkpoints
```

`--keep-checkpoints` keeps every checkpoint instead of the best and the latest, so the
learning curve can be scored on the whole validation set later. Every validation pass
also writes its outputs to `OUT/validation/step-N.jsonl` (id, reference, output), and
`run.json` records the real training seconds of each start or resume under `sessions`
(`train_seconds_total` is their sum). The logged training loss is multiplied by the
gradient-accumulation factor; divide by it when plotting.

Running a command again resumes it from its last checkpoint. A checkpoint is written
after each validation pass, so stopping in the middle of one loses the steps since
the previous checkpoint. `RUNS/<name>/run.json` holds the arguments, data counts,
code revision and the validation curve. A validation WER that rises while the
training loss keeps falling means overfitting; `best/` holds the checkpoint from
before that point.

The held-out pair differs only in transcripts:

```
python -m ml.asr.train --root DATA --base RUNS/full-seed0/best LORA --lr <chosen> --warmup-steps 40 --eval-steps 100 --train-split heldout --out RUNS/heldout-machine-seed0 --max-steps 400 --seed 0
python -m ml.asr.train --root DATA --base RUNS/full-seed0/best LORA --lr <chosen> --warmup-steps 40 --eval-steps 100 --train-split heldout --labels corrected.jsonl --out RUNS/heldout-human-seed0 --max-steps 400 --seed 0
```

`corrected.jsonl` has one `{"id": ..., "text": ...}` per line. Clips without a
corrected transcript are left out, so if any are missing give the first command a
`--labels` file with the published transcripts of the same clips.

Other conditions use the same script: `--lora-r 64` for the rank, `--train-hours 25`
for a random subset, `--subsets US-CS US-Std US-EngPk` to add the monolingual data,
`--whole-clips-only` to leave out the parts made by `split_long`.

Training and validation use mixed precision (weights kept in 32-bit, computation in
16-bit). `transcribe` loads Whisper and Seamless models in 16-bit on a GPU.

## 6. Benchmark results

Every system is transcribed under one protocol, recorded with its outputs in
`DATA/hyps/<split>/<name>.json`:

- audio over 30 s (84 code-switched and 13 Urdu-only test clips) is cut at its
  quietest 0.2 s into pieces of at most 30 s, the same for every system;
- greedy decoding, with no beam search, sampling or temperature fallback;
- output capped at 30 tokens per second of audio plus 20, at most 440 per piece
  (references need at most 30 per second), and every clip that reaches the cap is
  counted;
- language forced to `ur` for Whisper models (`hi` for the Hinglish model), as for
  our own model; `--language auto` gives the detection condition;
- Whisper and Seamless in 16-bit on the GPU, MMS in 32-bit.

Whisper models are also run with `--decoding fallback`, Whisper's own recipe: an
output that repeats itself (token compression ratio above 1.35) or that the model is
unsure of (mean log-probability below -1) is decoded again at temperatures 0.2 to
1.0, with a fixed seed. The no-speech skip is not used, because every benchmark clip
contains speech.

Conditions per system, fixed before any result of our own model is seen:

| System | Language | Decoding |
|---|---|---|
| whisper-large-v3-turbo, whisper-large-v3 | `ur`, `auto` | greedy, fallback |
| kingabzpro/whisper-large-v3-urdu | `ur` | greedy, fallback |
| Trelis/whisper-hinglish-preview | `hi` | greedy, fallback |
| MMS, Seamless, Omnilingual | their Urdu setting | their own |
| ours | `ur` | greedy (headline), fallback |

The main table gives each baseline in its condition with the lowest code-switched
WER, the condition most favourable to it, and all conditions go in an appendix.
Next to WER it reports insertion rate and the share of looping and capped outputs.
`score --common-clean` repeats the comparison on the clips on which no system in the
table loops, so a difference that comes only from looping can be told apart.
`sanity --confusions 30` measures word-spacing and digit conventions and lists the
most common substitutions, to check the normaliser before the final table.

The proposal's default STT is the Hinglish model followed by a converter. It is built from
the saved Hinglish outputs, so nothing is transcribed again:

```
python -m ml.asr.convert --root DATA --name hinglish-trelis --out hinglish-trelis-conv
python -m ml.asr.convert --root DATA --name hinglish-trelis-fb --out hinglish-trelis-fb-conv
```

Aksharamukha writes each Devanagari span in Urdu script and a lexicon layer repairs the
spelling (version 1 of the team's tables, as validated, defects included; English words are
left whole, apostrophes deleted as in the scorer). The lexicon is
built from the transcripts of the `train` split only, so no benchmark text reaches it.
The share of the Hinglish model's error that the converter removes is
(WER before - WER after) / WER before.

Run each system first with `--preflight 30` (30 clips per subset, the longest half
included). It prints the output checks of `ml.eval.sanity` and the estimated time
for the whole test set. Run the full command only if the checks print no warning.

```
python -m ml.asr.transcribe --root DATA --name whisper-turbo --model openai/whisper-large-v3-turbo --preflight 30
python -m ml.asr.transcribe --root DATA --name whisper-large-v3 --model openai/whisper-large-v3
python -m ml.asr.transcribe --root DATA --name whisper-turbo --model openai/whisper-large-v3-turbo
python -m ml.asr.transcribe --root DATA --name urdu-kingabzpro --model kingabzpro/whisper-large-v3-urdu
python -m ml.asr.transcribe --root DATA --name hinglish-trelis --model Trelis/whisper-hinglish-preview --language hi
python -m ml.asr.transcribe --root DATA --name mms-1b --model facebook/mms-1b-all --backend mms
python -m ml.asr.transcribe --root DATA --name seamless-v2 --model facebook/seamless-m4t-v2-large --backend seamless
python -m ml.asr.transcribe --root DATA --name omni-llm-1b --model omniASR_LLM_1B --backend omnilingual
python -m ml.asr.transcribe --root DATA --name ours --model RUNS/full-seed0/best
python -m ml.eval.sanity --root DATA --systems whisper-large-v3 whisper-turbo urdu-kingabzpro hinglish-trelis mms-1b seamless-v2 omni-llm-1b ours
python -m ml.eval.score --root DATA --systems whisper-large-v3 whisper-turbo urdu-kingabzpro hinglish-trelis mms-1b seamless-v2 omni-llm-1b ours --baseline ours
```

The table is printed per subset and saved to `DATA/results/test.json` with every
system's recorded settings. `score` refuses systems transcribed under different
protocols, and prints a warning for any system whose outputs fail the sanity
checks. `--max-seconds 30` scores only the clips that were not cut, as a
robustness check. A run that stops continues where it stopped, but only with
the same settings; if the GPU runs out of memory the batch size is halved and the
run goes on. A system that is not run through `transcribe` (a commercial service,
for example) is scored the same way once its output is saved as
`DATA/hyps/test/<name>.jsonl` with one `{"id": ..., "text": ...}` per line.

The omnilingual backend needs the `omnilingual-asr` package, which may not install
on Windows; its decoding is the package's own and is recorded as such.

## Metrics

Text is normalised before scoring (punctuation, diacritics, letter variants, digit
forms and case). Nothing is transliterated, so a word in the wrong script is an error.
Version 2 of the normaliser (the default; `--normaliser 1` gives the earlier one in
`score` and `sanity`) also drops accents on Latin letters and scores a few spellings of
one word as one, as listed in the decision log below.

| Column | Meaning |
|---|---|
| `wer`, `cer` | Word and character error rate, summed over clips |
| `ins_rate` | Inserted words per reference word; a high value means runaway output |
| `ur_wer` | Errors on reference words written in Urdu script, plus inserted Urdu-script words, per reference Urdu word |
| `en_wer` | Errors on reference words written in Latin script, plus inserted Latin words, per reference Latin word |
| `pier` | Point-of-interest error rate (Ugan et al., ICASSP 2025) with the reference's Latin-script words as the points: edits on those words plus insertions placed directly before one, per point; clips with no English word (or only English words) are left out and counted in the table header |
| `rom_cer` | With `score --romanised`: character error rate after both texts are written in Latin letters with uroman, so an English word in Urdu script costs less than in the plain `cer`; a sensitivity measure only |
| `en_script_kept` | Share of reference Latin words whose aligned output word is in Latin script |
| `en_exact` | Share of reference Latin words reproduced exactly |
| `latin_share` | Share of output words in Latin script; on the Urdu-only subset this is leakage |
| `devanagari_share` | Share of output words in Devanagari |

Intervals are 95% bootstrap intervals over speaker groups.

### Checking the normaliser

The normaliser (`NORMALISER_VERSION` in `ml/eval/text.py`) is checked once, by the
rules below, which were written down before any output they refer to was read. It is
frozen, and its commit recorded, before our model is run on the test set. Each
output file records the code revision it was made with.

Evidence, in this order:

1. The benchmark's own references: the Gemini draft (`gemini_text`) against the
   human-corrected text (`text`) shows which conventions the annotators changed.
   No system is involved.
2. The test outputs of all baseline systems, pooled: the 50 most common
   substitutions per system on US-CS, 20 on US-Std and US-EngPk, and 100 for the
   drafts against the references, each tagged A, B, C or D below.
3. The validation outputs of our model, only to find character encodings that the
   baselines do not produce. Our model's test outputs are not read before the freeze,
   and no rule is judged by its effect on our own score.

| Class | Meaning | Rule |
|---|---|---|
| A | Same text in different Unicode (precomposed against combining forms, Arabic against Urdu code points, Latin accents) | Adopt |
| B | Two accepted spellings of one word that never distinguish two words (thousands commas, a word-final hamza, a zero-width non-joiner as a word break, runs of single Latin letters) | Adopt only if all hold: both forms occur in the human references or in a cited reference work; the pair occurs in the pooled output of at least two systems; merging them makes no two distinct words that each occur at least 5 times in the references identical; it changes the US-CS WER of at least one system by 0.2 points or affects 100 reference words |
| C | Writing conventions: digits against spelt-out numbers, word spacing, symbols read as words, hyphenated compounds | Not normalised; covered by the sensitivity analyses below |
| D | A different word or inflection, aspiration, or the wrong script (for example ہ against ھ, ی against ے, ی against ئ) | Never normalised |

Every change applies to every system and is decided on the pooled counts. A rule that
passes is adopted even if it lowers our score, and one that fails is rejected even
if it would raise it. A change bumps `NORMALISER_VERSION`, is listed here with its
counts, and every system is rescored under both versions.

Sensitivity analyses reported next to the main table: WER under the previous and the
final version and under a minimal normaliser (NFKC, punctuation and case only); CER
with all spaces removed; WER on the clips whose reference contains no digits; and each
system's rank under each.

#### Decision log: normaliser version 2

The check was run on the 4,170 benchmark references, the Gemini drafts, and the test
outputs of 14 baseline systems (12 Whisper runs, MMS, Seamless), after the rules above
were committed (`8242bb3`). Version 1 stays available (`normalise(text, "1")`,
`--normaliser 1`); the data split and the validation curves during training are pinned
to it, so the split fingerprint and the checkpoint selection do not change. Nothing
else in the pipeline changes with the version.

Adopted. "Reference words" counts the reference words written in any form of the pair.
The four large pairs are each substituted by 12 of the 14 systems; دیجیے by 11, کیجیے by
9 and لیجیے by 4.

| Class | Rule | Reference words | Largest US-CS WER change, any system |
|---|---|---|---|
| A | Accents on Latin letters are dropped (café, cafe) | 1 (34 to 81 output words in four auto-language runs) | 0.000 points |
| B | لئے, لیئے are scored as لیے (342 : 23 in the references) | 365 | 0.188 points |
| B | چاہئے, چاہیئے, چاہئیے as چاہیے (164 : 1 : 1) | 166 | 0.065 |
| B | دیجئے as دیجیے (13 : 2), لیجئے as لیجیے (7 : 4), کیجئے as کیجیے (1 : 5) | 32 | below 0.01 |
| B | پتا as پتہ (119 : 90) | 209 | 0.062 |
| B | پے as پہ (565 : 20; all 20 mean "on") | 585 | 0.127 |

The size condition is met through the 100 reference words, not through the 0.2-point
alternative: by پتہ/پتا and پہ/پے on their own, and by the -ئے/-یے family as one rule
(five members, 563 reference words together). Both spellings of every adopted pair occur
in the human references, so no reference work is cited. The other members of the same family
(کیے/کئے, دیے/دیئے, دیکھیے, رکھیے, اٹھیے, بیٹھیے, بنیے) have a second form that does not
occur in the references; they are not adopted, and each would change a WER by at most
0.004 points. The grouping of the -ئے/-یے family was set after reading the pooled
baseline confusions and before the counts were run.

Rejected, with the failed condition: جائے/جائیے and گئے/گیے (different words;
condition 3 and 1); کہا/کہہ, جگہ/جگا, بچہ/بچا, سارا/سارہ, تیرا/تیرہ, منہ/منا, ذرا/ذرہ,
رویہ/رویا, کرایہ/کرایا, بدلہ/بدلا, گلہ/گلا, میلہ/میلا (two words; condition 3);
مزہ/مزا, بندہ/بندا, دفعہ/دفعا, بیچارہ/بیچارا, صبا/صباء (below 100 reference words);
ڈرامہ/ڈراما, گھنٹہ/گھنٹا, دوپٹہ/دوپٹا (one form absent from the references and below
100 words; a family of loanwords was not pre-registered, so none is created now);
misspellings that occur only in outputs (ہوتہ, کرنہ, کرتہ, لگتہ, بلکل); and the
different words پہ/پر, اپ/آپ, ہے/ہیں, کی/کے, ہ/ھ, ی/ے, ئ/ی.

Not needed: the references contain no zero-width non-joiner, no Arabic-Indic or Persian
digits, no thousands commas, decimals or currency symbols, and the ی plus combining
hamza encoding occurs nowhere (the precomposed ئ is used throughout); apostrophes are
deleted on both sides already. Script differences (Devanagari or Roman Urdu for Urdu,
English written in Urdu script) are recognition errors and are not normalised.

## Tested so far

On an RTX 3060 (12 GB, Windows): setup, download, splits, audio conversion, long-clip
splitting with the earlier cut rule, a 40-step LoRA run of the turbo model with
validation, and the earlier transcription protocol for two Whisper models. On CPU
with `openai/whisper-tiny`: all weights and LoRA with resume, decoder-only LoRA,
the held-out split with replacement transcripts, Whisper transcription under the
current protocol, sanity checks and scoring. Not yet run on a GPU: the current
`split_long`, `transcribe` and `--preflight`; not run on any machine: the `mms`,
`seamless` and `omnilingual` backends.
