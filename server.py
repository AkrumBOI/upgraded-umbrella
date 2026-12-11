import os, time, asyncio, httpx
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse

app = FastAPI()
MODEL_ID = "hf.co/mradermacher/Qwen3.5-4B-SOMPOA-heresy-v2-GGUF:Q4_K_M"
boot_time = time.time()
last_activity = time.time()
active_requests = 0

async def idle_watchdog():
    while True:
        await asyncio.sleep(5)
        if os.path.exists("/tmp/no_sleep"):
            continue
        if (time.time() - boot_time) < 180:
            continue
        if active_requests == 0 and (time.time() - last_activity > 45):
            cs = os.environ.get("CODESPACE_NAME")
            tok = os.environ.get("MY_CODESPACE_TOKEN")
            if cs and tok and tok != "DISABLED":
                stop_url = "https://github.com" + f"/user/codespaces/{cs}/stop"
                async with httpx.AsyncClient() as client:
                    await client.post(
                        stop_url,
                        headers={
                            "Authorization": f"Bearer {tok}",
                            "Accept": "application/vnd.github+json"
                        }
                    )

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(idle_watchdog())

@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    global last_activity, active_requests
    expected_key = os.environ.get("MY_APP_API_KEY", "")
    if expected_key and request.headers.get("Authorization") != f"Bearer {expected_key}":
        raise HTTPException(status_code=401, detail="Unauthorized")

    last_activity = time.time()
    active_requests += 1
    body = await request.json()
    body["model"] = MODEL_ID
    is_stream = body.get("stream", False)

    try:
        if is_stream:
            async def stream_gen():
                global last_activity, active_requests
                try:
                    async with httpx.AsyncClient(timeout=300.0) as client:
                        async with client.stream("POST", "http://localhost:11434/v1/chat/completions", json=body) as r:
                            async for chunk in r.aiter_bytes():
                                last_activity = time.time()
                                yield chunk
                finally:
                    active_requests -= 1
                    last_activity = time.time()
            return StreamingResponse(stream_gen(), media_type="text/event-stream")
        else:
            async with httpx.AsyncClient(timeout=300.0) as client:
                r = await client.post("http://localhost:11434/v1/chat/completions", json=body)
                return JSONResponse(content=r.json(), status_code=r.status_code)
    finally:
        if not is_stream:
            active_requests -= 1
            last_activity = time.time()
