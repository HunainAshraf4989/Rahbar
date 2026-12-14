# Lead-acid battery: construction

This draft lesson has seven Urdu-English narration segments about the case,
terminals, cells, cell links, plates, and separators. Targets use frame 00 of
the `battery_lead_acid` exterior and cutaway views. Source excerpts, hashes,
cleaned passage mapping, and visual grounding limits are recorded in the
adjacent JSON files.

The assessment handoff contains four multiple-choice questions with answer
keys and explanations, plus two viva prompts with key points. It is content
only; assessment runtime integration is outside this handoff.

The transcript passages map to Course2 unit
`unit-f085bd65ba6273a7722e` in retrieval. This content records that mapping
without asserting a broader curriculum alignment. Procedures, safety
thresholds, rating claims, and servicing guidance are omitted.

## Prepare and publish

From the repository root, with provider settings configured centrally:

```sh
PYTHONPATH=app/server python tools/prepare_lecture.py --lesson battery-construction
PYTHONPATH=app/server python tools/publish_lesson.py .cache/lessons/battery-construction --course relay-demo --course-title "Auto Electrician" --title "Lead-acid battery: construction" --order 3
```

The second command validates without publishing; add `--apply` to sync media and
the catalog. Use `--env-file` on preparation for an existing central settings file
in a separate checkout. Assessment and provenance handoff files are copied into
the local bundle; the publisher uploads lesson sources, narration and infographic
media. Assessment content remains in the repository.
