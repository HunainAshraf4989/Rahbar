"""Validate a prepared lesson locally. --apply uploads and publishes one immutable version."""
import argparse
import json
import re
from contextlib import closing
from pathlib import Path

import httpx
import psycopg2
from import_supabase import BUCKET, digest, json_bytes, upload
from rahbar.config import load_supabase_settings
from rahbar.contracts.models import AssetManifest, PreparedLesson
from rahbar.engine.bake import cached_pcm


def package(folder, course):
    files = {name: (folder / name).read_bytes()
             for name in ("lesson.json", "asset.json", "lesson-source.json")}
    lesson = PreparedLesson.model_validate_json(files["lesson.json"])
    asset = AssetManifest.model_validate_json(files["asset.json"])
    source = json.loads(files["lesson-source.json"])
    if not (source["entries"] and all(e["source"]["topic"].strip() for e in source["entries"])
            and re.fullmatch("[a-f0-9]{64}", source["source_file_sha256"])):
        raise ValueError("Missing source topics or SHA-256")
    if len({s.sentence_id for s in lesson.sentences}) != len(lesson.sentences):
        raise ValueError("Duplicate segment")
    for sentence in lesson.sentences:
        if sentence.visual_target and not asset.permits(sentence.visual_target):
            raise ValueError("Invalid visual target")
        audio = sentence.audio
        if not audio or not re.fullmatch("[a-f0-9]{64}", audio.bake_hash):
            raise ValueError("Missing narration")
        name = "audio/" + audio.bake_hash
        path = folder / (name + ".wav")
        cached_pcm(path)
        files[name + ".wav"] = path.read_bytes()
        files[name + ".sha256"] = digest(files[name + ".wav"]).encode()
    for view in asset.views:
        for url, pattern in [(view.image, "png|jpg|jpeg|webp"), (view.overlay, "svg")]:
            name = Path(url).name
            if not re.fullmatch(r"[A-Za-z0-9_.-]+[.](" + pattern + ")", name):
                raise ValueError("Invalid image or overlay name")
            files["assets/" + name] = (folder / "assets" / name).read_bytes()
    files["manifest.json"] = json_bytes(dict(course_key=course, content_version=lesson.content_version,
        lesson_version=lesson.lesson_version, files={
            k: dict(sha256=digest(v), bytes=len(v)) for k, v in files.items()}))
    return lesson, files


def publish(db, args, lesson, prefix, checksum):
    ref = f"supabase://{BUCKET}/{prefix}/manifest.json"
    sha = bytes.fromhex(checksum)
    with db, db.cursor() as cur:
        cur.execute("SET LOCAL search_path = rahbar, public")
        release = (args.course, lesson.content_version)
        cur.execute("INSERT INTO course_releases(course_key,content_version,manifest_ref,manifest_sha256) "
                    "VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", (*release, ref, sha))
        cur.execute("SELECT release_id FROM course_releases WHERE course_key=%s AND content_version=%s "
                    "FOR UPDATE", release)
        unit = (cur.fetchone()[0], lesson.unit_id)
        cur.execute("INSERT INTO unit_versions(release_id,unit_key) VALUES (%s,%s) ON CONFLICT DO NOTHING", unit)
        cur.execute("SELECT unit_version_id FROM unit_versions WHERE release_id=%s AND unit_key=%s", unit)
        unit_id = cur.fetchone()[0]
        cur.execute("INSERT INTO lesson_versions(unit_version_id,lesson_key,lesson_version) "
                    "VALUES (%s,%s,%s) RETURNING lesson_version_id",
                    (unit_id, lesson.lesson_id, lesson.lesson_version))
        version = cur.fetchone()[0]
        cur.executemany("INSERT INTO lesson_segments(lesson_version_id,segment_key,position) "
                        "VALUES (%s,%s,%s)", [(version, s.sentence_id, i)
                                              for i, s in enumerate(lesson.sentences, 1)])
        cur.execute("INSERT INTO lesson_publications(lesson_version_id,course_title,title,description,"
                    "course_title_ur,title_ur,description_ur,display_order,manifest_ref,manifest_sha256) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (version, args.course_title, args.title, args.description, args.course_title_ur,
                     args.title_ur, args.description_ur, args.order, ref, sha))
        return version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    for flag in ("course", "course-title", "title"):
        parser.add_argument("--" + flag, required=True)
    parser.add_argument("--description", default="")
    for flag in ("course-title-ur", "title-ur", "description-ur"):
        parser.add_argument("--" + flag)
    parser.add_argument("--order", type=int, default=0)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    lesson, files = package(args.folder, args.course)
    print(f"Validated {len(lesson.sentences)} segments and {len(files)} files")
    if not args.apply:
        return
    settings = load_supabase_settings(Path.cwd())
    if not settings.url.startswith("https://") or not settings.secret_key or not settings.database_url:
        raise ValueError("Missing Supabase configuration")
    headers = {"apikey": settings.secret_key}
    if settings.secret_key.startswith("eyJ"):
        headers["Authorization"] = "Bearer " + settings.secret_key
    checksum = digest(files["manifest.json"])
    prefix = "lessons/" + checksum
    with httpx.Client(base_url=settings.url.rstrip("/") + "/storage/v1/", headers=headers,
                      timeout=60, follow_redirects=False) as client:
        bucket = client.get("bucket/" + BUCKET)
        if not bucket.is_success or bucket.json().get("public") is not False:
            raise ValueError("Expected a private content bucket")
        for name, data in files.items():
            upload(client, prefix + "/" + name, data)
    with closing(psycopg2.connect(settings.database_url, sslmode="require", connect_timeout=10)) as db:
        print("Published", publish(db, args, lesson, prefix, checksum))


if __name__ == "__main__":
    try:
        main()
    except psycopg2.errors.UniqueViolation:
        raise SystemExit("This version already exists. Use a new lesson version.") from None
    except (psycopg2.Error, httpx.HTTPError):
        raise SystemExit("Storage or database operation failed. Check the deployment settings.") from None
