import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from . import gemini_proxy, logs
from .config import settings
from .db import init_db
from .errors import ApiError
from .middleware import ApiMiddleware
from .routes import admin, auth, history

logs.configure()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Refuse to start without credentials and an existing database
    settings.load()
    init_db(create=os.environ.get("AIU_CREATE_DB") == "1")
    yield


app = FastAPI(
    title="AIU API",
    lifespan=lifespan,
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
    swagger_ui_oauth2_redirect_url=None,
    redirect_slashes=False,
)
app.add_middleware(ApiMiddleware)


@app.exception_handler(ApiError)
async def api_error(_request: Request, exc: ApiError):
    return JSONResponse({"error": exc.message}, exc.status)


@app.exception_handler(HTTPException)
async def http_error(_request: Request, exc: HTTPException):
    # Unsupported methods answer 404, as Express did
    if exc.status_code in (404, 405):
        return JSONResponse({"error": "Not found"}, 404)
    return JSONResponse({"error": str(exc.detail)}, exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, _exc: RequestValidationError):
    return JSONResponse({"error": "Invalid request"}, 400)


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(history.router)
app.include_router(gemini_proxy.router)
