"""One error format for the whole API, matching the mock-up: a short title and a plain sentence.

{"error": {"code": "invalid", "title": "...", "message": "...", "field": "time" | null, "state": null}}
"""
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, code: str, title: str, message: str, field: str | None = None,
                 state: str | None = None):
        self.status, self.code, self.title, self.message, self.field, self.state = status, code, title, message, field, state


def body(code: str, title: str, message: str, field: str | None = None, state: str | None = None) -> dict:
    return {"error": {"code": code, "title": title, "message": message, "field": field, "state": state}}


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(_: Request, e: ApiError):
        return JSONResponse(body(e.code, e.title, e.message, e.field, e.state), status_code=e.status)

    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, e: RequestValidationError):
        first = e.errors()[0]
        loc = [str(x) for x in first["loc"] if x not in ("body", "query", "path")]
        msg = first["msg"].removeprefix("Value error, ")
        if first["type"] == "missing":
            msg = "This field is required."
        field = ".".join(loc) or None
        return JSONResponse(body("invalid", "Check your entry", msg, field), status_code=422)

    @app.exception_handler(HTTPException)
    async def _http(_: Request, e: HTTPException):
        if e.status_code == 404:
            return JSONResponse(body("not_found", "Not found", "We couldn’t find that."), status_code=404)
        return JSONResponse(body("http_error", "Something went wrong", str(e.detail)), status_code=e.status_code)
