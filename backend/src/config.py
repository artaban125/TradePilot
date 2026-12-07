"""백엔드 설정. 값은 모두 환경 변수(.env)로 바꾼다. 저장소에는 .env.example 만 올린다."""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

ROOT = Path(os.environ.get("TRADEPILOT_ROOT") or Path(__file__).resolve().parents[2])   # 저장소 맨 위
BACKEND = ROOT / "backend"

# mock: 모델 없이 시연용 목업(backend/mock/demo_*.json)으로 전체 흐름을 돌림 (설계서 "대체 데모")
# model: VLM·LLM을 실제로 불러 씀 (ws157)
MODE = os.environ.get("TP_MODE", "mock").lower()

# 업로드 파일·페이지 이미지·결과를 두는 곳. ws157에서는 /data 아래로 (루트 디스크가 작음)
DATA_DIR = Path(os.environ.get("TP_DATA_DIR") or BACKEND / "_runs")
ARCHIVE_DIR = Path(os.environ.get("TP_ARCHIVE_DIR") or BACKEND / "_archive")   # 문서 보관함 (SQLite + 파일). git 제외

MAX_MB = float(os.environ.get("TP_MAX_MB", "20"))
ALLOWED_EXT = {".pdf", ".jpg", ".jpeg", ".png"}
TIMEOUT_SEC = float(os.environ.get("TP_TIMEOUT_SEC", "120"))
MOCK_STAGE_SEC = float(os.environ.get("TP_MOCK_STAGE_SEC", "0.9"))   # 목업 모드에서 단계마다 기다리는 시간

# D-day 기준일. 비우면 실제 오늘 (시연 문서는 2026~2027년). 시험처럼 날짜를 고정할 때만 TP_TODAY=YYYY-MM-DD
_today = os.environ.get("TP_TODAY", "")
TODAY = dt.date.fromisoformat(_today) if _today else None

# 프런트엔드 주소 (CORS). 쉼표로 여러 개
CORS_ORIGINS = [x.strip() for x in os.environ.get("TP_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if x.strip()]

# 모델 (model 모드에서만 씀)
VLM_MODEL = os.environ.get("VLM_MODEL", "")
LLM_MODEL = os.environ.get("LLM_MODEL", "")


def today() -> dt.date:
    return TODAY or dt.date.today()
