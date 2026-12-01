#!/bin/bash
# 시험 학습 2,000건 무인 실행 (Qwen2.5-VL-7B, 프롬프트 s05)
#   cd /data/dgu/DA1_TradePilot_LLM_V1/TradePilot
#   nohup bash members/knlee/vlm_ft/run_pilot2k.sh > members/knlee/vlm_ft/logs/run.log 2>&1 &
#
# 순서: 1) s05 학습 전 측정 → 2) 자동 확인 → 3) 짧은 시험 + 2,000건 학습 → 4) 학습 후 측정 → 5) s04 학습 전 측정 → 6) 채점
# 도구: 김종호 eval_v4 (run_list.py · score_list.py · prompt_s05.py) 를 고치지 않고 그대로 쓴다.
# 결과: members/knlee/vlm_ft/{results,reports,logs}  /  모델: /data/dgu/DA1_TradePilot_LLM_V1/models/qwen25vl-ft-v4-pilot2k
# 각 단계는 끝난 결과가 있으면 건너뛴다 (다시 실행하면 이어서).
set -u
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True   # 11-30 메모리 부족(조각화) 대책
export TP_MAX_SEQ=5800                                     # train_s05.py: 이 길이를 넘는 문서는 이미지를 줄임
K=members/knlee/vlm_ft
E=members/jongho/vlm_test/eval_v4
PE=/data/dgu/miniconda3/envs/vlm-eval/bin/python
PF=/data/dgu/miniconda3/envs/vlm-ft/bin/python
L=$E/data/eval_v4_dev.jsonl                     # dev 554 (HF 50 · AI Hub 411 · 합성 PO 93)
DATA=data/train/tradepilot_ft_v4_pilot2k
M=/data/dgu/DA1_TradePilot_LLM_V1/models
OUT=$M/qwen25vl-ft-v4-pilot2k
mkdir -p $K/results $K/reports $K/logs $M
S=$K/RUN_STATUS.md
st() { echo "- $(date '+%F %T') $*" | tee -a $S; }

# GPU가 다른 작업으로 차 있으면 최대 2시간 기다림 (10분 간격). 다른 사람 프로세스는 건드리지 않는다.
gpu_wait() {
  for i in $(seq 1 12); do
    used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -1)
    [ "$used" -lt 2000 ] && return 0
    st "GPU 사용 중(${used}MiB) — 10분 대기 ($i/12)"; sleep 600
  done
  st "STOP: GPU가 2시간 동안 비지 않음"; exit 1
}
n_done() { find "$1" -name "*.json" ! -name run_config.json 2>/dev/null | wc -l; }

st "시작 (커밋 $(git rev-parse --short HEAD))"

# 1) s05 학습 전 측정
if [ "$(n_done $K/results/base_s05)" -lt 554 ]; then
  gpu_wait; st "1) s05 학습 전 측정 시작"
  $PE -W ignore $E/run_list.py --list $L --prompt s05 --out-dir $K/results/base_s05 > $K/logs/infer_base_s05.log 2>&1 \
    || { st "STOP: s05 학습 전 측정 실패 (logs/infer_base_s05.log)"; exit 1; }
fi
st "1) s05 학습 전 측정 완료: $(n_done $K/results/base_s05)건"
$PE $E/score_list.py --list $L --pred-dir $K/results/base_s05 --prompt s05 --report $K/reports/base_s05_pp.md > /dev/null 2>&1 || st "경고: s05 채점 실패"

# 2) 자동 확인: JSON 을 못 읽은 문서 비율
bad=$($PE - $K/results/base_s05 <<'PY'
import json, sys, pathlib
fs = [p for p in pathlib.Path(sys.argv[1]).rglob("*.json") if p.name != "run_config.json"]
bad = sum(1 for p in fs if not isinstance(json.loads(p.read_text(encoding="utf-8")).get("pred"), dict))
print(f"{bad} {len(fs)}")
PY
)
set -- $bad
st "2) JSON 읽기 실패 $1 / $2"
if [ "$2" -eq 0 ] || [ $(( $1 * 100 / $2 )) -gt 5 ]; then st "STOP: JSON 읽기 실패가 5%를 넘음 → 학습하지 않음"; exit 1; fi

# 3) 시험 학습
if [ ! -d $OUT/final ]; then
  gpu_wait; st "3a) 짧은 시험 (2스텝)"
  $PF -W ignore $K/train_s05.py --model qwen25vl --prompt s05 --data $DATA --out $OUT-smoke --epochs 1 --max-steps 2 \
      --eval-every 1000 --save-every 1000 --val-n 10 > $K/logs/train_smoke.log 2>&1 \
    || { st "STOP: 짧은 시험 실패 (logs/train_smoke.log)"; exit 1; }
  grep -m1 "\[check\]" $K/logs/train_smoke.log | tee -a $S
  rm -rf $OUT-smoke
  st "3b) 2,000건 학습 시작"
  $PF -W ignore $K/train_s05.py --model qwen25vl --prompt s05 --data $DATA --out $OUT --epochs 1 \
      --eval-every 50 --save-every 25 --val-n 100 > $K/logs/train.log 2>&1 \
    || { st "STOP: 학습 실패 (logs/train.log)"; exit 1; }
fi
st "3) 학습 완료: $(ls $OUT)"

# 4) 학습 후 측정 (어댑터를 붙여 같은 dev, 같은 조건)
if [ "$(n_done $K/results/ft_s05)" -lt 554 ]; then
  gpu_wait; st "4) 학습 후 측정 시작"
  $PF -W ignore $E/run_list.py --list $L --prompt s05 --adapter $OUT/final --out-dir $K/results/ft_s05 > $K/logs/infer_ft_s05.log 2>&1 \
    || { st "STOP: 학습 후 측정 실패 (logs/infer_ft_s05.log)"; exit 1; }
fi
st "4) 학습 후 측정 완료: $(n_done $K/results/ft_s05)건"
$PE $E/score_list.py --list $L --pred-dir $K/results/ft_s05 --prompt s05 --report $K/reports/ft_s05_pp.md > /dev/null 2>&1 || st "경고: 학습 후 채점 실패"

# 5) s04 학습 전 측정 (비교용)
if [ "$(n_done $K/results/base_s04)" -lt 554 ]; then
  gpu_wait; st "5) s04 학습 전 측정 시작"
  $PE -W ignore $E/run_list.py --list $L --prompt s04 --out-dir $K/results/base_s04 > $K/logs/infer_base_s04.log 2>&1 \
    || st "경고: s04 측정 실패 (비교용이라 계속)"
fi
$PE $E/score_list.py --list $L --pred-dir $K/results/base_s04 --prompt s04 --report $K/reports/base_s04_pp.md > /dev/null 2>&1 || st "경고: s04 채점 실패"

# 6) 후처리 안 한 점수도 함께
for r in base_s05 ft_s05 base_s04; do
  P=s05; [ $r = base_s04 ] && P=s04
  $PE $E/score_list.py --list $L --pred-dir $K/results/$r --prompt $P --no-postprocess --report $K/reports/${r}_raw.md > /dev/null 2>&1
done
st "ALL_DONE — 보고서: $K/reports/{base_s04,base_s05,ft_s05}_{pp,raw}.md"
