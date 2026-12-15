-- Practice never produces a terminal assessment_results row or changes unit completion.
CREATE TABLE IF NOT EXISTS rahbar.practice_scores (
    attempt_id uuid PRIMARY KEY REFERENCES rahbar.assessment_attempts ON DELETE CASCADE,
    points integer NOT NULL CHECK (points >= 0),
    total integer NOT NULL CHECK (total > 0 AND points <= total),
    review jsonb NOT NULL CHECK (jsonb_typeof(review) = 'array'),
    recorded_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE rahbar.practice_scores ENABLE ROW LEVEL SECURITY;

INSERT INTO rahbar.assessment_versions(unit_version_id, kind, assessment_key, assessment_version)
SELECT u.unit_version_id, k.kind, u.unit_key || '-' || k.kind, 'practice-v1'
FROM rahbar.unit_versions u JOIN rahbar.course_releases r USING (release_id)
CROSS JOIN (VALUES ('quiz'), ('viva')) AS k(kind)
WHERE r.course_key='relay-demo' AND (r.content_version, u.unit_key) IN
    (('relay-demo-v1', 'relay'), ('fuse-introduction-v1', 'fuse'))
ON CONFLICT (unit_version_id, kind) DO NOTHING;
