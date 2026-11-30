#!/bin/bash
# Qwen2.5-VL-7B QLoRA 파인튜닝 전체 실행 (저장소 최상위에서, RTX 4090 1장)
#   P=s01 nohup bash members/jongho/vlm_test/scripts/run_qwen_ft_pipeline.sh > members/jongho/vlm_test/logs/qwen_ft_pipeline.log 2>&1 &
# 1) 원본 기준선: eval_v2 (처음 보는 발행사)
# 출력 형식: 팀 추출 스키마 v0.1 (schemas/, 프롬프트 s01)
# 2) QLoRA 학습 1 epoch (학습 데이터 tradepilot_ft_s01: sidebar 정답 누락을 고친 gold_printed_v2 → 스키마 v0.1)
# 3) 병합 → 4비트 경량화 모델 저장
# 4) 경량화 모델 평가: eval_v2 전체 방식 + eval_v3 pdf_text
# 5) 채점 (score_v01: 스키마 v0.1 정답, 스키마 위반 수) — 비교용으로 InternVL3 결과도 같은 정답으로 채점 (공통 칸 비교)
# 각 단계는 이미 끝난 결과를 건너뛰므로 중단 후 다시 실행해도 이어서 진행된다.
set -u
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
P=${P:-s01}
T=members/jongho/vlm_test
PE=/data/dgu/miniconda3/envs/vlm-eval/bin/python
PF=/data/dgu/miniconda3/envs/vlm-ft/bin/python
DATA=data/train/tradepilot_ft_s01
OUT=/data/dgu/models/qwen25vl-7b-qlora-s01
Q4=/data/dgu/models/qwen25vl-7b-qlora-s01-merged-4bit
V2=data/eval/tradepilot_eval_v2
V3=data/eval/tradepilot_eval_v3
R=$T/results
G=gold_printed_v2.json
stage() { echo "===== STAGE $1 $(date +%F_%T)"; }
echo "prompt $P"

stage "1 baseline"
{ $PE -W ignore $T/scripts/run_eval.py --model qwen25vl --prompt $P --eval-dir $V2/clean \
      --out-dir $R/qwen25vl/eval_v2_clean_$P --modes pdf pdf_text &&
  $PE -W ignore $T/scripts/run_eval.py --model qwen25vl --prompt $P --eval-dir $V2/scan \
      --out-dir $R/qwen25vl/eval_v2_scan_$P --modes scan; } > $T/logs/qwen_baseline.log 2>&1 || echo "BASELINE_FAILED (계속 진행)"

stage "2 train"
if [ ! -d $OUT/final ]; then
  $PF -W ignore $T/scripts/train_qlora.py --model qwen25vl --prompt $P --data $DATA --out $OUT --epochs 1 \
      --eval-every 100 --save-every 100 --val-n 100 > $T/logs/qwen_ft_train.log 2>&1 || { echo "TRAIN_FAILED"; exit 1; }
fi

stage "3 export"
if [ ! -f $Q4/export_info.json ]; then
  $PF -W ignore $T/scripts/export_4bit.py --model qwen25vl --adapter $OUT/final \
      --merged-out /data/dgu/models/qwen25vl-7b-qlora-s01-merged-bf16 --q4-out $Q4 > $T/logs/qwen_export.log 2>&1 \
      || { echo "EXPORT_FAILED"; exit 1; }
fi
du -sh $OUT/final $Q4

stage "4 eval 4bit model"
ev() { $PF -W ignore $T/scripts/run_eval.py --model qwen25vl --prompt $P --model-path $Q4 "$@"; }
{ ev --eval-dir $V2/clean --out-dir $R/qwen25vl_ft/eval_v2_clean_q4file --modes pdf pdf_text &&
  ev --eval-dir $V2/scan  --out-dir $R/qwen25vl_ft/eval_v2_scan_q4file  --modes scan &&
  ev --eval-dir $V3/clean --out-dir $R/qwen25vl_ft/eval_v3_clean_q4file --modes pdf_text; } \
  > $T/logs/qwen_ft_eval.log 2>&1 || echo "EVAL_FAILED"

stage "5 scoring"
sc() { $PE $T/scripts/score_v01.py --eval-dir $1 --out-dir $2 --gold-file $G --report $3 > /dev/null; }
for s in clean scan; do
  sc $V2/$s $R/qwen25vl/eval_v2_${s}_$P          $R/qwen25vl_eval_v2_${s}_${P}_s01.md
  sc $V2/$s $R/qwen25vl_ft/eval_v2_${s}_q4file   $R/qwen25vl_ft_eval_v2_${s}_q4file_s01.md
  sc $V2/$s $R/internvl3/eval_v2_${s}_v2         $R/internvl3_eval_v2_${s}_v2_s01.md
  sc $V2/$s $R/internvl3_ft/eval_v2_${s}_q4file  $R/internvl3_ft_eval_v2_${s}_q4file_s01.md
done
sc $V3/clean $R/qwen25vl_ft/eval_v3_clean_q4file  $R/qwen25vl_ft_eval_v3_clean_q4file_s01.md
sc $V3/clean $R/internvl3_ft/eval_v3_clean_q4file $R/internvl3_ft_eval_v3_clean_q4file_s01.md
sc $V3/clean $R/qwen25vl/eval_v3_clean_v2         $R/qwen25vl_eval_v3_clean_v2_s01.md
sc $V3/clean $R/internvl3/eval_v3_clean_v2        $R/internvl3_eval_v3_clean_v2_s01.md
echo "PIPELINE_DONE $(date +%F_%T)"
