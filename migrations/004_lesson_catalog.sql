-- One row per published lesson bundle. Course releases remain the default bundle.
CREATE TABLE IF NOT EXISTS rahbar.lesson_publications (
    lesson_version_id uuid PRIMARY KEY REFERENCES rahbar.lesson_versions ON DELETE CASCADE,
    course_title text NOT NULL CHECK (btrim(course_title) <> ''),
    title text NOT NULL CHECK (btrim(title) <> ''),
    description text NOT NULL DEFAULT '',
    course_title_ur text,
    title_ur text,
    description_ur text,
    display_order integer NOT NULL DEFAULT 0,
    published boolean NOT NULL DEFAULT true,
    manifest_ref text,
    manifest_sha256 bytea,
    CHECK ((manifest_ref IS NULL) = (manifest_sha256 IS NULL)),
    CHECK (octet_length(manifest_sha256) = 32)
);

-- The service role connects directly through PostgreSQL.
ALTER TABLE rahbar.lesson_publications ENABLE ROW LEVEL SECURITY;

INSERT INTO rahbar.lesson_publications
    (lesson_version_id,course_title,title,description,course_title_ur,title_ur,description_ur)
SELECT l.lesson_version_id,'Auto Electrician','Relay: purpose and operation',
       'Explore the parts of a relay and follow how it switches a circuit.',
       'آٹو الیکٹریشن','ریلے کا مقصد اور طریقۂ کار',
       'ریلے کے پرزے دیکھیں اور سمجھیں کہ یہ سرکٹ کو کیسے آن اور آف کرتا ہے۔'
FROM rahbar.lesson_versions l JOIN rahbar.unit_versions u USING (unit_version_id)
JOIN rahbar.course_releases r USING (release_id)
WHERE r.course_key='relay-demo' AND r.content_version='relay-demo-v1'
  AND l.lesson_key='relay-demo' AND u.unit_key='relay'
ON CONFLICT (lesson_version_id) DO NOTHING;
