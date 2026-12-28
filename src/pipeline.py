#!/usr/bin/env python3
"""TAOFEEQ QURAN: Roman Urdu script -> storyboard -> voice -> animated clips -> MP4."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import requests
from google import genai
from runwayml import RunwayML

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output"

MASTER_STYLE = (
    "Premium 2D animated Islamic cartoon-series look, never a slideshow. "
    "Rich emerald-green and restrained gold visual identity, clean hand-drawn outlines, "
    "cinematic lighting, detailed backgrounds, expressive movement and natural environmental motion. "
    "Ordinary supporting Muslim characters may wear modest kurta, jubba, waistcoat and imama. "
    "Never depict Allah, any Prophet, an angel, or their body, face or silhouette. "
    "For prophetic stories use symbolic scenery, objects, landscapes and environmental animation only. "
    "No text, subtitles, Arabic calligraphy, fake Quran pages, or logos inside generated footage."
)

EMOTION_TAGS = {
    "suspense": "[whispers]",
    "curious": "[curious]",
    "curiosity": "[curious]",
    "sad": "[sad]",
    "gham": "[sad]",
    "excited": "[excited]",
    "happy": "[happily]",
    "joy": "[happily]",
    "calm": "[calm]",
    "respectful": "[calm]",
    "serious": "[serious]",
    "emotional": "[sorrowful]",
    "hopeful": "[hopeful]",
}

STORYBOARD_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "language": {"type": "string"},
        "scenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "narration": {"type": "string"},
                    "emotion": {"type": "string"},
                    "delivery_direction": {"type": "string"},
                    "pause_after_seconds": {"type": "number"},
                    "visual_prompt": {"type": "string"},
                    "camera_direction": {"type": "string"},
                    "reference": {"type": "string"},
                },
                "required": [
                    "id", "narration", "emotion", "delivery_direction",
                    "pause_after_seconds", "visual_prompt", "camera_direction", "reference"
                ],
            },
        },
        "review_notes": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["title", "language", "scenes", "review_notes"],
}


def fail(message: str) -> None:
    raise RuntimeError(message)


def required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        fail(f"Missing GitHub Actions secret/environment variable: {name}")
    return value


def build_storyboard(script_text: str) -> dict[str, Any]:
    api_key = required_env("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    client = genai.Client(api_key=api_key)

    prompt = f"""
You are the storyboard director for TAOFEEQ QURAN, an Islamic educational video channel.
Convert the supplied Roman Urdu script into a production-ready animated storyboard.

Return only JSON matching the supplied schema.

Rules:
- Preserve the script's meaning. Do not add religious facts, quotations, rulings, hadith, or references.
- Never invent Surah names, ayat numbers, hadith numbers, or Arabic text.
- Copy a supplied reference into the scene it supports. If a claim has no reference, list it in review_notes.
- Never depict Allah, any Prophet, angels, or their body, face, or silhouette.
- For prophetic stories use symbolic environments, objects, landscapes and environmental animation only.
- Ordinary supporting Muslim characters may appear in modest Islamic clothing.
- The style is a moving 2D cartoon series, never static slides or slideshow zooms.
- Narration must remain Roman Urdu. Visual prompts must be English.
- Each scene should describe one coherent 5-second shot with visible action, camera direction and atmosphere.
- Keep narration concise per shot. Make as many scenes as needed.
- No generated Arabic calligraphy or readable Quran text in video footage.
- Do not depict any person as a Prophet, even in silhouette.

