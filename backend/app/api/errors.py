from fastapi import HTTPException
from starlette.responses import HTMLResponse


def api_error(status_code: int, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail=message)


def not_found_page(retry_after: int | None = None) -> HTMLResponse:
    headers = {"Cache-Control": "no-store"}
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return HTMLResponse(
        "<!doctype html><html><head><title>Not found</title></head>"
        "<body><h1>404</h1><p>Page not found.</p></body></html>",
        status_code=404,
        headers=headers,
    )
