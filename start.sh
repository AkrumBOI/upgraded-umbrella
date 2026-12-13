#!/bin/bash
# Runs EVERY time the codespace starts/wakes. Timing goes to /tmp/boot.log
MODEL="hf.co/mradermacher/Qwen3.5-4B-SOMPOA-heresy-v2-GGUF:Q4_K_M"
T0=$(date +%s); log() { echo "$(( $(date +%s) - T0 ))s  $1" >> /tmp/boot.log; }
log "start.sh begin"
export OLLAMA_KEEP_ALIVE=-1 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_CONTEXT_LENGTH=4096 OLLAMA_FLASH_ATTENTION=1
cd "$(dirname "$0")"

nohup ollama serve > /tmp/ollama.log 2>&1 &
nohup python proxy.py > /tmp/proxy.log 2>&1 &
log "ollama + proxy launched"

# Preload the model as early as possible (runs in parallel with everything else)
( for i in $(seq 1 100); do curl -s localhost:11434/api/tags >/dev/null && break; sleep 0.3; done
  log "ollama answering"
  curl -s localhost:11434/api/generate -d "{\"model\":\"$MODEL\",\"keep_alive\":-1}" >/dev/null
  log "model loaded" ) &

# OPTIONAL public port: uncomment ONLY if the private port doesn't work from Render
# ( sleep 5; GH_TOKEN="$MY_CODESPACE_TOKEN" gh codespace ports visibility 8000:public -c "$CODESPACE_NAME" ) &
