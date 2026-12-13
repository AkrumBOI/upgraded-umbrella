"""API-key gate + idle watchdog in front of Ollama.
Secrets (Codespaces secrets): MY_APP_API_KEY, MY_CODESPACE_TOKEN. CODESPACE_NAME is set by GitHub."""
import os, time, asyncio, aiohttp
from aiohttp import web

API_KEY = os.environ["MY_APP_API_KEY"]
GH_TOKEN = os.environ["MY_CODESPACE_TOKEN"]
CS_NAME = os.environ["CODESPACE_NAME"]
IDLE_SECONDS = int(os.environ.get("IDLE_SECONDS", "45"))
OLLAMA = "http://127.0.0.1:11434"

last_activity = time.time()
inflight = 0

async def handle(req):
    global last_activity, inflight
    last_activity = time.time()
    if req.path == "/health":
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(f"{OLLAMA}/api/tags", timeout=aiohttp.ClientTimeout(total=3)) as r:
                    return web.Response(text="ok" if r.status == 200 else "starting", status=r.status)
        except Exception:
            return web.Response(text="starting", status=503)
    if req.headers.get("Authorization") != f"Bearer {API_KEY}":
        return web.Response(status=401, text="bad key")
    inflight += 1
    try:
        body = await req.read()
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=600)) as s:
            async with s.request(req.method, f"{OLLAMA}{req.path_qs}", data=body,
                                 headers={"Content-Type": "application/json"}) as r:
                resp = web.StreamResponse(status=r.status,
                    headers={"Content-Type": r.headers.get("Content-Type", "application/json")})
                await resp.prepare(req)
                async for chunk in r.content.iter_any():
                    await resp.write(chunk)
                await resp.write_eof()
                return resp
    finally:
        inflight -= 1
        last_activity = time.time()

async def watchdog(app):
    async def loop():
        await asyncio.sleep(60)  # boot grace
        while True:
            await asyncio.sleep(5)
            if inflight == 0 and time.time() - last_activity > IDLE_SECONDS:
                async with aiohttp.ClientSession() as s:
                    await s.post(f"https://api.github.com/user/codespaces/{CS_NAME}/stop",
                                 headers={"Authorization": f"Bearer {GH_TOKEN}",
                                          "Accept": "application/vnd.github+json"})
                await asyncio.sleep(30)
    task = asyncio.create_task(loop())
    yield
    task.cancel()

app = web.Application()
app.cleanup_ctx.append(watchdog)
app.router.add_route("*", "/{tail:.*}", handle)
web.run_app(app, port=8000)
