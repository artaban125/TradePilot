#!/bin/bash
# Qwen2.5-VL-7B 원본 + 스키마 v0.1 프롬프트(s01) 샘플 시험: 검증 문서 100건 (pdf_text)
set -u
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
T=members/jongho/vlm_test
PE=/data/dgu/miniconda3/envs/vlm-eval/bin/python
DEV=data/eval/tradepilot_dev_qwen
while pgrep -f run_qwen_prep.sh > /dev/null; do sleep 20; done     # v2/v3 비교가 끝날 때까지 대기
echo "===== sample s01 $(date +%T)"
$PE -W ignore $T/scripts/run_eval.py --model qwen25vl --prompt s01 --eval-dir $DEV \
    --out-dir $T/results/qwen25vl/dev_s01 --modes pdf_text > $T/logs/qwen_dev_s01.log 2>&1 || echo "SAMPLE_FAILED"
$PE $T/scripts/score_v01.py --eval-dir $DEV --out-dir $T/results/qwen25vl/dev_s01 --report $T/results/qwen25vl_dev_s01_s01.md > /dev/null
for p in v2 v3; do
  $PE $T/scripts/score_v01.py --eval-dir $DEV --out-dir $T/results/qwen25vl/dev_$p --report $T/results/qwen25vl_dev_${p}_s01.md > /dev/null
done
echo "SAMPLE_DONE $(date +%T)"
