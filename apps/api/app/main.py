from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import health, jobs, exports, evaluation
from app.core.config import Settings
from app.core.logging import configure_logging
from app.core.upload_limit import UploadLimitMiddleware
from app.db.session import Base, create_database
from app.services.job_service import JobWorker


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        configure_logging()
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        engine, sessions = create_database(settings.db_url)
        Base.metadata.create_all(engine)
        application.state.sessions = sessions
        worker = JobWorker(settings, sessions)
        application.state.worker = worker
        worker.recover_interrupted_jobs()
        yield
        worker.shutdown()
        engine.dispose()

    application = FastAPI(title="Urdu Transcription Software API", lifespan=lifespan)
    application.state.settings = settings
    application.add_middleware(UploadLimitMiddleware, max_bytes=settings.max_upload_mb * 1024 * 1024)
    application.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin, "http://127.0.0.1:3000"], allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type"])
    application.include_router(health.router, prefix="/api")
    application.include_router(jobs.router, prefix="/api")
    application.include_router(exports.router, prefix="/api")
    application.include_router(evaluation.router, prefix="/api")

    @application.middleware("http")
    async def check_origin(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method in {"POST", "PATCH", "DELETE"} and origin and origin not in {settings.frontend_origin, "http://127.0.0.1:3000"}:
            return JSONResponse(status_code=403, content={"detail": "This browser origin is not allowed."})
        return await call_next(request)

    @application.exception_handler(Exception)
    async def unexpected_error(request: Request, error: Exception):
        import logging
        logging.getLogger("app.api").error("request_failed", exc_info=(type(error), error, error.__traceback__))
        return JSONResponse(status_code=500, content={"detail": "The local API could not complete this request. Check the API log."})
    return application


app = create_app()
