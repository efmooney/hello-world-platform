"""Cloudflare Python Worker entrypoint: hands every request to the FastAPI app."""
import asgi
from workers import WorkerEntrypoint

from app.main import app


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        # self.env carries bindings (DB), vars and secrets; FastAPI sees it as scope["env"].
        return await asgi.fetch(app, request.js_object, self.env)
