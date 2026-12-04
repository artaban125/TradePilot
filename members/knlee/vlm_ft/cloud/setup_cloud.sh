#!/bin/bash
# 클라우드 GPU(엘리스 런박스 A100 등) 학습 준비: 패키지 설치 → 학습 묶음 받기·sha256 확인·풀기 → 기본 모델 받기 → 확인
#
# 사용 (인스턴스에서, 저장소 최상위):
#   git clone https://github.com/artaban125/TradePilot.git && cd TradePilot
#   TP_TAR_ID=<묶음 Drive 파일 ID> TP_SHA_ID=<sha256 Drive 파일 ID> bash members/knlee/vlm_ft/cloud/setup_cloud.sh
# v5 (v4 + 날짜 배치 합성 발주서, 12-04): v4 묶음에 더해 추가 묶음도 받는다
#   TP_DATA=tradepilot_ft_v5_dates TP_ADD_TAR_ID=<추가 묶음 ID> TP_ADD_SHA_ID=<추가 sha256 ID> TP_TAR_ID=... TP_SHA_ID=... bash ...
#
# - Drive 파일 ID 는 git 에 넣지 않는다 (실행할 때 환경변수로만).
# - 작업 폴더 TP_WORK (기본 ~/tp): venv/, hf/(모델 캐시), bundle/, out/, logs/
# - 다시 실행하면 끝난 단계는 건너뛴다.
set -euo pipefail
: "${TP_TAR_ID:?TP_TAR_ID 필요}" "${TP_SHA_ID:?TP_SHA_ID 필요}"
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
HERE=members/knlee/vlm_ft/cloud
W=${TP_WORK:-$HOME/tp}; mkdir -p "$W"/{bundle,out,logs}
export HF_HOME=$W/hf
MODEL=Qwen/Qwen2.5-VL-7B-Instruct
REV=${TP_MODEL_REV:-$(grep -v '^#' $HERE/model_revision.txt 2>/dev/null | head -1 || true)}
NAME=tradepilot_ft_v4_full5k          # Drive 에 올린 기본 묶음 이름
DATA_NAME=${TP_DATA:-$NAME}           # 학습에 쓸 목록 (v5 면 추가 묶음 필요)
ADD=tradepilot_ft_v5_dates_add
t0=$(date +%s); st() { echo "[setup $(( $(date +%s) - t0 ))s] $*"; }

[ -n "$REV" ] || { echo "STOP: 모델 revision 없음 (model_revision.txt 또는 TP_MODEL_REV)"; exit 1; }

# 1) 패키지
# 4090 과 같은 Python 3.11.18 을 uv 로 받아 venv 를 만든다 (인스턴스 기본 Python 은 3.10 이라 numpy 2.4 설치 불가)
if [ ! -x "$W/venv/bin/python" ]; then
  st "1) uv + Python 3.11.18 venv + 패키지 설치"
  command -v uv >/dev/null || { curl -LsSf https://astral.sh/uv/install.sh | sh; export PATH=$HOME/.local/bin:$PATH; }
  uv venv -q -p 3.11.18 "$W/venv"
  uv pip install -q -p "$W/venv/bin/python" torch==2.6.0 torchvision==0.21.0 triton==3.2.0       --index-url https://download.pytorch.org/whl/cu124
  uv pip install -q -p "$W/venv/bin/python" -r $HERE/requirements_cloud.txt
fi
PY=$W/venv/bin/python
$PY -c "import sys,torch,transformers,peft,bitsandbytes,accelerate;print('[ver]',sys.version.split()[0],torch.__version__,torch.version.cuda,transformers.__version__,peft.__version__,bitsandbytes.__version__,accelerate.__version__);assert torch.cuda.is_available(),'GPU 없음';print('[gpu]',torch.cuda.get_device_name(0),round(torch.cuda.get_device_properties(0).total_memory/2**30),'GiB')"

# 2) 학습 묶음 (Drive → sha256 → 풀기)
dl() { curl -fL --retry 3 --retry-delay 5 -s -S -o "$2" "https://drive.usercontent.google.com/download?export=download&confirm=t&id=$1"; }
if [ ! -f "$W/bundle/.ok" ]; then
  st "2) 학습 묶음 받기"
  dl "$TP_SHA_ID" "$W/bundle/$NAME.tar.sha256"
  dl "$TP_TAR_ID" "$W/bundle/$NAME.tar"
  (cd "$W/bundle" && sha256sum -c "$NAME.tar.sha256") || { echo "STOP: sha256 불일치"; exit 1; }
  tar xf "$W/bundle/$NAME.tar" -C "$ROOT"
  rm -f "$W/bundle/$NAME.tar"          # 2.4 GB — 풀고 나면 지움
  touch "$W/bundle/.ok"
fi
if [ "$DATA_NAME" != "$NAME" ] && [ ! -f "$W/bundle/.ok_add" ]; then
  : "${TP_ADD_TAR_ID:?TP_ADD_TAR_ID 필요 (추가 묶음)}" "${TP_ADD_SHA_ID:?TP_ADD_SHA_ID 필요}"
  st "2b) 추가 묶음 받기 ($ADD)"
  dl "$TP_ADD_SHA_ID" "$W/bundle/$ADD.tar.sha256"
  dl "$TP_ADD_TAR_ID" "$W/bundle/$ADD.tar"
  (cd "$W/bundle" && sha256sum -c "$ADD.tar.sha256") || { echo "STOP: 추가 묶음 sha256 불일치"; exit 1; }
  tar xf "$W/bundle/$ADD.tar" -C "$ROOT" && rm -f "$W/bundle/$ADD.tar"
  touch "$W/bundle/.ok_add"
fi
DATA_NAME=$DATA_NAME $PY - <<'P'
import json, os, pathlib
d = pathlib.Path("data/train") / os.environ["DATA_NAME"]
n_train = json.load(open(d / "summary.json"))["train"] if (d / "summary.json").exists() and "v5" in d.name else 5000
for name, n in (("train.jsonl", n_train), ("val.jsonl", 150)):
    rows = [json.loads(l) for l in open(d / name, encoding="utf-8")]
    miss = [r["doc_dir"] for r in rows if not pathlib.Path(r["doc_dir"]).is_dir()]
    assert len(rows) == n and not miss, (name, len(rows), miss[:3])
    print(f"[data] {name} {len(rows)}건, 문서 폴더 모두 있음")
P

# 3) 기본 모델
st "3) 모델 받기 $MODEL @ $REV"
$PY -c "from huggingface_hub import snapshot_download as s; print('[model]', s('$MODEL', revision='$REV'))"
# 김종호 run_eval.MODELS 는 revision 없이(main) 찾고 학습은 HF_HUB_OFFLINE=1 → 4090 캐시처럼 refs/main 을 이 판으로 둔다
mkdir -p "$HF_HOME/hub/models--${MODEL/\//--}/refs"
printf %s "$REV" > "$HF_HOME/hub/models--${MODEL/\//--}/refs/main"
df -h "$W" | tail -1
st "SETUP_DONE"
