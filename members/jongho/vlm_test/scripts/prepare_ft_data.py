"""파인튜닝 학습 목록 만들기: build_eval_set.py 로 만든 문서 폴더 → train.jsonl / val.jsonl.

- 정답: gold_printed.json 을 추출 프롬프트의 JSON 형식으로 변환 (score.py 채점 규칙과 같은 기준)
- 입력 방식: clean 문서는 pdf_text(2/3) 또는 pdf(1/3), scan 문서는 scan
- 검증: 변환한 정답을 score.py 로 채점해 모든 문서가 100%인지 확인 (아니면 중단)

사용법 (저장소 최상위에서):
  python members/jongho/vlm_test/scripts/prepare_ft_data.py --src data/train/tradepilot_ft_v1 --val 150
"""
import argparse, json, random, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score  # noqa: E402
import schema_v01  # noqa: E402

TEXT_KEYS = ("notes", "instructions", "payment_instructions")


def to_target(g, pdf_text):
    """gold(_printed).json → 프롬프트 스키마 JSON (인쇄되지 않은 값은 null)."""
    dates, extra, refs, parties = g.get("dates") or {}, g.get("extra") or {}, g.get("refs") or {}, g.get("parties") or {}

    def party(k):
        p = parties.get(k)
        if not p or not p.get("name"):
            return None
        a = p.get("address") or {}
        return {"name": p.get("name"), "city": a.get("city"), "country": a.get("country")}

    def text(v):  # score.gold_fields 와 같은 규칙: PDF 에 인쇄된 문장만
        return v if score.text_printed(v, pdf_text) else None

    totals = g.get("totals") or {}
    t = {k: (totals.get(k) if score.printed(f"totals.{k}", pdf_text) else None) for k in score.TOTAL_KEYS}
    items = [{"sku": it.get("sku"), "description": it.get("description"), "quantity": it.get("quantity"),
              "unit_price": it.get("unit_price"),
              "discount_rate": it.get("discount_rate") if it.get("discount_rate") is not None else "0.00",
              "line_total": it.get("line_total")} for it in g.get("items") or []]
    return {"doc_type": g.get("doc_type"), "number": g.get("number"), "issue_date": g.get("issue_date"),
            "due_date": dates.get("due_date"), "delivery_date": dates.get("delivery_date"),
            "currency": g.get("currency"),
            "parties": {k: party(k) for k in score.PARTIES},
            "items": items, "totals": t,
            "payment_terms": extra.get("payment_terms"),
            "payment_instructions": text(extra.get("payment_instructions")),
            "instructions": text(extra.get("instructions")),
            "carrier": refs.get("carrier"), "notes": text(g.get("notes"))}


def self_score(target, g, pdf_text):
    gf, gitems = score.gold_fields(g, pdf_text)
    pf, pitems = score.pred_fields(target)
    checks = [(k, gf[k], pf.get(k)) for k in gf]
    for gi, pi in score.match_items(gitems, pitems):
        for k in score.ITEM_KEYS:
            if gi.get(k) is not None:
                checks.append((f"items.{k}", gi.get(k), pi.get(k)))
    bad = [(k, gv, pv) for k, gv, pv in checks if score.norm(k, gv) != score.norm(k, pv)]
    return len(checks), bad


def v01_consistency(old, new, dt):
    """v0.1 정답이 기존 형식 정답과 공통 칸에서 같은 값인지 (변환 실수 확인)."""
    of, _, _ = schema_v01.flatten({**old, "parties": old["parties"]}, dt)
    nf, ni, _ = schema_v01.flatten(new, dt)
    bad = [k for k in of if not k.startswith(("bank.", "other_fields.", "requested_by")) and k in nf
           and schema_v01.norm(k, of[k]) != schema_v01.norm(k, nf[k])]
    for a, b in zip(old["items"], ni):
        bad += [f"items.{k}" for k in ("sku", "description", "quantity", "unit_price", "discount_rate", "line_total")
                if schema_v01.norm(k, a.get(k)) != schema_v01.norm(k, b.get(k))]
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="build_eval_set.py 출력 폴더 (clean/, scan/)")
    ap.add_argument("--gold-file", default="gold_printed.json")
    ap.add_argument("--val", type=int, default=150, help="검증 손실용 건수 (문서 종류·방식 섞어서)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out-dir", help="train.jsonl / val.jsonl 을 쓸 폴더 (기본: --src)")
    ap.add_argument("--schema", choices=["old", "v01"], default="old",
                    help="정답 형식: old(기존 VLM 테스트 형식) / v01(팀 추출 스키마 v0.1, schemas/)")
    a = ap.parse_args()
    src, rng = Path(a.src), random.Random(a.seed)
    dst = Path(a.out_dir or a.src); dst.mkdir(parents=True, exist_ok=True)

    rows, n_checks, failures = [], 0, []
    for s in ["clean", "scan"]:
        for ddir in sorted((src / s).glob("*/*")):
            if not ddir.is_dir():
                continue
            g = json.loads((ddir / a.gold_file).read_text(encoding="utf-8"))
            pdf_text = (ddir / "pdf_text.txt").read_text(encoding="utf-8")
            target = to_target(g, pdf_text)
            n, bad = self_score(target, g, pdf_text)
            n_checks += n
            meta = json.loads((ddir / "meta.json").read_text(encoding="utf-8"))
            if a.schema == "v01":
                new = schema_v01.to_v01(g, pdf_text, meta)
                bad = bad + v01_consistency(target, new, g["doc_type"])
                errs = schema_v01.validate(new)
                if errs:
                    bad = bad + [("schema", e) for e in errs]
                target = new
            if bad:
                failures.append((str(ddir), bad[:3]))
            mode = "scan" if s == "scan" else ("pdf_text" if rng.random() < 2 / 3 else "pdf")
            rows.append({"doc_dir": str(ddir), "type": ddir.parent.name, "doc_id": ddir.name, "mode": mode,
                         "company": meta["company"], "layout": meta["layout"],
                         # 한 줄 JSON: 들여쓰기 토큰이 없어 출력이 짧아지고 추론 시간도 줄어든다
                         "target": json.dumps(target, ensure_ascii=False)})
    print(f"문서 {len(rows)}건, 채점 칸 {n_checks}개, 정답 변환 불일치 문서 {len(failures)}건")
    for f in failures[:10]:
        print("  MISMATCH", f)
    if failures:
        sys.exit("정답 변환이 score.py 기준과 다릅니다. 중단합니다.")

    rng.shuffle(rows)
    val, train = rows[: a.val], rows[a.val:]
    for name, part in (("train", train), ("val", val)):
        with open(dst / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in part:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    import collections
    print("train", len(train), dict(collections.Counter((r["type"], r["mode"]) for r in train)))
    print("val", len(val), dict(collections.Counter((r["type"], r["mode"]) for r in val)))


if __name__ == "__main__":
    main()
