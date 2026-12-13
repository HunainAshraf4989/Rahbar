# Publishing a lesson

Run `migrations/004_lesson_catalog.sql` once after the base PostgreSQL schema.
Use the existing private `rahbar-content` bucket, Supabase settings and a
configured course index (`RAHBAR_TUTOR_MODE=course`). The local relay demo
remains available without a course index.

## Prepare one directory per lesson

- `lesson.json` follows the Python `PreparedLesson` contract. Use a unique
  lesson version for changed content. Every sentence needs an ID, its narration
  and a valid visual target when a part should be highlighted.
- `audio/<bake_hash>.wav` contains the prepared mono 24 kHz PCM16 narration
  for each sentence. The publisher writes checksum sidecars into the bundle.
- `asset.json` follows `AssetManifest`. The first view is the card preview.
  Put the referenced PNG, JPG or WebP images and SVG overlays under `assets/`.
  Use plain filenames with letters, digits, underscores, dots or hyphens.
  The SVG viewBox must match the image dimensions. Use part IDs for SVG shapes.
  For rotation, supply views with the same view ID and distinct frame IDs in
  angular order. A single image needs no rotation controls.
- `lesson-source.json` contains `source_file_sha256` and an `entries` array.
  Each entry has a `source.topic` matching the indexed source. Import new
  teaching material into the retrieval index separately. Publishing media
  does not generate embeddings or change the knowledge base.

From the repository root, validate the bundle first. This command writes nothing.

```powershell
$env:PYTHONPATH = "app/server"
python tools/publish_lesson.py ".cache/motor" --course auto --course-title "Auto Electrician" --title "Starter motor" --order 2
```

Add `--apply` to upload, verify and publish. Optional fields include
`--description`, `--course-title-ur`, `--title-ur` and `--description-ur`.
The publisher uses the course key, content version and unit ID to find the
parent records. Lessons in one unit can use different manifests. A failed
database transaction leaves no partial catalogue entry. Verified storage
objects may remain for a retry.

To publish manually, insert the version and its ordered segments, then add
the matching `rahbar.lesson_publications` row in the same transaction. Supply
the private manifest reference and its binary SHA-256, or omit both to use
the course release bundle. Only published rows with segments appear.
Set `published=false` to hide a version. Publish a new version instead of
replacing files under an existing ID. Hide older versions when appropriate.

My Courses refreshes on entry, on return to a visible tab and every 15 seconds
while visible. Open two lessons and switch back to verify the independent
positions. Browser session storage holds the session IDs. This is not
cross-device account progress. Quiz and viva content are separate.
