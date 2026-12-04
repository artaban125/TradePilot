"""용어 적중률 — 처음 보는 문서(평가·용어집 보강에 쓰지 않은 정답 JSON)에서 조건·단위·국가 칸이 용어집·코드표로 풀리는 비율.
CPU 만 쓴다. 저장소 최상위에서:  python members/knlee/glossary_eval/hit_rate.py [코드 폴더(기본: 저장소)]
결과: 묶음별 적중률, 못 찾은 값, 처음 보는 표현, 찾은 용어 전체(문맥 포함, 오매칭 확인용). 작성: 이규남 2026-12-04"""
import sys, os, json, re, collections as C, datetime as dt, random
from pathlib import Path
B = Path.cwd(); T = Path(sys.argv[1]) if len(sys.argv) > 1 else B
os.environ.update(TRADEPILOT_ROOT=str(T), TP_MODE='mock')
sys.path.insert(0, str(T / 'backend/src'))
from retrieval import Retriever, norm_path
R = Retriever(); print('규칙 수', len(R.rules), '용어 수', len(R.terms)); day = dt.date(2024, 10, 14)
used = set()
for f in ('members/jongho/vlm_test/eval_v4/data/eval_v4_dev.jsonl', 'members/knlee/vlm_ft/logs/unseen100.jsonl'):
    used |= {json.loads(l)['doc_dir'] for l in open(B / f, encoding='utf-8') if l.strip()}
SETS = [('AI Hub test', 'data/aihub_commercial_invoice/ft/test.jsonl'), ('AI Hub test_unseen', 'data/aihub_commercial_invoice/ft/test_unseen.jsonl'),
        ('합성 발주서 test_unseen', 'data/synth_po_v1/ft/test_unseen.jsonl')]
COND = {'payment_terms', 'trade.payment_method', 'other_fields.delivery_terms', 'trade.incoterms.rule'}
allT = C.Counter(); ex = {}; tm = []
for lab, f in SETS:
    rows = [json.loads(l) for l in open(B / f, encoding='utf-8') if l.strip()]
    rows = [r for r in rows if r.get('doc_dir') not in used]
    tot, hit, miss, unm = C.Counter(), C.Counter(), C.Counter(), C.Counter(); err = 0; tmpl = C.Counter()
    for r in rows:
        g = json.loads(r['target']); tmpl[r.get('template') or '?'] += 1
        try:
            import time; s = time.time(); o = R.retrieve(g, [], day); tm.append(time.time() - s)
        except Exception as e:
            err += 1; continue
        has = {t['path'] for t in o['terms']}
        for x in o['fields']:
            p = norm_path(x['path'])
            k = '조건' if p in COND else '단위' if p == 'items[].unit' else '국가' if re.fullmatch(r'parties\.[^.]+\.country', p) else None
            if k:
                ok = x['method'] == 'code_table' or x['path'] in has
                tot[k] += 1; hit[k] += ok
                if not ok: miss[k, p, str(x['raw'])] += 1
        for u in o.get('unmatched') or []: unm[str(u)] += 1
        for t in o['terms']:
            k = (norm_path(t['path']) if not t['path'].startswith('other_fields') else 'other_fields', t['matched'].lower(), t['ko'], t['id'])
            allT[k] += 1
            if k not in ex:
                v = [x['raw'] for x in o['fields'] if x['path'] == t['path']]
                ex[k] = str(v[0])[max(0, t['start'] - 40): t['end'] + 40].replace('\n', ' / ') if v else ''
    print(f'\n## {lab}: 문서 {len(rows)} (양식 {dict(tmpl)}) 오류 {err}')
    T, H = sum(tot.values()), sum(hit.values())
    for k in sorted(tot): print(f'  {k}: {hit[k]}/{tot[k]} = {100*hit[k]/tot[k]:.1f}%')
    print(f'  합계: {H}/{T} = {100*H/T:.1f}%')
    print('  못 찾음(종류):', len(miss)); [print('   ', n, k) for k, n in miss.most_common(30)]
    print('  처음 보는 표현(unmatched) 종류', len(unm), '| 상위', unm.most_common(25))
print(f'\n평균 {1000*sum(tm)/len(tm):.1f}ms, 최대 {1000*max(tm):.1f}ms')
print('\n=== 찾은 용어 (단위 제외)', len([k for k in allT if k[0] != 'items[].unit']))
for k, v in sorted(allT.items(), key=lambda x: (x[0][0], -x[1])):
    if k[0] != 'items[].unit': print(v, ' | '.join(k), '<<', ex[k])
