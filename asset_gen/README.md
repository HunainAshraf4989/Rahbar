# Rahbar component infographics

The reference remains `demo/infographic/build_demo.py` and the existing
ray-traced `out/relay_4pin_*` images. New component packages use the same principle:
a modeled solid, exterior/cutaway views, and a registered per-frame SVG overlay.
The existing relay and legacy flat assets are retained unchanged.

## Production sequence

Finish one component before starting the next:

1. Inspect real component photographs and manufacturer drawings. Record URLs,
   document revision, what each source establishes, and modeling limitations.
2. Model the named parts; preserve existing part IDs where applicable.
3. Render an initial exterior/cutaway pair and visually compare with references.
4. Correct the model before producing the rotation frames.
5. Verify every overlay against its saved ID buffer, then independently paint
   every overlay in Chrome and compare every pixel. Check clipping and visibility.
6. Inspect the contact sheets and the highlighted bilingual browser preview.
7. Record visual review separately from subject-matter/lesson publication review.

## Complete one checklist item

Use [the shared checklist](../docs/INFOGRAPHIC_LESSON_CHECKLIST.md) for every item:

1. Create and verify its infographic using the production sequence above.
2. Prepare the sourced Urdu-English lesson, narration and exact visual targets.
3. Author its MCQs, answer keys, explanations, viva prompts and expected key points.
4. Publish the validated lesson and infographic media to the configured database
   catalog and private storage using [the publishing workflow](../tools/LESSONS.md).
   Confirm the application loads that publication, its views and its narration.
5. Only after the database sync and lesson/media checks succeed, commit the item,
   update the checklist to mark content production done, and push the changes with
   a PR.
6. Start the next checklist item only after this sequence is complete.

Local files or successful rendering alone do not qualify an item as done. The
current publisher syncs lesson sources, audio and infographic media; assessment
content is retained in the repository.

## Commands

Use the project's configured Python environment. The component renderer uses no
paid API or image-generation model.

```sh
python asset_gen/render_component.py fuse_blade_std --width 640 --ss 1
python asset_gen/render_component.py fuse_blade_std --frames 24 --width 640 --ss 2
python asset_gen/verify_component_browser.py fuse_blade_std
```

## Package format

Each `out/components/<asset_id>/` contains:

- `manifest.json`: variant, sources, bilingual parts, view/frame visibility,
  dimensions and file checksums.
- Per-frame PNG, lossless SVG and indexed `ids.png`; palette index zero means
  background and the frame's `id_palette` defines the remaining values.
- Contact sheets, `preview.html`, generator validation, browser validation and
  the checked browser screenshot.

New SVGs use one **path** per part. Pixel-edge runs preserve holes and disconnected
visible regions that the legacy single-contour polygon tracer could omit. An
integration that parses only `polygon`/`rect` must add SVG `path` support before
using these packages. Native SVG rendering and the included inspection preview
already support them. No application integration is claimed by asset generation.

The preview is an offline review artifact, not a replacement learner application.
It uses the frame's actual visible parts and disables hidden-part selection.
Downloaded third-party reference images remain in ignored `.cache`; source URLs
and document revisions travel with the authored models.

## Coverage and release status

A component may support only one part of a multi-concept topic.
Producing a fuse, for example, does not finish a lesson about fuses, switches,
diodes and transistors. Rendering and browser checks do not establish trade
review, approved safety procedures, lesson readiness or full-course completion.
