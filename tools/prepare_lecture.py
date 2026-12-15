"""Bake and assemble publisher-ready lesson bundles."""

import argparse
import asyncio
import shutil
from pathlib import Path

import httpx
from rahbar.config import load_settings
from rahbar.contracts.ports import TurnContext
from rahbar.engine.bake import bake_lesson
from rahbar.engine.lesson import (
    asset_file_map,
    lesson_asset_id,
    lesson_directory,
    load_asset,
    load_lesson,
)
from rahbar.engine.runtime import ProviderError
from rahbar.providers.elevenlabs import ElevenLabs


def assemble_bundle(root: Path, folder: Path, lesson_key: str, lesson, asset,
                    audio_directory: Path | None = None) -> None:
    """Write publisher inputs, source handoffs and all referenced asset frames."""
    folder.mkdir(parents=True, exist_ok=True)
    assets = folder / "assets"
    assets.mkdir(exist_ok=True)
    (folder / "lesson.json").write_text(lesson.model_dump_json(indent=2), encoding="utf-8")
    (folder / "asset.json").write_text(asset.model_dump_json(indent=2), encoding="utf-8")
    source_path = {
        "relay-demo": root / "content/relay/lesson-source.json",
        "fuse-introduction": root / "content/fuse/lesson-source.json",
        "battery-construction": root / "content/battery/lesson-source.json",
    }[lesson_key]
    shutil.copyfile(source_path, folder / "lesson-source.json")
    for name in ("provenance.json", "assessments.json"):
        optional = source_path.parent / name
        if optional.is_file():
            shutil.copyfile(optional, folder / name)
    for relative, source in asset_file_map(root, asset.asset_id).items():
        shutil.copyfile(source, assets / Path(relative).name)
    if audio_directory is not None:
        audio = folder / "audio"
        audio.mkdir(exist_ok=True)
        for sentence in lesson.sentences:
            if sentence.audio is None:
                raise ValueError("Prepared lesson has missing narration")
            name = sentence.audio.bake_hash + ".wav"
            shutil.copyfile(audio_directory / name, audio / name)


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lesson", choices=("relay-demo", "fuse-introduction", "battery-construction"),
                        default="relay-demo")
    parser.add_argument("--env-file", type=Path, default=Path(".env"),
                        help="provider settings file; environment variables override it")
    parser.add_argument("--output", type=Path,
                        help="override the default publisher bundle directory")
    args = parser.parse_args()
    settings = load_settings(args.env_file)
    root = Path.cwd()
    lesson = load_lesson(args.lesson, root)
    asset_id = lesson_asset_id(args.lesson)
    asset = load_asset(asset_id, root)
    directory = args.output or lesson_directory(root, args.lesson)
    audio_cache = directory if args.lesson == "relay-demo" else root / ".cache/lesson-audio" / args.lesson
    async with httpx.AsyncClient() as client:
        baked = await bake_lesson(lesson, ElevenLabs(settings, client), settings,
                                  audio_cache,
                                  TurnContext("bake", "bake", 0, "bake", asyncio.Event()))
    assemble_bundle(root, directory, args.lesson, baked, asset, audio_cache)
    if args.lesson == "relay-demo":
        # Preserve the local relay gateway's existing flat-audio layout.
        for sentence in baked.sentences:
            name = sentence.audio.bake_hash + ".wav"
            if audio_cache / name != directory / name:
                shutil.copyfile(audio_cache / name, directory / name)
                shutil.copyfile(audio_cache / (sentence.audio.bake_hash + ".sha256"),
                                directory / (sentence.audio.bake_hash + ".sha256"))
    print(f"Saved {len(baked.sentences)} {args.lesson} clips and bundle to {directory}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except ProviderError as exc:
        raise SystemExit(exc.failure.model_dump_json()) from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
