"""평가 목록의 정답(target)에도 같은 키 동의어 정리를 적용한 사본을 만든다 (정답·예측 양쪽 표기 통일).

  python members/knlee/vlm_ft/syn_list.py <목록.jsonl> <정리된 목록.jsonl>
"""
import json, sys, collections
sys.path.insert(0, "members/knlee/vlm_ft")
from key_synonyms import normalize_keys, snake
src, dst = sys.argv[1], sys.argv[2]
c = collections.Counter(); out = []
for l in open(src, encoding="utf-8"):
    r = json.loads(l); g = json.loads(r["target"])
    for a, b in normalize_keys(g): c[f"{r['source']}: {snake(a)} → {b}"] += 1
    r["target"] = json.dumps(g, ensure_ascii=False); out.append(json.dumps(r, ensure_ascii=False))
open(dst, "w", encoding="utf-8").write("\n".join(out) + "\n")
print(src, dict(c))
