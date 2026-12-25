import shutil
from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
def health(request: Request):
    settings = request.app.state.settings
    tools = {"ffmpeg": bool(shutil.which(settings.ffmpeg_binary)), "ffprobe": bool(shutil.which(settings.ffprobe_binary))}
    return {
        "status": "ok" if all(tools.values()) else "degraded",
        "dependencies": tools,
        "limits": {"max_upload_mb": settings.max_upload_mb, "max_duration_minutes": settings.max_duration_minutes},
        "configuration": {"model": settings.whisper_model, "language": settings.whisper_language, "vad_enabled": settings.enable_vad},
    }
