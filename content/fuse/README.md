# Fuse: protection and operation

This lesson covers the protective purpose of a fuse, excessive-current heating,
the element opening the circuit, differing current capacities, and the distinction
between a fuse and a relay. The six Urdu-English narration segments refer to the
exterior and cutaway views of `fuse_blade_std`.

`lesson-source.json` retains the source excerpts and hashes. `provenance.json`
maps the authored segments to the cleaned retrieval passages and records the
curriculum mapping discrepancy. The model is an illustrative unrated blade fuse;
the lesson does not teach rating selection or repair procedures.

## Assessment handoff

`assessments.json` contains three MCQs with answer keys and explanations, plus
two spoken-viva prompts with expected key points and source references. Its
proposed practice pass criteria are all MCQs correct and all viva key points
covered.
Keep answer keys and viva rubrics server-side when integrating them.

## Prepare and publish

From the repository root, with provider settings configured centrally:

```sh
PYTHONPATH=app/server python tools/prepare_lecture.py --lesson fuse-introduction
PYTHONPATH=app/server python tools/publish_lesson.py .cache/lessons/fuse-introduction --course relay-demo --course-title "Auto Electrician" --title "Fuse: protection and operation" --order 2
```

Preparation calls the configured speech provider only for uncached narration.
Use `--env-file` to select an existing settings file when working in a separate
checkout. The second command validates without publishing; add `--apply` to
upload and publish an immutable version. See `tools/LESSONS.md` for the full
catalog workflow and bilingual title options. Assessment and provenance handoff
files are copied into the local bundle; the existing publisher uploads lesson
sources, narration and infographic media, not assessment content.
