from fastapi import FastAPI, Request, Response

from .config import read_env
from .routers import auth, hello

app = FastAPI(title="Hello World API", version="0.1.0")

app.include_router(auth.router, prefix="/api")
app.include_router(hello.router, prefix="/api")


@app.get("/api/health", tags=["meta"])
async def health():
    return {"status": "ok"}


@app.middleware("http")
async def cors(request: Request, call_next):
    """CORS driven by the ALLOWED_ORIGIN var, which only exists per-request in a Worker."""
    allowed = read_env(request.scope.get("env"), "ALLOWED_ORIGIN", "*")
    origin = request.headers.get("origin")
    if request.method == "OPTIONS" and "access-control-request-method" in request.headers:
        response = Response(status_code=204)
    else:
        response = await call_next(request)
    if origin and (allowed == "*" or origin == allowed):
        response.headers["Access-Control-Allow-Origin"] = "*" if allowed == "*" else origin
        response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        response.headers["Vary"] = "Origin"
    return response
