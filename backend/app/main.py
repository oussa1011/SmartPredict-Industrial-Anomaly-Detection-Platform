import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.platform import router, predictor, stop_simulation
from app.core.config import settings

app = FastAPI(title=settings.app_name, version="0.1.0", description="Synthetic industrial monitoring platform")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
    allow_methods=["*"], allow_headers=["*"])
app.include_router(router)


@app.on_event("startup")
async def load_model() -> None:
    try:
        predictor.load()
    except RuntimeError as exc:
        logging.getLogger(__name__).warning("%s", exc)


@app.on_event("shutdown")
async def stop_background_simulation() -> None:
    await stop_simulation()


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    logging.getLogger(__name__).exception("Unhandled API error for %s", request.url.path, exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Erreur interne du serveur"})


