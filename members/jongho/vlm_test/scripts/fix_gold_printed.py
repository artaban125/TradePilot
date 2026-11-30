"""이미 만든 평가셋·학습셋의 gold_printed.json 을 고친 인쇄 확인 기준으로 다시 만든다 (원본 파일은 그대로 둔다).

문제: build_eval_set.py 의 인쇄 확인은 공백을 지운 PDF 텍스트에서 문장이 '연속으로' 나오는지만 봤다.
sidebar 레이아웃처럼 옆 열(Freight, Tax 줄) 글자가 문장 사이에 끼면 인쇄된 문장도 not_found 로 지워졌다.
수정: printed_report.json 에서 not_found 인 문자열 값만 score.interleaved 로 다시 확인해 살린다.

출력 (문서 폴더마다): gold_printed_v2.json, printed_report_v2.json
  python fix_gold_printed.py data/eval/tradepilot_eval_v2 data/eval/tradepilot_eval_v3 data/train/tradepilot_ft_v2
"""
import collections, copy, json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score import interleaved  # noqa: E402


def get(node, path):
    for k in path.split("."):
        node = node[int(k)] if isinstance(node, list) else node.get(k)
        if node is None:
            return None
    return node


def put(node, path, value):
    ks = path.split(".")
    for k in ks[:-1]:
        node = node[int(k)] if isinstance(node, list) else node[k]
    if isinstance(node, list):
        node[int(ks[-1])] = value
    else:
        node[ks[-1]] = value


def main():
    total = collections.Counter(); fixed = collections.Counter(); docs_changed = 0; examples = {}
    for root in sys.argv[1:]:
        for rep_f in sorted(Path(root).glob("*/*/*/printed_report.json")):
            d = rep_f.parent
            gold = json.loads((d / "gold.json").read_text(encoding="utf-8"))
            gp = json.loads((d / "gold_printed.json").read_text(encoding="utf-8"))
            rep = json.loads(rep_f.read_text(encoding="utf-8"))
            raw = (d / "pdf_text.txt").read_text(encoding="utf-8")
            layout = json.loads((d / "meta.json").read_text(encoding="utf-8")).get("layout")
            gp2, rep2, changed = copy.deepcopy(gp), dict(rep), False
            for path, st in rep.items():
                total[st] += 1
                if st != "not_found":
                    continue
                v = get(gold, path)
                if isinstance(v, str) and not re.fullmatch(r"-?[\d.,]+", v) and interleaved(v, raw):
                    put(gp2, path, v); rep2[path] = "printed_interleaved"; changed = True
                    key = (d.parent.name, re.sub(r"\.\d+", "[]", path), layout)
                    fixed[key] += 1; examples.setdefault(key, (d.name, v[:90]))
            docs_changed += changed
            (d / "gold_printed_v2.json").write_text(json.dumps(gp2, ensure_ascii=False, indent=1), encoding="utf-8")
            (d / "printed_report_v2.json").write_text(json.dumps(rep2, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"[{root}] done", flush=True)
    print("status counts (before):", dict(total))
    print("docs changed:", docs_changed)
    for k, n in sorted(fixed.items(), key=lambda x: -x[1]):
        print(f"{n:6d} {k} e.g. {examples[k]}")


if __name__ == "__main__":
    main()
