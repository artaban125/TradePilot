#!/bin/bash
# ③ 병합 후 4비트 저장 모델 만들기 + 평가 (저장소 최상위에서)
#   nohup bash members/jongho/vlm_test/scripts/run_export_4bit.sh > members/jongho/vlm_test/logs/export_4bit.log 2>&1 &
set -u
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
T=members/jongho/vlm_test
PE=/data/dgu/miniconda3/envs/vlm-eval/bin/python
PF=/data/dgu/miniconda3/envs/vlm-ft/bin/python
M=/data/dgu/models
Q4=$M/internvl3-8b-qlora-v1-merged-4bit
V2=data/eval/tradepilot_eval_v2
V3=data/eval/tradepilot_eval_v3
R=$T/results
stage() { echo "===== STAGE $1 $(date +%F_%T)"; }

stage "1 export"
if [ ! -f $Q4/export_info.json ]; then
  $PF -W ignore $T/scripts/export_4bit.py --adapter $M/internvl3-8b-qlora-v1/final \
      --merged-out $M/internvl3-8b-qlora-v1-merged-bf16 --q4-out $Q4 || { echo "EXPORT_FAILED"; exit 1; }
fi
du -sh $M/internvl3-8b-qlora-v1-merged-bf16 $Q4

stage "2 eval"
ev() { $PF -W ignore $T/scripts/run_eval.py --model internvl3 --prompt v2 --model-path $Q4 "$@"; }
{ ev --eval-dir $V2/clean --out-dir $R/internvl3_ft/eval_v2_clean_q4file --modes pdf pdf_text &&
  ev --eval-dir $V2/scan  --out-dir $R/internvl3_ft/eval_v2_scan_q4file  --modes scan &&
  ev --eval-dir $V3/clean --out-dir $R/internvl3_ft/eval_v3_clean_q4file --modes pdf_text; } \
  > $T/logs/export_4bit_eval.log 2>&1 || echo "EVAL_FAILED"

stage "3 scoring"
for s in clean scan; do
  $PE $T/scripts/score.py --eval-dir $V2/$s --out-dir $R/internvl3_ft/eval_v2_${s}_q4file --gold-file gold_printed.json \
      --report $R/internvl3_ft_eval_v2_${s}_q4file_gold_printed.md > /dev/null
done
$PE $T/scripts/score.py --eval-dir $V3/clean --out-dir $R/internvl3_ft/eval_v3_clean_q4file --gold-file gold_printed.json \
    --report $R/internvl3_ft_eval_v3_clean_q4file_gold_printed.md > /dev/null
echo "EXPORT_DONE $(date +%F_%T)"
