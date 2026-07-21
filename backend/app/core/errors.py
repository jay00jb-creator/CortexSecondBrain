"""Application error taxonomy mapped to RFC 7807 problem+json responses."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

PROBLEM_CONTENT_TYPE = "application/problem+json"


class AppError(Exception):
    status = 500
    title = "Internal Server Error"

    def __init__(self, detail: str = "", **extra):
        self.detail = detail
        self.extra = extra
        super().__init__(detail)


class NotFoundError(AppError):
    status = 404
    title = "Not Found"


class UnauthorizedError(AppError):
    status = 401
    title = "Unauthorized"


class ForbiddenError(AppError):
    status = 403
    title = "Forbidden"


class ConflictError(AppError):
    status = 409
    title = "Conflict"


class InvalidInputError(AppError):
    status = 422
    title = "Invalid Input"


class RateLimitedError(AppError):
    status = 429
    title = "Too Many Requests"


class PayloadTooLargeError(AppError):
    status = 413
    title = "Payload Too Large"


def _problem(status: int, title: str, detail: str, **extra) -> JSONResponse:
    body = {"type": "about:blank", "title": title, "status": status, "detail": detail, **extra}
    return JSONResponse(status_code=status, content=body, media_type=PROBLEM_CONTENT_TYPE)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        headers = {}
        if isinstance(exc, RateLimitedError) and "retry_after" in exc.extra:
            headers["Retry-After"] = str(exc.extra.pop("retry_after"))
        response = _problem(exc.status, exc.title, exc.detail, **exc.extra)
        response.headers.update(headers)
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, exc: RequestValidationError):
        errors = [
            {"loc": ".".join(str(p) for p in e["loc"]), "message": e["msg"]} for e in exc.errors()
        ]
        return _problem(422, "Invalid Input", "Request validation failed.", errors=errors)
