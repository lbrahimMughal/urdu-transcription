import re
from pathlib import Path

from fastapi import HTTPException, UploadFile

SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".m4a", ".mp4", ".mov", ".webm", ".ogg", ".flac", ".aac"}
UPLOAD_CHUNK_BYTES = 1024 * 1024


def sanitize_filename(filename: str) -> str:
    name = filename.replace("\\", "/").split("/")[-1]
    name = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*]', "_", name).strip(" .")
    return name[-180:] or "recording"


def contained_path(data_dir: Path, relative_path: str) -> Path:
    result = (data_dir / relative_path).resolve()
    if not result.is_relative_to(data_dir.resolve()) or result == data_dir.resolve():
        raise ValueError("Storage path is outside the data directory.")
    return result


def validate_upload(file: UploadFile) -> tuple[str, str]:
    filename = sanitize_filename(file.filename or "")
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(415, "Unsupported format. Use WAV, MP3, M4A, MP4, MOV, WEBM, OGG, FLAC, or AAC.")
    media_type = (file.content_type or "application/octet-stream").split(";")[0].lower()
    if not (media_type.startswith(("audio/", "video/")) or media_type in {"application/octet-stream", "application/ogg", "application/mp4"}):
        raise HTTPException(415, "The upload must be an audio or video file.")
    return filename, extension


async def store_upload(file: UploadFile, target: Path, max_bytes: int) -> None:
    size = 0
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("xb") as output:
            while chunk := await file.read(UPLOAD_CHUNK_BYTES):
                size += len(chunk)
                if size > max_bytes:
                    raise HTTPException(413, "File exceeds the configured upload size limit.")
                output.write(chunk)
        if size == 0:
            raise HTTPException(422, "The recording is empty.")
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
