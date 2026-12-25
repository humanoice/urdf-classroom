"""Same-origin classroom API. Student edits are never stored on the server."""

import json
import secrets
import time
from collections import deque

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from itsdangerous import BadSignature, URLSafeTimedSerializer

from classroom.validation import MESHES, ROOT, Invalid, validate

MODELS = {"pendulum": "Simple pendulum", "rpo": "RoboParty RPO", "q1": "PrimeBOT Q1"}
COOKIE = "urdf_session"
LIFETIME = 12 * 3600


async def read_body(request, maximum):
    data = bytearray()
    async for block in request.stream():
        if len(data) + len(block) > maximum:
            raise HTTPException(413, "Input too large")
        data.extend(block)
    return data


def asset(request, path, media_type, **headers):
    headers["Vary"] = "Accept-Encoding"
    compressed = ROOT / ".cache/br" / (path.name + ".br")
    accepts = request.headers.get("accept-encoding", "").replace(" ", "").split(",")
    if "br" in accepts and compressed.exists():
        path = compressed
        headers["Content-Encoding"] = "br"
    return FileResponse(path, media_type=media_type, headers=headers)


def create_app(password: str, *, secure=True):
    if not password:
        raise RuntimeError("Missing classroom password")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    signer = URLSafeTimedSerializer(password, salt="urdf-classroom")
    failures = {}

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        return response

    @app.get("/")
    async def home():
        return FileResponse(ROOT / "web/index.html")

    @app.get("/logo/logo_white_bg.jpg")
    async def logo():
        return FileResponse(ROOT / "public/logo/logo_white_bg.jpg")

    @app.get("/assets/dist/lab.js")
    async def bundle(request: Request):
        return asset(request, ROOT / "web/dist/lab.js", "text/javascript")

    app.mount("/assets", StaticFiles(directory=ROOT / "web"))

    def session_id(request: Request):
        try:
            return signer.loads(request.cookies.get(COOKIE, ""), max_age=LIFETIME)
        except BadSignature:
            return None

    async def authenticated(request: Request):
        if not session_id(request):
            raise HTTPException(401, "Sign in again")

    @app.get("/session")
    async def session(request: Request):
        return {"session": session_id(request)}

    @app.post("/start")
    async def start(request: Request, response: Response):
        try:
            data = json.loads(await read_body(request, 2048))
        except (ValueError, RecursionError):
            raise HTTPException(400, "Expected JSON") from None
        candidate = data.get("password") if isinstance(data, dict) else None
        ip = request.client.host
        now = time.monotonic()
        history = failures.setdefault(ip, deque())
        while history and history[0] < now - 600:
            history.popleft()
        if len(history) >= 20:
            raise HTTPException(429, "Try again in ten minutes")
        if not isinstance(candidate, str) or not secrets.compare_digest(
            candidate.encode("utf-8", "replace"), password.encode()
        ):
            history.append(now)
            raise HTTPException(401, "Incorrect classroom password")
        sid = secrets.token_urlsafe(16)
        response.set_cookie(
            COOKIE,
            signer.dumps(sid),
            max_age=LIFETIME,
            secure=secure,
            httponly=True,
            samesite="strict",
        )
        return {"session": sid}

    @app.post("/stop")
    async def stop(response: Response):
        response.delete_cookie(COOKIE, secure=secure, httponly=True, samesite="strict")
        return {"session": None}

    protected = [Depends(authenticated)]

    @app.get("/api/models", dependencies=protected)
    async def models():
        return MODELS

    @app.get("/api/models/{model}", dependencies=protected)
    async def original(model: str):
        if model not in MODELS:
            raise HTTPException(404, "Unknown model")
        return {"xml": (ROOT / f"model/urdf/{model}.urdf").read_text()}

    @app.post("/api/validate", dependencies=protected)
    async def preview(request: Request):
        data = await read_body(request, 128 * 1024)
        try:
            return {"xml": validate(data.decode("utf-8"))}
        except Invalid as exc:
            return JSONResponse({"line": exc.line, "error": str(exc)}, status_code=422)
        except UnicodeDecodeError:
            raise HTTPException(400, "Use UTF-8 XML") from None

    @app.get("/meshes/{filename}", dependencies=protected)
    async def mesh(filename: str, request: Request):
        if filename not in MESHES:
            raise HTTPException(404, "Unknown mesh")
        headers = {"Cache-Control": "private, max-age=86400"}
        if not filename.startswith("q1_"):
            headers["Link"] = '</model/LICENSE>; rel="license"'
        return asset(request, MESHES[filename], "model/stl", **headers)

    @app.get("/model/LICENSE", dependencies=protected)
    async def license_text():
        return FileResponse(ROOT / "model/LICENSE", media_type="text/plain")

    return app
