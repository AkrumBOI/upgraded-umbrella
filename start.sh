#!/usr/bin/env bash
pgrep -x ollama >/dev/null || nohup ollama serve > /tmp/ollama.log 2>&1 &
until curl -s http://localhost:11434/api/tags >/dev/null; do sleep 1; done
curl -s http://localhost:11434/api/generate -d '{"model":"hf.co/mradermacher/Qwen3.5-4B-SOMPOA-heresy-v2-GGUF:Q4_K_M","prompt":"hi","stream":false}' >/dev/null
pkill -f "uvicorn server:app" || true
nohup uvicorn server:app --host 0.0.0.0 --port 8000 > /tmp/server.log 2>&1 &
sleep 2
if [ -n "$MY_CODESPACE_TOKEN" ] && [ "$MY_CODESPACE_TOKEN" != "DISABLED" ]; then
  GITHUB_TOKEN="" GH_TOKEN="$MY_CODESPACE_TOKEN" gh codespace ports visibility 8000:public -c "$CODESPACE_NAME" || true
fi
echo "Server is live on port 8000!"
