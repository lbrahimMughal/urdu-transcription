import argparse
import wave
from pathlib import Path

parser = argparse.ArgumentParser(description="Create a local silent WAV; does not measure Urdu recognition accuracy.")
parser.add_argument("output", type=Path, nargs="?", default=Path("data/test-silence.wav"))
parser.add_argument("--seconds", type=int, default=5)
arguments = parser.parse_args()
if not 1 <= arguments.seconds <= 3600:
    parser.error("seconds must be between 1 and 3600")
arguments.output.parent.mkdir(parents=True, exist_ok=True)
with wave.open(str(arguments.output), "wb") as audio:
    audio.setnchannels(1)
    audio.setsampwidth(2)
    audio.setframerate(16000)
    audio.writeframes(b"\x00\x00" * 16000 * arguments.seconds)
print(f"Created {arguments.output} ({arguments.seconds}s silence)")
