"""Scores for the predict-then-match variant (v7) against the reported Verifier pipeline and the direct baselines.
    python score_predict_2026-12-12.py"""
import json, math, random, os
B = __import__("os").environ["CS598_ROOT"]
O = B + '/version2/probes/improve_2026-12-12/out/'; O11 = B + '/version2/probes/improve_2026-12-11/out/'
key = {r['id']: r for r in map(json.loads, open(B + '/cs598_cvh/data/processed/key.jsonl'))}
g = lambda i: key[i]['gold']


def rows(path, idk='id'):
    out = {}
    for r in map(json.loads, open(path)):
        out.setdefault(r[idk], r)
    return out


def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f, k, (min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t) if t else 1.0)


def acc(d, ids):
    return 100 * sum(d.get(i) == g(i) for i in ids) / len(ids)


def cmp(name, a, b, ids):
    f, k, p = mcn([a.get(i) == g(i) for i in ids], [b.get(i) == g(i) for i in ids])
    print(f"      vs {name}: n+ {f}  n- {k}  p {p:.2g}")


# ---------------- MaRs-VQA test
es = [json.loads(l) for l in open(B + '/version2/benches/vcog/mars480.jsonl')]
pid2v = {e['problem_id']: e['vcog_id'] for e in es}
cl = sorted({key[e['vcog_id']]['cluster'] for e in es}); dev = set(random.Random(0).sample(cl, 16))
test = [e['vcog_id'] for e in es if key[e['vcog_id']]['cluster'] not in dev]
dg = {pid2v[r['problem_id']]: r['direct']['answer'] for r in map(json.loads, open(B + '/version2/runs/vcog_mars480_v3/records.jsonl'))}
dt = {i: r['pred'] for i, r in rows(B + '/cs598_cvh/runs/vcog_mars480_direct/preds_direct.jsonl').items()}
ver = {i: r['answer'] for i, r in rows(O11 + 'mars_v5m_test.jsonl').items()}
f = O + 'mars_v7_predict_test.jsonl'
if os.path.exists(f):
    R = rows(f); pr = {i: r['answer'] for i, r in R.items()}
    miss = [i for i in test if i not in pr]
    print(f"MaRs-VQA test ({len(test)} items; missing {len(miss)}): predict-then-match {acc(pr, test):.1f} | Verifier {acc(ver, test):.1f} | Direct-G {acc(dg, test):.1f} | Direct-T {acc(dt, test):.1f}")
    if not miss:
        for nm in ('pd', 'md'):
            ids = [i for i in test if key[i]['distractor_type'] == nm]
            print(f"   {nm}: predict {acc(pr, ids):.1f}  Verifier {acc(ver, ids):.1f}")
        cmp('Direct-G', pr, dg, test); cmp('Direct-T', pr, dt, test)
        f2, k2, p2 = mcn([ver[i] == g(i) for i in test], [pr[i] == g(i) for i in test]); print(f"      Verifier vs predict: n+ {f2}  n- {k2}  p {p2:.2g}")
        cols = [v['predicted_is_an_option_value'] for i in test for v in R[i]['support'].values()]
        print(f"   predicted value equals one of the option values in {100 * sum(cols) / len(cols):.0f}% of {len(cols)} columns; puzzles with ties sent to the Judge {sum(len(R[i]['tied']) > 1 for i in test)}; "
              f"exactly one option matches every predicted value {sum(len(R[i]['all_match']) == 1 for i in test)} (right {sum(R[i]['all_match'] == [g(i)] for i in test)})")

# ---------------- RAVEN test and hold-out
for split, bench, v3, dfile in (('test140', 'raven140', 'vcog_raven140_v3', B + '/cs598_cvh/runs/vcog_raven140_direct/preds_direct.jsonl'),
                                ('devC', 'raven_devC', 'vcog_ravendevC_v3', B + '/cs598_cvh/runs/vcog_ravendevC_direct/preds_direct.jsonl')):
    es = [json.loads(l) for l in open(f'{B}/version2/benches/vcog/{bench}.jsonl')]
    pid2v = {e['problem_id']: e['vcog_id'] for e in es}; ids = [e['vcog_id'] for e in es]
    dg = {pid2v[r['problem_id']]: r['direct']['answer'] for r in map(json.loads, open(f'{B}/version2/runs/{v3}/records.jsonl'))}
    dt = {i: r['pred'] for i, r in rows(dfile).items()}
    for perc, vfile in (('calibrated', O11 + ('raven_v5b_test140.jsonl' if split == 'test140' else 'raven_v5b_devC.jsonl')),
                        ('uniform', O + f'uniform_{split}.jsonl')):
        f = O + f'raven_v7_predict_{perc}_{split}.jsonl'
        if not os.path.exists(f):
            print('missing', f); continue
        R = rows(f, 'vcog_id'); pr = {i: r['answer'] for i, r in R.items()}
        V = rows(vfile, 'vcog_id'); ver = {i: r['answer'] for i, r in V.items()}
        miss = [i for i in ids if i not in pr]
        cov = [i for i in ids if i in R and R[i]['route'] != 'judge']
        print(f"RAVEN {split} {perc} ({len(ids)} items; missing {len(miss)}; covered {len(cov)}): predict-then-match {acc(pr, ids):.1f} (covered {acc(pr, cov):.1f}) | "
              f"Verifier {acc(ver, ids):.1f} (covered {acc(ver, cov):.1f}) | Direct-G {acc(dg, ids):.1f} | Direct-T {acc(dt, ids):.1f}")
        if not miss:
            cmp('Direct-G', pr, dg, ids); cmp('Direct-T', pr, dt, ids)
            f2, k2, p2 = mcn([ver[i] == g(i) for i in ids], [pr[i] == g(i) for i in ids]); print(f"      Verifier vs predict: n+ {f2}  n- {k2}  p {p2:.2g}")
            cols = [x for i in cov for x in R[i]['pred_in_options'].values()]
            print(f"   predicted value equals one of the option values in {100 * sum(cols) / max(1, len(cols)):.0f}% of {len(cols)} columns")
            for att in ('type', 'size', 'shade'):
                ok = n = 0
                for i in cov:
                    for k, v in R[i]['pred'].items():
                        if k.endswith(att):
                            n += 1; ok += (v == R[i]['table'][k][g(i)])
                if n: print(f"      {att}: predicted value equals the correct option's table value in {100 * ok / n:.0f}% of {n} columns")
