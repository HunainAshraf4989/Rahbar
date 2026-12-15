INSERT INTO rahbar.assessment_versions(unit_version_id, kind, assessment_key, assessment_version)
SELECT u.unit_version_id, k.kind, u.unit_key || '-' || k.kind, 'practice-v1'
FROM rahbar.unit_versions u JOIN rahbar.course_releases r USING (release_id)
JOIN rahbar.lesson_versions l USING (unit_version_id)
CROSS JOIN (VALUES ('quiz'), ('viva')) AS k(kind)
WHERE r.course_key = 'relay-demo' AND r.content_version = 'battery-construction-v1'
  AND u.unit_key = 'battery' AND l.lesson_key = 'battery-construction'
ON CONFLICT (unit_version_id, kind) DO NOTHING;
