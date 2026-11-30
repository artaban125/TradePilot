#!/bin/bash
# Qwen2.5-VL-7B 파인튜닝 준비: (1) 시험 학습 3스텝 (2) 프롬프트 v2 vs v3 비교 (학습·평가에 쓰지 않는 검증 문서 100건, pdf_text)
#   nohup bash members/jongho/vlm_test/scripts/run_qwen_prep.sh > members/jongho/vlm_test/logs/qwen_prep.log 2>&1 &
set -u
export HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false
T=members/jongho/vlm_test
PE=/data/dgu/miniconda3/envs/vlm-eval/bin/python
PF=/data/dgu/miniconda3/envs/vlm-ft/bin/python
DATA=data/train/tradepilot_ft_v3
DEV=data/eval/tradepilot_dev_qwen   # val.jsonl 의 clean 문서 100건 (링크)
while pgrep -f run_v3_po_v1.sh > /dev/null; do sleep 30; done   # 앞 작업(InternVL3 v1 발주서) 끝날 때까지 대기

echo "===== smoke $(date +%T)"
$PF -W ignore $T/scripts/train_qlora.py --model qwen25vl --prompt v3 --data $DATA --out /data/dgu/models/smoke_qwen \
    --max-steps 3 --eval-every 3 --save-every 3 --val-n 4 > $T/logs/qwen_smoke.log 2>&1 && echo SMOKE_OK || { echo SMOKE_FAILED; exit 1; }

echo "===== dev set $(date +%T)"
$PE - <<PY
import json, os
from pathlib import Path
rows = [json.loads(l) for l in open("$DATA/val.jsonl")]
rows = [r for r in rows if "/clean/" in r["doc_dir"]][:100]
for r in rows:
    d = Path("$DEV") / r["type"] / r["doc_id"]; d.parent.mkdir(parents=True, exist_ok=True)
    if not d.exists(): os.symlink(os.path.abspath(r["doc_dir"]), d)
print("dev docs", len(rows))
PY
for p in v2 v3; do
  echo "===== dev $p $(date +%T)"
  $PE -W ignore $T/scripts/run_eval.py --model qwen25vl --prompt $p --eval-dir $DEV \
      --out-dir $T/results/qwen25vl/dev_$p --modes pdf_text > $T/logs/qwen_dev_$p.log 2>&1 || echo "DEV_FAILED $p"
  $PE $T/scripts/score.py --eval-dir $DEV --out-dir $T/results/qwen25vl/dev_$p --gold-file gold_printed_v2.json \
      --report $T/results/qwen25vl_dev_${p}_gold_printed_v2.md > /dev/null
done
echo "PREP_DONE $(date +%T)"
