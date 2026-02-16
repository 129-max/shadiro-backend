import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        logger.warning(
            "validation_error",
            extra={
                "event": "request_validation_error",
                "path": request.url.path,
                "error_code": "VALIDATION_ERROR",
                "status_code": 422,
            },
        )
        return JSONResponse(
            status_code=422,
            content={"detail": exc.errors(), "code": "VALIDATION_ERROR"},
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        logger.warning(
            "http_exception",
            extra={
                "event": "http_exception",
                "path": request.url.path,
                "error_code": "HTTP_ERROR",
                "status_code": exc.status_code,
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": "HTTP_ERROR"},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception(
            "unhandled_exception",
            extra={
                "event": "unhandled_exception",
                "path": request.url.path,
                "error_code": "INTERNAL_ERROR",
                "status_code": 500,
            },
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal Server Error", "code": "INTERNAL_ERROR"},
        )
