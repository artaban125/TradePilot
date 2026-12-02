#!/bin/bash
# 통합 평가 (eval_v4 dev: HF val 50 + AI Hub dev 411 + 합성 PO dev 93) — Qwen2.5-VL-7B 원본, s05 → s04
#   cd /data/dgu/DA1_TradePilot_LLM_V1/TradePilot && nohup bash members/jongho/vlm_test/eval_v4/run_eval_v4.sh > members/jongho/vlm_test/eval_v4/logs/run.log 2>&1 &
set -u
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
E=members/jongho/vlm_test/eval_v4
PY=/data/dgu/miniconda3/envs/vlm-eval/bin/python
L=$E/data/eval_v4_dev.jsonl
mkdir -p $E/logs $E/results $E/reports
for P in s05 s04; do
  echo "===== $P infer $(date +%F_%T)"
  $PY -W ignore $E/run_list.py --list $L --prompt $P --out-dir $E/results/qwen25vl_base_$P > $E/logs/infer_$P.log 2>&1 || echo "INFER_FAILED $P"
  echo "===== $P score $(date +%F_%T)"
  $PY $E/score_list.py --list $L --pred-dir $E/results/qwen25vl_base_$P --prompt $P --report $E/reports/base_${P}_pp.md > /dev/null 2>&1 || echo "SCORE_FAILED $P"
  $PY $E/score_list.py --list $L --pred-dir $E/results/qwen25vl_base_$P --prompt $P --no-postprocess --report $E/reports/base_${P}_raw.md > /dev/null 2>&1
  echo "===== $P done $(date +%F_%T)"
done
echo "ALL_DONE $(date +%F_%T)"
