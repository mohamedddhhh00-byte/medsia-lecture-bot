#!/bin/bash
# Validate the Groq key: models list, a small chat call, and a whisper transcription.
set -u
KEY_FILE="${1:-/tmp/groq.key}"
KEY="$(cat "$KEY_FILE")"
echo "== models"
curl -sS -m 20 -H "Authorization: Bearer $KEY" https://api.groq.com/openai/v1/models \
  | python3 -c "import sys,json; d=json.load(sys.stdin); ids=[m['id'] for m in d.get('data',[])]; print('models:',len(ids)); print(', '.join(ids[:12]))" 2>&1 | head -5
echo "== chat (llama-3.3-70b-versatile)"
curl -sS -m 30 -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"model":"llama-3.3-70b-versatile","messages":[{"role":"user","content":"Reply with the single word: ok"}],"max_tokens":5}' \
  https://api.groq.com/openai/v1/chat/completions \
  | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('choices',[{}])[0].get('message',{}).get('content') or d.get('error'))" 2>&1 | head -3
echo "== whisper"
F=/workspace/medsia-bot/tools/keytest.wav
[ -f "$F" ] || F=$(ls /workspace/lecture_bot/tests/fixtures/*.m4a 2>/dev/null | head -1)
curl -sS -m 90 -H "Authorization: Bearer $KEY" \
  -F "file=@$F" -F "model=whisper-large-v3" -F "response_format=json" \
  https://api.groq.com/openai/v1/audio/transcriptions \
  | python3 -c "import sys,json; d=json.load(sys.stdin); t=d.get('text'); print(('words: %d' % len(t.split())) if t else d)" 2>&1 | head -3
