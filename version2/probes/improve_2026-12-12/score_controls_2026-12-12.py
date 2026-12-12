"""Scores for the 2026-12-12 report additions: Direct-T paired against Direct-G, Direct-T by MaRs panel arrangement,
Direct-T on the RAVEN hold-out split (devC), and the same-budget vote control on the MaRs-VQA test split.
    python score_controls_2026-12-12.py        (prints a table and one JSON line for the report script)"""
import json, math, random, os
B = __import__("os").environ["CS598_ROOT"]
O = B + '/version2/probes/improve_2026-12-12/out/'
key = {r['id']: r for r in map(json.loads, open(B + '/cs598_cvh/data/processed/key.jsonl'))}
g = lambda i: key[i]['gold']


def rows(path, idk='id'):
    out = {}
    for r in map(json.loads, open(path)):
        out.setdefault(r[idk], r)                      # first row per item wins (a resumed run may repeat an id)
    return out


def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f, k, (min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t) if t else 1.0)


def acc(d, ids):
    return 100 * sum(d[i] == g(i) for i in ids) / len(ids)


def pstr(p):
    if p >= 0.01:
        return f"{p:.2f}" if p >= 0.095 else f"{p:.3f}"
    e = math.floor(math.log10(p)); return f"${p / 10 ** e:.0f}\\times10^{{{e}}}$"


out = {}
# ---------------- MaRs-VQA test split
es = [json.loads(l) for l in open(B + '/version2/benches/vcog/mars480.jsonl')]
pid2v = {e['problem_id']: e['vcog_id'] for e in es}
cl = sorted({key[e['vcog_id']]['cluster'] for e in es}); dev = set(random.Random(0).sample(cl, 16))
test = [e['vcog_id'] for e in es if key[e['vcog_id']]['cluster'] not in dev]
dg = {pid2v[r['problem_id']]: r['direct']['answer'] for r in map(json.loads, open(B + '/version2/runs/vcog_mars480_v3/records.jsonl'))}
dt = {i: r['pred'] for i, r in rows(B + '/cs598_cvh/runs/vcog_mars480_direct/preds_direct.jsonl').items()}
ours = {i: r['answer'] for i, r in rows(B + '/version2/probes/improve_2026-12-11/out/mars_v5m_test.jsonl').items()}
print(f"MaRs test n={len(test)}: Direct-G {acc(dg, test):.1f}  Direct-T {acc(dt, test):.1f}  ours {acc(ours, test):.1f}")
print("  Direct-T vs Direct-G:", mcn([dt[i] == g(i) for i in test], [dg[i] == g(i) for i in test]))
for tag, f in (('V07', 'mars_vote_test_n42_t07.jsonl'), ('V10', 'mars_vote_test_n42_t10.jsonl')):
    if not os.path.exists(O + f):
        print('  missing', f); continue
    v = {i: r['pred'] for i, r in rows(O + f).items()}
    miss = [i for i in test if i not in v]
    if miss:
        print(f"  {f}: {len(miss)} items missing"); continue
    a = acc(v, test); out[tag] = f"{a:.1f}"
    vg = mcn([v[i] == g(i) for i in test], [dg[i] == g(i) for i in test])
    vt = mcn([v[i] == g(i) for i in test], [dt[i] == g(i) for i in test])
    ov = mcn([ours[i] == g(i) for i in test], [v[i] == g(i) for i in test])
    same = sum(v[i] == dt[i] for i in test)
    inv = sum(r['invalid'] for r in rows(O + f).values())
    print(f"  vote {tag}: {a:.1f}  vs Direct-G {vg}  vs Direct-T {vt}  ours vs vote {ov}  same answer as greedy Direct-T on {same}/{len(test)}; invalid samples {inv}")
    for d, nm in ((key, 'pd'), (key, 'md')):
        ids = [i for i in test if key[i]['distractor_type'] == nm]
        print(f"     {nm}: vote {acc(v, ids):.1f}")
    if tag == 'V07':
        out.update(V07NP=vg[0], V07NM=vg[1], V07P=pstr(vg[2]), OVNP=ov[0], OVNM=ov[1], OVP=pstr(ov[2]).strip('$'),
                   VOTEGAP=f"{acc(ours, test) - a:.1f}", VTNP=vt[0], VTNM=vt[1], VTP=f"{vt[2]:.2f}")
# ---------------- RAVEN hold-out (devC): Direct-T
f = B + '/cs598_cvh/runs/vcog_ravendevC_direct/preds_direct.jsonl'
if os.path.exists(f):
    h = {i: r['pred'] for i, r in rows(f).items()}
    cal = rows(B + '/version2/probes/improve_2026-12-11/out/raven_v5b_devC.jsonl', 'vcog_id')
    ids = list(cal); cov = [i for i in ids if cal[i]['route'] != 'judge']
    miss = [i for i in ids if i not in h]
    print(f"RAVEN hold-out: {len(ids)} items, covered {len(cov)}, Direct-T rows missing {len(miss)}; invalid answers {sum(h.get(i) is None for i in ids)}")
    if not miss:
        out.update(HDTALL=f"{acc(h, ids):.1f}", HDTCOV=f"{acc(h, cov):.1f}")
        c = {i: cal[i]['answer'] for i in ids}
        print(f"  Direct-T all {acc(h, ids):.1f}  covered {acc(h, cov):.1f} | calibrated all {acc(c, ids):.1f} covered {acc(c, cov):.1f}")
        print("  calibrated vs Direct-T (all):", mcn([c[i] == g(i) for i in ids], [h[i] == g(i) for i in ids]))
        for nm, ff in (('uniform', 'uniform_devC.jsonl'), ('none', 'pairs_devC.jsonl')):
            u = {i: r['answer'] for i, r in rows(O + ff, 'vcog_id').items()}
            print(f"  {nm} {acc(u, ids):.1f} vs Direct-T (all):", mcn([u[i] == g(i) for i in ids], [h[i] == g(i) for i in ids]))
print(json.dumps(out))
