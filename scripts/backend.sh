#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$ROOT_DIR/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
  echo "Chưa tìm thấy virtualenv tại $ROOT_DIR/.venv" >&2
  echo "Khởi tạo bằng: python3 -m venv .venv && .venv/bin/python -m pip install -r backend/requirements.txt" >&2
  exit 1
fi

# Nạp .env (nếu có) giống docker compose: LLM_PROVIDER, GEMINI_API_KEY... có hiệu lực khi chạy local.
# Biến đã đặt sẵn trên dòng lệnh (vd: LLM_PROVIDER=mock ./scripts/backend.sh) được ưu tiên hơn .env.
if [[ -f "$ROOT_DIR/.env" ]]; then
  while IFS='=' read -r key value || [[ -n "$key" ]]; do   # "|| ..." để đọc cả dòng cuối không có \n
    [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue   # bỏ dòng trống, dòng chú thích
    value="${value%$'\r'}"                                   # file soạn trên Windows có \r cuối dòng
    [[ "$value" =~ ^\"(.*)\"$ || "$value" =~ ^\'(.*)\'$ ]] && value="${BASH_REMATCH[1]}"  # bỏ ngoặc như compose
    if [[ -z "${!key+x}" ]]; then export "$key=$value"; fi
  done < "$ROOT_DIR/.env"
fi

exec "$PYTHON" -m uvicorn app.main:app \
  --reload \
  --port "${PORT:-8000}" \
  --app-dir "$ROOT_DIR/backend"
