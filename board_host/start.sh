#!/bin/sh
set -eu
umask 077
mkdir -p /app/.streamlit
if [ -f /etc/secrets/secrets.toml ]; then
  ln -sf /etc/secrets/secrets.toml /app/.streamlit/secrets.toml
fi
: "${PUSH_CONTACT:?Set PUSH_CONTACT to mailto:your-address}"
streamlit run app.py --server.address=127.0.0.1 --server.port=8501 --server.baseUrlPath=board --server.headless=true &
worker=$!
caddy run --config /app/board_host/Caddyfile --adapter caddyfile &
proxy=$!
trap 'kill "$proxy" "$worker" 2>/dev/null || true' EXIT
trap 'exit 0' TERM INT
while kill -0 "$worker" && kill -0 "$proxy"; do sleep 2; done
exit 1
