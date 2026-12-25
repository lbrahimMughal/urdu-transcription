import math


def _milliseconds(seconds: float) -> int:
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Timestamp must be finite and non-negative.")
    return int(math.floor(seconds * 1000 + 0.5))


def format_timestamp(seconds: float) -> str:
    total = _milliseconds(seconds) // 1000
    hours, remainder = divmod(total, 3600)
    minutes, seconds_part = divmod(remainder, 60)
    return f"{hours:02}:{minutes:02}:{seconds_part:02}"


def format_srt_timestamp(seconds: float) -> str:
    total = _milliseconds(seconds)
    hours, remainder = divmod(total, 3600000)
    minutes, remainder = divmod(remainder, 60000)
    seconds_part, milliseconds = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{seconds_part:02},{milliseconds:03}"
