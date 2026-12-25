"""Compare configured Urdu transcription with automatic language detection.

Reads audio/reference pairs from data/benchmark/: each audio file must have a
sibling .txt file with the same stem and a human-reviewed reference transcript.
Uses the application's own audio preprocessing, transcription engine, and
WER/CER functions. No audio or transcript text is written to the report.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import Settings
from app.core.errors import ProcessingError
from app.services.audio_service import AudioService
from app.services.evaluation_service import calculate_cer, calculate_wer
from app.services.transcription_service import normalize_text, order_segments
from app.transcription.faster_whisper_engine import FasterWhisperEngine

AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".mov", ".webm", ".ogg", ".flac", ".aac"}
LANGUAGES = ("ur", "auto")


def normalize_scoring_text(text: str) -> str:
    """Remove punctuation (including Urdu punctuation) and lowercase Latin text."""
    without_punctuation = "".join(
        character
        for character in text
        if not unicodedata.category(character).startswith("P")
    )
    return normalize_text(without_punctuation.lower())


def redact_filenames(message: str, clip: dict) -> str:
    """Replace clip filenames in a message with the clip ID."""
    for name in sorted(clip["filenames"], key=len, reverse=True):
        if name:
            message = message.replace(name, clip["id"])
    return message


def discover_pairs(directory: Path) -> list[tuple[Path, Path]]:
    if not directory.is_dir():
        return []
    pairs: list[tuple[Path, Path]] = []
    for audio_path in sorted(directory.iterdir()):
        if not audio_path.is_file() or audio_path.suffix.lower() not in AUDIO_EXTENSIONS:
            continue
        reference_path = audio_path.with_suffix(".txt")
        if reference_path.is_file():
            pairs.append((audio_path, reference_path))
        else:
            print(f"Skipping {audio_path.name}: missing reference {reference_path.name}")
    return pairs


def read_reference(path: Path) -> str:
    return normalize_text(path.read_text(encoding="utf-8-sig"))


def prepare_clips(
    pairs: list[tuple[Path, Path]],
    audio: AudioService,
    temp_dir: Path,
) -> list[dict]:
    clips: list[dict] = []
    for index, (audio_path, reference_path) in enumerate(pairs):
        reference = read_reference(reference_path)
        clip_id = f"clip-{index + 1:03d}"
        normalized = temp_dir / f"{clip_id}.wav"
        clip = {
            "id": clip_id,
            "filenames": sorted({audio_path.name, reference_path.name, normalized.name}),
            "reference": reference,
            "audio_path": normalized,
            "duration": None,
            "speech": False,
            "speech_seconds": 0.0,
            "prepare_error": None,
        }
        try:
            audio.probe_media(audio_path)
            audio.normalize_audio(audio_path, normalized)
            clip["duration"] = audio.get_duration(normalized)
            speech, speech_seconds = audio.detect_speech(normalized)
            clip["speech"] = bool(speech)
            clip["speech_seconds"] = float(speech_seconds)
        except ProcessingError as error:
            clip["prepare_error"] = redact_filenames(str(error), clip)
        clips.append(clip)
    return clips


def run_language(language: str, model: str, clips: list[dict]) -> dict:
    settings = Settings(whisper_model=model, whisper_language=language)
    engine = FasterWhisperEngine(settings)
    engine.load()
    results = []
    total_words = 0
    total_word_errors = 0.0
    total_chars = 0
    total_char_errors = 0.0
    total_duration = 0.0
    total_transcription_seconds = 0.0

    for clip in clips:
        reference = clip["reference"]
        reference_words = len(normalize_text(reference).split())
        reference_chars = len(normalize_text(reference))
        hypothesis = ""
        elapsed = 0.0
        error = redact_filenames(clip["prepare_error"], clip) if clip["prepare_error"] else None
        segments = 0
        detected_language = None

        if error is None and not clip["speech"]:
            error = "No speech was detected by the Silero preflight."
        elif error is None:
            started = perf_counter()
            try:
                result = engine.transcribe(clip["audio_path"])
                ordered = order_segments(result.segments, clip["duration"])
                hypothesis = " ".join(segment.text for segment in ordered)
                segments = len(ordered)
                detected_language = result.language
            except ProcessingError as transcription_error:
                error = redact_filenames(str(transcription_error), clip)
            finally:
                elapsed = perf_counter() - started

        duration = clip["duration"]
        if duration is not None:
            total_duration += duration
        total_transcription_seconds += elapsed

        if error is None:
            normalized_reference = normalize_scoring_text(reference)
            normalized_hypothesis = normalize_scoring_text(hypothesis)
            raw_wer = calculate_wer(reference, hypothesis)
            raw_cer = calculate_cer(reference, hypothesis)
            normalized_wer = calculate_wer(normalized_reference, normalized_hypothesis)
            normalized_cer = calculate_cer(normalized_reference, normalized_hypothesis)
            normalized_words = len(normalized_reference.split())
            normalized_chars = len(normalized_reference)
            word_errors = raw_wer * reference_words
            char_errors = raw_cer * reference_chars
            normalized_word_errors = normalized_wer * normalized_words
            normalized_char_errors = normalized_cer * normalized_chars

            total_words += reference_words
            total_word_errors += word_errors
            total_chars += reference_chars
            total_char_errors += char_errors
        else:
            raw_wer = raw_cer = normalized_wer = normalized_cer = None
            normalized_words = normalized_chars = 0
            normalized_word_errors = normalized_char_errors = 0.0

        results.append({
            "id": clip["id"],
            "duration": duration,
            "speech": clip["speech"],
            "scored": error is None,
            "wer": raw_wer,
            "cer": raw_cer,
            "wer_normalized": normalized_wer,
            "cer_normalized": normalized_cer,
            "normalized_words": normalized_words,
            "normalized_word_errors": normalized_word_errors,
            "normalized_chars": normalized_chars,
            "normalized_char_errors": normalized_char_errors,
            "segments": segments,
            "runtime": elapsed,
            "rtf": elapsed / duration if duration else None,
            "detected_language": detected_language,
            "error": error,
        })

    overall_wer = total_word_errors / total_words if total_words else None
    overall_cer = total_char_errors / total_chars if total_chars else None
    total_normalized_words = sum(clip["normalized_words"] for clip in results)
    total_normalized_chars = sum(clip["normalized_chars"] for clip in results)
    total_normalized_word_errors = sum(clip["normalized_word_errors"] for clip in results)
    total_normalized_char_errors = sum(clip["normalized_char_errors"] for clip in results)
    overall_wer_normalized = (
        total_normalized_word_errors / total_normalized_words
        if total_normalized_words
        else None
    )
    overall_cer_normalized = (
        total_normalized_char_errors / total_normalized_chars
        if total_normalized_chars
        else None
    )
    overall_rtf = total_transcription_seconds / total_duration if total_duration else None
    failed = [clip for clip in results if clip["error"]]
    device = engine.device
    compute_type = engine.compute_type
    return {
        "language": language,
        "model": settings.whisper_model,
        "device": device,
        "compute_type": compute_type,
        "settings": settings,
        "clips": results,
        "clip_count": len(results),
        "scored_clip_count": len(results) - len(failed),
        "failed_clip_count": len(failed),
        "failed_clips": [{"id": clip["id"], "error": clip["error"]} for clip in failed],
        "total_duration": total_duration,
        "reference_words": total_words,
        "word_errors": total_word_errors,
        "wer": overall_wer,
        "wer_normalized": overall_wer_normalized,
        "reference_chars": total_chars,
        "char_errors": total_char_errors,
        "cer": overall_cer,
        "cer_normalized": overall_cer_normalized,
        "normalized_reference_words": total_normalized_words,
        "normalized_reference_chars": total_normalized_chars,
        "transcription_seconds": total_transcription_seconds,
        "rtf": overall_rtf,
    }


def percent(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.2f}%"


def seconds(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def failure_patterns(runs: dict[str, dict]) -> list[str]:
    ur = runs["ur"]
    auto = runs["auto"]
    statements: list[str] = []

    if ur["wer"] is not None and auto["wer"] is not None:
        if ur["wer"] < auto["wer"]:
            statements.append(
                f"Configured `ur` had lower overall WER than `auto` ({percent(ur['wer'])} vs {percent(auto['wer'])})."
            )
        elif auto["wer"] < ur["wer"]:
            statements.append(
                f"Automatic detection had lower overall WER than configured `ur` ({percent(auto['wer'])} vs {percent(ur['wer'])})."
            )
        else:
            statements.append("Both language settings had the same overall WER.")

    ur_wins = auto_wins = ties = 0
    for ur_clip, auto_clip in zip(ur["clips"], auto["clips"]):
        if ur_clip["wer"] is None or auto_clip["wer"] is None:
            continue
        if ur_clip["wer"] < auto_clip["wer"]:
            ur_wins += 1
        elif auto_clip["wer"] < ur_clip["wer"]:
            auto_wins += 1
        else:
            ties += 1
    statements.append(f"Per clip WER: configured `ur` was lower on {ur_wins}, automatic on {auto_wins}, equal on {ties}.")

    for language, run in runs.items():
        high_error = [
            clip["id"]
            for clip in run["clips"]
            if clip["wer"] is not None and clip["wer"] >= 0.5
        ]
        if high_error:
            statements.append(
                f"Clips with WER at or above 50% using `{language}`: {', '.join(high_error)}."
            )
        errored = [f"{clip['id']} ({clip['error']})" for clip in run["clips"] if clip["error"]]
        if errored:
            statements.append(f"Processing problems using `{language}`: {'; '.join(errored)}.")

    silent = [clip["id"] for clip in ur["clips"] if not clip["speech"]]
    if silent:
        statements.append(f"Clips with no detected speech: {', '.join(silent)}.")
    if not statements:
        statements.append("No failure pattern was derived from this run.")
    return statements


def build_report(runs: dict[str, dict], clips: list[dict], command: str) -> str:
    ur = runs["ur"]
    auto = runs["auto"]
    settings = ur["settings"]
    lines = [
        "# Mixed Urdu-English benchmark",
        "",
        f"Generated on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} by `scripts/benchmark.py`.",
        "No audio or transcripts are published here.",
        "",
        "## Settings",
        "",
        "| Setting | Value |",
        "| --- | --- |",
        f"| Model | `{ur['model']}` |",
        f"| Languages compared | `ur`, `auto` |",
        f"| Actual device | `{ur['device']}` |",
        f"| Actual compute type | `{ur['compute_type']}` |",
        f"| Requested device | `{settings.whisper_device}` |",
        f"| Requested compute type | `{settings.whisper_compute_type}` |",
        f"| Beam size | {settings.whisper_beam_size} |",
        f"| CPU threads | {settings.whisper_cpu_threads} |",
        f"| ASR VAD filter | {str(settings.enable_vad).lower()} |",
        f"| VAD threshold | {settings.vad_threshold} |",
        f"| VAD minimum speech (ms) | {settings.vad_min_speech_ms} |",
        f"| Clip count | {ur['clip_count']} |",
        f"| Scored clips | `ur` {ur['scored_clip_count']}, `auto` {auto['scored_clip_count']} |",
        f"| Excluded clips | `ur` {ur['failed_clip_count']}, `auto` {auto['failed_clip_count']} |",
        f"| Total duration (s) | {seconds(ur['total_duration'])} |",
        "",
        "RTF is the sum of transcription call time divided by total decoded audio duration. "
        "The model is loaded before timing starts. Preprocessing time is excluded.",
        "",
        "## Overall results",
        "",
        "Overall WER and CER are total errors divided by total reference length. "
        "Clips that fail preprocessing or transcription are excluded from all overall scores.",
        "Raw scores keep punctuation and letter case as written. "
        "Normalized scores remove punctuation (including Urdu punctuation) and lowercase Latin text.",
        "",
        "| Language | WER (raw) | Word errors / reference words | CER (raw) | Character errors / reference chars | WER (normalized) | CER (normalized) | Transcription seconds | RTF |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for language in LANGUAGES:
        run = runs[language]
        rtf = f"{run['rtf']:.3f}" if run["rtf"] is not None else "n/a"
        lines.append(
            f"| `{language}` | {percent(run['wer'])} | {run['word_errors']:.2f} / {run['reference_words']} | "
            f"{percent(run['cer'])} | {run['char_errors']:.2f} / {run['reference_chars']} | "
            f"{percent(run['wer_normalized'])} | {percent(run['cer_normalized'])} | "
            f"{seconds(run['transcription_seconds'])} | {rtf} |"
        )

    lines.extend([
        "",
        "## Per-clip results",
        "",
        "| Clip | Duration (s) | Speech detected | `ur` WER (raw) | `ur` CER (raw) | `ur` WER (normalized) | `ur` CER (normalized) | `ur` RTF | `auto` WER (raw) | `auto` CER (raw) | `auto` WER (normalized) | `auto` CER (normalized) | `auto` RTF | `auto` detected language |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    for ur_clip, auto_clip in zip(ur["clips"], auto["clips"]):
        duration = seconds(ur_clip["duration"])
        speech = "yes" if ur_clip["speech"] else "no"
        detected = auto_clip["detected_language"] or "n/a"
        lines.append(
            f"| {ur_clip['id']} | {duration} | {speech} | "
            f"{percent(ur_clip['wer'])} | {percent(ur_clip['cer'])} | "
            f"{percent(ur_clip['wer_normalized'])} | {percent(ur_clip['cer_normalized'])} | "
            f"{seconds(ur_clip['rtf'])} | "
            f"{percent(auto_clip['wer'])} | {percent(auto_clip['cer'])} | "
            f"{percent(auto_clip['wer_normalized'])} | {percent(auto_clip['cer_normalized'])} | "
            f"{seconds(auto_clip['rtf'])} | {detected} |"
        )

    lines.extend([
        "",
        "## Excluded clips",
        "",
        "Clips that fail preprocessing or transcription are excluded from WER and CER. "
        f"Excluded clip count: `ur` {ur['failed_clip_count']}, `auto` {auto['failed_clip_count']}.",
        "",
        "| Language | Clip | Error |",
        "| --- | --- | --- |",
    ])
    excluded_rows = [
        f"| `{language}` | {clip['id']} | {clip['error']} |"
        for language in LANGUAGES
        for clip in runs[language]["clips"]
        if clip["error"]
    ]
    if excluded_rows:
        lines.extend(excluded_rows)
    else:
        lines.append("| n/a | n/a | No clips were excluded. |")

    lines.extend(["", "## Observed failure patterns", ""])
    lines.extend(f"- {statement}" for statement in failure_patterns(runs))
    lines.extend([
        "",
        "## Sample limits",
        "",
        "- Results apply only to the local clips and human-reviewed references in `data/benchmark/`.",
        "- The sample is small and is not a general accuracy estimate for Urdu or Urdu-English speech.",
        "- Only the selected model and the `ur` and `auto` language settings are compared.",
        "- Reference transcripts are not edited. Raw scores normalize whitespace only. Normalized scores also remove punctuation and lowercase Latin text.",
        "- Error rates above 100% are possible when the hypothesis has many insertions.",
        "",
        "## Reproduce",
        "",
        "Place permission-cleared audio files with matching `.txt` reference files in `data/benchmark/`, "
        "install the backend requirements from `apps/api/requirements.txt`, and run from the repository root:",
        "",
        "```powershell",
        command,
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data" / "benchmark")
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "BENCHMARK.md")
    parser.add_argument("--model", default="small")
    arguments = parser.parse_args()

    data_dir = arguments.data_dir if arguments.data_dir.is_absolute() else ROOT / arguments.data_dir
    output = arguments.output if arguments.output.is_absolute() else ROOT / arguments.output
    pairs = discover_pairs(data_dir)
    if not pairs:
        print(f"No benchmark pairs found in {data_dir}. No benchmark was run and no report was written.")
        return 0

    settings = Settings()
    audio = AudioService(settings)
    with tempfile.TemporaryDirectory(prefix="urdu-benchmark-") as temp:
        clips = prepare_clips(pairs, audio, Path(temp))
        runs = {language: run_language(language, arguments.model, clips) for language in LANGUAGES}

    command_parts = ["python", "scripts/benchmark.py"]
    if arguments.data_dir != ROOT / "data" / "benchmark":
        command_parts += ["--data-dir", str(arguments.data_dir)]
    if arguments.model != "small":
        command_parts += ["--model", arguments.model]
    command = " ".join(command_parts)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build_report(runs, clips, command), encoding="utf-8")
    for language in LANGUAGES:
        run = runs[language]
        print(
            f"{language}: clips={run['clip_count']} excluded={run['failed_clip_count']} duration={run['total_duration']:.2f}s "
            f"WER={percent(run['wer'])} CER={percent(run['cer'])} "
            f"WER_norm={percent(run['wer_normalized'])} CER_norm={percent(run['cer_normalized'])} "
            f"RTF={seconds(run['rtf'])} device={run['device']}/{run['compute_type']}"
        )
    print(f"Wrote {output.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
