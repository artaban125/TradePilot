#!/bin/bash
# InternVL3-8B QLoRA 파인튜닝 전체 실행 (저장소 최상위에서, RTX 4090 1장)
#   nohup bash members/jongho/vlm_test/scripts/run_ft_pipeline.sh > members/jongho/vlm_test/logs/ft_pipeline.log 2>&1 &
# 1) [GPU] 원본 기준선: eval_v2 (처음 보는 발행사)   ||  [CPU] 학습 데이터 생성 (train split, 발행사별 최대 800건)
# 2) QLoRA 학습 (1 epoch)
# 3) 평가 (나) bf16 + 어댑터 병합, (가) 4비트 + 어댑터 — eval_v2 전체 방식 + eval_v3 pdf_text
# 4) 채점 (gold_printed)
# 각 단계는 이미 끝난 문서·결과를 건너뛰므로 중단 후 다시 실행해도 이어서 진행된다.
set -u
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
T=members/jongho/vlm_test
PE=/data/dgu/miniconda3/envs/vlm-eval/bin/python
PF=/data/dgu/miniconda3/envs/vlm-ft/bin/python
DATA=data/train/tradepilot_ft_v2
OUT=/data/dgu/models/internvl3-8b-qlora-v1
V2=data/eval/tradepilot_eval_v2
V3=data/eval/tradepilot_eval_v3
stage() { echo "===== STAGE $1 $(date +%F_%T)"; }

stage "1 baseline+data"
( $PE -W ignore $T/scripts/run_eval.py --model internvl3 --prompt v2 --eval-dir $V2/clean \
      --out-dir $T/results/internvl3/eval_v2_clean_v2 --modes pdf pdf_text &&
  $PE -W ignore $T/scripts/run_eval.py --model internvl3 --prompt v2 --eval-dir $V2/scan \
      --out-dir $T/results/internvl3/eval_v2_scan_v2 --modes scan ) > $T/logs/ft_baseline.log 2>&1 &
BASE=$!
if [ ! -f $DATA/train.jsonl ]; then
  $PE $T/scripts/build_eval_set.py --out $DATA --splits train --per-company 800 --seed 7 \
      --exclude $V3/manifest.jsonl > $T/logs/ft_build.log 2>&1 &&
  $PE $T/scripts/prepare_ft_data.py --src $DATA --val 150 >> $T/logs/ft_build.log 2>&1 || { echo "DATA_FAILED"; exit 1; }
fi
wait $BASE || echo "BASELINE_FAILED (계속 진행)"
echo "data: $(wc -l < $DATA/train.jsonl) train / $(wc -l < $DATA/val.jsonl) val"

stage "2 train"
if [ ! -d $OUT/final ]; then
  $PF -W ignore $T/scripts/train_qlora.py --data $DATA --out $OUT --epochs 1 \
      --eval-every 100 --save-every 100 --val-n 100 > $T/logs/ft_train.log 2>&1 || { echo "TRAIN_FAILED"; exit 1; }
fi

run() {  # $1 결과 이름, 나머지: run_eval.py 추가 옵션
  local name=$1; shift
  $PF -W ignore $T/scripts/run_eval.py --model internvl3 --prompt v2 --adapter $OUT/final "$@" --eval-dir $V2/clean \
      --out-dir $T/results/internvl3_ft/eval_v2_clean_$name --modes pdf pdf_text &&
  $PF -W ignore $T/scripts/run_eval.py --model internvl3 --prompt v2 --adapter $OUT/final "$@" --eval-dir $V2/scan \
      --out-dir $T/results/internvl3_ft/eval_v2_scan_$name --modes scan &&
  $PF -W ignore $T/scripts/run_eval.py --model internvl3 --prompt v2 --adapter $OUT/final "$@" --eval-dir $V3/clean \
      --out-dir $T/results/internvl3_ft/eval_v3_clean_$name --modes pdf_text
}
stage "3a eval merged bf16"
run merged --merge > $T/logs/ft_eval_merged.log 2>&1 || echo "EVAL_MERGED_FAILED"
stage "3b eval 4bit"
run 4bit --load-4bit > $T/logs/ft_eval_4bit.log 2>&1 || echo "EVAL_4BIT_FAILED"

stage "4 scoring"
R=$T/results
for s in clean scan; do
  $PE $T/scripts/score.py --eval-dir $V2/$s --out-dir $R/internvl3/eval_v2_${s}_v2 --gold-file gold_printed.json \
      --report $R/internvl3_eval_v2_${s}_v2_gold_printed.md > /dev/null
  for n in merged 4bit; do
    $PE $T/scripts/score.py --eval-dir $V2/$s --out-dir $R/internvl3_ft/eval_v2_${s}_$n --gold-file gold_printed.json \
        --report $R/internvl3_ft_eval_v2_${s}_${n}_gold_printed.md > /dev/null
  done
done
for n in merged 4bit; do
  $PE $T/scripts/score.py --eval-dir $V3/clean --out-dir $R/internvl3_ft/eval_v3_clean_$n --gold-file gold_printed.json \
      --report $R/internvl3_ft_eval_v3_clean_${n}_gold_printed.md > /dev/null
done
echo "PIPELINE_DONE $(date +%F_%T)"
