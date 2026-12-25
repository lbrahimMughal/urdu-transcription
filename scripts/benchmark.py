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
        normalized = temp_dir / f"clip-{index:03d}.wav"
        clip = {
            "name": audio_path.name,
            "stored": audio_path.relative_to(ROOT).as_posix(),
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
            clip["prepare_error"] = str(error)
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
        reference_words = len(reference.split())
        reference_chars = len(reference)
        hypothesis = ""
        elapsed = 0.0
        error = clip["prepare_error"]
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
                error = str(transcription_error)
            finally:
                elapsed = perf_counter() - started

        wer = calculate_wer(reference, hypothesis)
        cer = calculate_cer(reference, hypothesis)
        word_errors = wer * reference_words
        char_errors = cer * reference_chars
        duration = clip["duration"]

        if duration is not None:
            total_duration += duration
        total_words += reference_words
        total_word_errors += word_errors
        total_chars += reference_chars
        total_char_errors += char_errors
        total_transcription_seconds += elapsed

        results.append({
            "name": clip["name"],
            "duration": duration,
            "speech": clip["speech"],
            "wer": wer,
            "cer": cer,
            "segments": segments,
            "runtime": elapsed,
            "rtf": elapsed / duration if duration else None,
            "detected_language": detected_language,
            "error": error,
        })

    overall_wer = total_word_errors / total_words if total_words else None
    overall_cer = total_char_errors / total_chars if total_chars else None
    overall_rtf = total_transcription_seconds / total_duration if total_duration else None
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
        "total_duration": total_duration,
        "reference_words": total_words,
        "word_errors": total_word_errors,
        "wer": overall_wer,
        "reference_chars": total_chars,
        "char_errors": total_char_errors,
        "cer": overall_cer,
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
        if ur_clip["wer"] < auto_clip["wer"]:
            ur_wins += 1
        elif auto_clip["wer"] < ur_clip["wer"]:
            auto_wins += 1
        else:
            ties += 1
    statements.append(f"Per clip WER: configured `ur` was lower on {ur_wins}, automatic on {auto_wins}, equal on {ties}.")

    for language, run in runs.items():
        high_error = [clip["name"] for clip in run["clips"] if clip["wer"] >= 0.5]
        if high_error:
            statements.append(
                f"Clips with WER at or above 50% using `{language}`: {', '.join(high_error)}."
            )
        errored = [f"{clip['name']} ({clip['error']})" for clip in run["clips"] if clip["error"]]
        if errored:
            statements.append(f"Processing problems using `{language}`: {'; '.join(errored)}.")

    silent = [clip["name"] for clip in ur["clips"] if not clip["speech"]]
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
        f"| Total duration (s) | {seconds(ur['total_duration'])} |",
        "",
        "RTF is the sum of transcription call time divided by total decoded audio duration. "
        "The model is loaded before timing starts. Preprocessing time is excluded.",
        "",
        "## Overall results",
        "",
        "Overall WER and CER are total errors divided by total reference length.",
        "",
        "| Language | WER | Word errors / reference words | CER | Character errors / reference chars | Transcription seconds | RTF |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for language in LANGUAGES:
        run = runs[language]
        lines.append(
            f"| `{language}` | {percent(run['wer'])} | {run['word_errors']:.2f} / {run['reference_words']} | "
            f"{percent(run['cer'])} | {run['char_errors']:.2f} / {run['reference_chars']} | "
            f"{seconds(run['transcription_seconds'])} | {run['rtf']:.3f} |"
            if run["rtf"] is not None
            else f"| `{language}` | {percent(run['wer'])} | {run['word_errors']:.2f} / {run['reference_words']} | "
            f"{percent(run['cer'])} | {run['char_errors']:.2f} / {run['reference_chars']} | "
            f"{seconds(run['transcription_seconds'])} | n/a |"
        )

    lines.extend([
        "",
        "## Per-clip results",
        "",
        "| Clip | Duration (s) | Speech detected | `ur` WER | `ur` CER | `ur` RTF | `auto` WER | `auto` CER | `auto` RTF | `auto` detected language |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    for ur_clip, auto_clip in zip(ur["clips"], auto["clips"]):
        duration = seconds(ur_clip["duration"])
        speech = "yes" if ur_clip["speech"] else "no"
        detected = auto_clip["detected_language"] or "n/a"
        lines.append(
            f"| {ur_clip['name']} | {duration} | {speech} | {percent(ur_clip['wer'])} | {percent(ur_clip['cer'])} | "
            f"{seconds(ur_clip['rtf'])} | {percent(auto_clip['wer'])} | {percent(auto_clip['cer'])} | "
            f"{seconds(auto_clip['rtf'])} | {detected} |"
        )

    lines.extend(["", "## Observed failure patterns", ""])
    lines.extend(f"- {statement}" for statement in failure_patterns(runs))
    lines.extend([
        "",
        "## Sample limits",
        "",
        "- Results apply only to the local clips and human-reviewed references in `data/benchmark/`.",
        "- The sample is small and is not a general accuracy estimate for Urdu or Urdu-English speech.",
        "- Only the selected model and the `ur` and `auto` language settings are compared.",
        "- Reference text is normalized only by collapsing whitespace and trimming. Case, punctuation, and spelling are scored as written.",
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
            f"{language}: clips={run['clip_count']} duration={run['total_duration']:.2f}s "
            f"WER={percent(run['wer'])} CER={percent(run['cer'])} "
            f"RTF={seconds(run['rtf'])} device={run['device']}/{run['compute_type']}"
        )
    print(f"Wrote {output.relative_to(ROOT).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
