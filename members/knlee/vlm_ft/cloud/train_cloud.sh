#!/bin/bash
# 클라우드 A100 학습 (setup_cloud.sh 다음). 저장소 최상위에서 nohup 으로 실행:
#   nohup bash members/knlee/vlm_ft/cloud/train_cloud.sh bench > ~/tp/logs/bench.out 2>&1 &
#   nohup bash members/knlee/vlm_ft/cloud/train_cloud.sh train qlora > ~/tp/logs/train.out 2>&1 &   # 또는 bf16, bf16gc
#
# GPU가 2장 이상이면 torchrun 분산 학습(DDP)으로 자동 실행 (TP_NGPU 로 바꿀 수 있음).
# bench : 10스텝씩 qlora(4090 시험 학습과 같음) → bf16(4비트 없음, gc 끔) 비교. 1스텝 시간·최대 메모리 출력.
#         bf16 이 메모리 부족이면 bf16gc(4비트 없음, gc 켬)로 다시 잰다.
# train : 학습 목록 1에포크 (v4 5,000건, TP_DATA=tradepilot_ft_v5_dates 면 5,548건), s06, 25스텝마다 val 150·저장, best/ + 조기 종료(train_es.py), 중간 저장본 3개.
#         끝나면 ~/tp/result_<설정>.tar.gz (best·final·기록) + sha256.
set -uo pipefail
ROOT=$(git rev-parse --show-toplevel); cd "$ROOT"
W=${TP_WORK:-$HOME/tp}; mkdir -p "$W"/{out,logs}
export HF_HOME=$W/hf HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True TP_MAX_SEQ=5800
PY=$W/venv/bin/python
NG=${TP_NGPU:-$(nvidia-smi -L | grep -c "^GPU")}   # GPU 개수 (MIG 조각은 1장으로 셈)
if [ "$NG" -gt 1 ]; then LAUNCH="$W/venv/bin/torchrun --standalone --nproc_per_node=$NG"; else LAUNCH=$PY; fi
echo "[train_cloud] GPU ${NG}장 → $LAUNCH"
K=members/knlee/vlm_ft
DATA_NAME=${TP_DATA:-tradepilot_ft_v4_full5k}     # v5: TP_DATA=tradepilot_ft_v5_dates
DATA=data/train/$DATA_NAME
TAG=$( [ "$DATA_NAME" = tradepilot_ft_v4_full5k ] && echo v4-full5k || echo v5-dates )

flags() { case $1 in qlora) echo "";; bf16) echo "--no-quant --no-gc";; bf16gc) echo "--no-quant";; *) echo "BAD"; esac; }
run() {  # run <설정> <출력 이름> <추가 인자...>
  local cfg=$1 name=$2; shift 2
  local f; f=$(flags "$cfg"); [ "$f" = BAD ] && { echo "설정 이름 오류: $cfg"; exit 1; }
  $LAUNCH $K/train_s05.py --trainer es --model qwen25vl --prompt s06 --data $DATA --out "$W/out/$name" $f "$@" \
    > "$W/logs/$name.log" 2>&1
}
summ() {  # 1스텝 시간(2스텝째부터 중앙값)·최대 메모리
  $PY - "$W/logs/$1.log" <<'P'
import re, statistics, sys
L = open(sys.argv[1], encoding="utf-8", errors="ignore").read()
s = [float(x) for x in re.findall(r"\[train\] step \d+/\d+ .*? ([\d.]+)s/step", L)]
m = re.findall(r"peak ([\d.]+)GiB", L)
oom = "OutOfMemoryError" in L or "CUDA out of memory" in L
print(f"  steps={len(s)} sec/step(중앙값, 2스텝째부터)={statistics.median(s[1:]) if len(s) > 1 else None} "
      f"peak={m[-1] if m else None}GiB {'OOM' if oom else ''}")
P
}

case ${1:-} in
bench)
  for cfg in qlora bf16; do
    echo "== bench $cfg ($(date +%T))"
    run $cfg bench_$cfg --max-steps 10 --eval-every 1000 --save-every 1000 --val-n 10 --es-patience 0
    summ bench_$cfg
    if [ $cfg = bf16 ] && grep -qE "OutOfMemoryError|CUDA out of memory" "$W/logs/bench_bf16.log"; then
      echo "== bench bf16gc ($(date +%T))"; run bf16gc bench_bf16gc --max-steps 10 --eval-every 1000 --save-every 1000 --val-n 10 --es-patience 0
      summ bench_bf16gc
    fi
  done
  rm -rf "$W"/out/bench_*        # 시험 어댑터는 지움 (기록은 logs/ 에 남음)
  echo "BENCH_DONE"
  ;;
train)
  cfg=${2:?설정 이름 필요: qlora | bf16 | bf16gc}; name=qwen25vl-ft-$TAG-s06-$cfg
  echo "== train $cfg 시작 $(date '+%F %T') (커밋 $(git rev-parse --short HEAD))"
  run $cfg $name --epochs 1 --eval-every 25 --save-every 25 --val-n 150 --keep-ckpt 3
  rc=$?
  tail -3 "$W/logs/$name.log"
  [ $rc -eq 0 ] && grep -q TRAIN_DONE "$W/logs/$name.log" || { echo "STOP: 학습 실패 (rc=$rc) — $W/logs/$name.log"; exit 1; }
  cp "$W/logs/$name.log" "$W/out/$name/"
  tar czf "$W/result_$cfg.tar.gz" -C "$W/out" "$name/best" "$name/final" \
      $(cd "$W/out" && ls -d $name/*.json $name/*.log)
  (cd "$W" && sha256sum "result_$cfg.tar.gz" > "result_$cfg.tar.gz.sha256")
  ls -l "$W/result_$cfg.tar.gz"; cat "$W/out/$name/best.json"; echo
  echo "TRAIN_ALL_DONE $(date '+%F %T')"
  ;;
*) echo "사용: train_cloud.sh bench | train <qlora|bf16|bf16gc>"; exit 1;;
esac