SCRIPT:
{script_text}
"""
    interaction = client.interactions.create(
        model=model,
        input=prompt,
        response_format={
            "type": "text",
            "mime_type": "application/json",
            "schema": STORYBOARD_SCHEMA,
        },
    )

    raw = getattr(interaction, "output_text", None)
    if not raw:
        fail("Gemini returned no storyboard text.")
    try:
        plan = json.loads(raw)
    except json.JSONDecodeError as exc:
        fail(f"Gemini returned invalid JSON: {exc}")

    scenes = plan.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        fail("Storyboard contains no scenes.")
    for index, scene in enumerate(scenes, start=1):
        for field in ("narration", "visual_prompt", "emotion"):
            if not str(scene.get(field, "")).strip():
                fail(f"Scene {index} is missing required field: {field}")
        scene.setdefault("id", f"scene_{index:02d}")
        scene.setdefault("delivery_direction", "Clear, natural and expressive Urdu narration.")
        scene.setdefault("pause_after_seconds", 0.4)
        scene.setdefault("camera_direction", "Smooth cinematic tracking and close-up.")
        scene.setdefault("reference", "")

    plan.setdefault("review_notes", [])
    return plan


def generate_voice(scene: dict[str, Any], destination: Path) -> None:
    api_key = required_env("ELEVENLABS_API_KEY")
    voice_id = required_env("ELEVENLABS_VOICE_ID")
    model_id = os.getenv("ELEVENLABS_MODEL_ID", "eleven_v3")

    emotion = str(scene.get("emotion", "calm")).lower()
    tag = EMOTION_TAGS.get(emotion, "[calm]")
    direction = str(scene.get("delivery_direction", "")).strip()
    # Natural-language audio tags guide acting; they are not spoken as dialogue.
    direction_tag = f"[{direction[:140]}]" if direction else "[clear, warm Urdu narration]"
    spoken_text = f"{direction_tag} {tag} {scene['narration']}"

    response = requests.post(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
        params={"output_format": "mp3_44100_128"},
        headers={"xi-api-key": api_key, "Content-Type": "application/json"},
        json={
            "text": spoken_text,
            "model_id": model_id,
            "language_code": "ur",
        },
        timeout=180,
    )
    if not response.ok:
        fail(f"ElevenLabs API error {response.status_code}: {response.text[:1000]}")
    destination.write_bytes(response.content)


def generate_clip(scene: dict[str, Any], destination: Path) -> None:
    os.environ["RUNWAYML_API_SECRET"] = required_env("RUNWAYML_API_SECRET")
    client = RunwayML()
    model = os.getenv("RUNWAY_MODEL", "seedance2_5")
    prompt = (
        f"{MASTER_STYLE}\n"
        f"SCENE ACTION: {scene['visual_prompt']}\n"
        f"CAMERA: {scene.get('camera_direction', '')}\n"
        f"MOOD: {scene.get('emotion', 'calm')}\n"
        "Use continuous meaningful motion for the whole shot. No title cards, no static image, no slideshow."
    )

    task = client.text_to_video.create(
        model=model,
        prompt_text=prompt[:1000],
        ratio=os.getenv("RUNWAY_RATIO", "720:1280"),
        duration=5,
    ).wait_for_task_output()

    outputs = getattr(task, "output", None)
    if not outputs:
        fail(f"Runway completed without an output URL for {scene['id']}.")
    video_url = outputs[0] if isinstance(outputs, list) else outputs
    if not isinstance(video_url, str) or not video_url.startswith("https://"):
        fail(f"Unexpected Runway output for {scene['id']}.")

    download = requests.get(video_url, timeout=240)
    if not download.ok:
        fail(f"Could not download Runway clip: HTTP {download.status_code}")
    destination.write_bytes(download.content)


def run_checked(command: list[str]) -> None:
    try:
        subprocess.run(command, check=True, cwd=ROOT)
    except FileNotFoundError:
        fail(f"Required program not found: {command[0]}. Install FFmpeg and FFprobe.")
    except subprocess.CalledProcessError as exc:
        fail(f"Command failed with exit code {exc.returncode}: {' '.join(command[:5])}")


def media_duration(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        check=True, capture_output=True, text=True,
    )
    return max(0.1, float(result.stdout.strip()))


def srt_time(seconds: float) -> str:
    total_ms = int(round(seconds * 1000))
    hours, total_ms = divmod(total_ms, 3_600_000)
    minutes, total_ms = divmod(total_ms, 60_000)
    secs, ms = divmod(total_ms, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def caption_chunks(text: str, max_chars: int = 42) -> list[str]:
    words = re.sub(r"\s+", " ", text.strip()).split()
    chunks: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > max_chars:
            chunks.append(current)
            current = word
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks or [text.strip()]


def write_subtitles(
    plan: dict[str, Any],
    scene_durations: list[float],
    speech_durations: list[float],
    path: Path,
) -> None:
    entries: list[str] = []
    cursor = 0.0
    sequence = 1
    for scene, scene_duration, speech_duration in zip(
        plan["scenes"], scene_durations, speech_durations
    ):
        chunks = caption_chunks(scene["narration"])
        weights = [max(1, len(chunk.split())) for chunk in chunks]
        total_weight = sum(weights)
        local = 0.0
        for chunk, weight in zip(chunks, weights):
            span = speech_duration * weight / total_weight
            start = cursor + local
            end = cursor + min(speech_duration, local + span)
            entries.append(
                f"{sequence}\n{srt_time(start)} --> {srt_time(end)}\n{chunk}\n"
            )
            sequence += 1
            local += span
        cursor += scene_duration
    path.write_text("\n".join(entries), encoding="utf-8")


def write_reference_subtitles(
    plan: dict[str, Any], scene_durations: list[float], path: Path
) -> None:
    entries: list[str] = []
    cursor = 0.0
    sequence = 1
    for scene, duration in zip(plan["scenes"], scene_durations):
        reference = str(scene.get("reference", "")).strip()
        if reference:
            start = cursor + max(0.0, duration - 2.5)
            end = cursor + duration
            entries.append(
                f"{sequence}\n{srt_time(start)} --> {srt_time(end)}\n{reference}\n"
            )
            sequence += 1
        cursor += duration
    path.write_text("\n".join(entries), encoding="utf-8")


def make_scene_video(
    clip: Path, audio: Path, target: Path, pause_after_seconds: float
) -> tuple[float, float]:
    speech_duration = media_duration(audio)
    pause = min(4.0, max(0.0, float(pause_after_seconds)))
    run_checked([
        "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(clip), "-i", str(audio),
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30",
        "-af", f"apad=pad_dur={pause:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "160k", "-shortest", str(target),
    ])
    return media_duration(target), speech_duration


def assemble_video(
    scene_files: list[Path],
    plan: dict[str, Any],
    durations: list[float],
    speech_durations: list[float],
) -> Path:
    concat_file = OUTPUT / "concat.txt"
    concat_file.write_text(
        "".join(f"file '{path.resolve().as_posix()}'\n" for path in scene_files),
        encoding="utf-8",
    )

    joined = OUTPUT / "joined.mp4"
    run_checked([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c", "copy", str(joined),
    ])

    subtitles = OUTPUT / "captions.srt"
    references = OUTPUT / "references.srt"
    write_subtitles(plan, durations, speech_durations, subtitles)
    write_reference_subtitles(plan, durations, references)
    final = OUTPUT / "taofeeq-quran.mp4"

    filters = (
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,fps=30,"
        "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:"
        "text='TAOFEEQ QURAN':x=34:y=32:fontsize=30:fontcolor=0xE7C56C:"
        "box=1:boxcolor=0x10392F@0.65:boxborderw=10,"
        f"subtitles={references.as_posix()}:"
        "force_style='FontName=DejaVu Sans,FontSize=12,Outline=2,Shadow=1,Alignment=8,MarginV=70',"
        f"subtitles={subtitles.as_posix()}:"
        "force_style='FontName=DejaVu Sans,FontSize=18,Outline=2,Shadow=1,MarginV=70'"
    )
    run_checked([
        "ffmpeg", "-y", "-i", str(joined), "-vf", filters,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(final),
    ])
    return final


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a TAOFEEQ QURAN animated episode.")
    parser.add_argument("--script", default="scripts/episode.txt")
    parser.add_argument("--max-scenes", type=int, default=2, help="2 for test; 0 for all scenes")
    parser.add_argument("--plan-only", action="store_true", help="Generate storyboard only")
    parser.add_argument("--render", action="store_true", help="Generate voice, clips and final MP4")
    args = parser.parse_args()

    if args.plan_only and args.render:
        fail("Choose either --plan-only or --render, not both.")

    script_path = (ROOT / args.script).resolve()
    if not script_path.is_file() or ROOT not in script_path.parents:
        fail(f"Script file does not exist inside the repository: {args.script}")
    script_text = script_path.read_text(encoding="utf-8").strip()
    if len(script_text) < 80:
        fail("The script is too short. Add narration and references first.")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    print("Step 1: Generate storyboard with Gemini...")
    plan = build_storyboard(script_text)
    if args.max_scenes > 0:
        plan["scenes"] = plan["scenes"][:args.max_scenes]

    storyboard_path = OUTPUT / "storyboard.json"
    storyboard_path.write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUTPUT / "review-notes.txt").write_text(
        "\n".join(f"- {note}" for note in plan.get("review_notes", []))
        or "No model notes. Human verification is still required.",
        encoding="utf-8",
    )
    print(f"Storyboard saved with {len(plan['scenes'])} scene(s).")

    if args.plan_only or not args.render:
        print("Planning complete. Review output/storyboard.json before paid rendering.")
        return 0

    required_env("ELEVENLABS_API_KEY")
    required_env("ELEVENLABS_VOICE_ID")
    required_env("RUNWAYML_API_SECRET")

    rendered_files: list[Path] = []
    durations: list[float] = []
    speech_durations: list[float] = []
    total = len(plan["scenes"])

    for number, scene in enumerate(plan["scenes"], start=1):
        print(f"Step 2: Urdu voice for scene {number}/{total}...")
        voice_path = OUTPUT / f"{scene['id']}.mp3"
        generate_voice(scene, voice_path)

        print(f"Step 3: Animated clip for scene {number}/{total}...")
        clip_path = OUTPUT / f"{scene['id']}-clip.mp4"
        generate_clip(scene, clip_path)

        scene_video = OUTPUT / f"{scene['id']}-rendered.mp4"
        duration, speech_duration = make_scene_video(
            clip_path, voice_path, scene_video, scene.get("pause_after_seconds", 0.4)
        )
        rendered_files.append(scene_video)
        durations.append(duration)
        speech_durations.append(speech_duration)

    print("Step 4: Assemble vertical MP4...")
    final = assemble_video(rendered_files, plan, durations, speech_durations)
    print(f"SUCCESS: {final}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
