# RAVEN: untuned references and no references (2026-12-12)

Status: **both variants frozen and run once on RAVEN-140 and on the 247-item confirmation set (devC). Issues in §4; nothing was changed after the test runs.**

User decisions this morning: the reported calibrated system is the one without the code mark (63.6%); build and report (1) one evenly spaced, untuned set of references and (2) a version with no drawn references, next to it.

Code: `version2/probes/improve_2026-12-12/raven_v6.py` (development), frozen copy `raven_v6_frozen_2026-12-12.py` (read-only; `PERC=uniform` or `PERC=pairs`), `raven_v6_check.py` (order agreement with measured values), `raven_v6_report.py` (scores by route), `pairs_tally_explore.py`. Outputs in `out/`. Route, cut-outs, Reader, Verifiers (no code mark), Selector and Judge are imported unchanged from the frozen v5b script; only the size and shade reading differs.

## 1. The two variants

| Variant | Size | Shade | Table value |
|---|---|---|---|
| Uniform references (`PERC=uniform`, ladder fixed before any run) | the v5b ring questions with nine rings at 5%, 10%, ..., 45% of the sub-panel side, the same for every layout and component | the v5b grey question with nine greys at 255 x k / 10 | number of the largest ring passed; number of greys the patch is darker than |
| No references (`PERC=pairs`) | all 120 pairs of the 16 sub-panels of a component, both display orders, "In which panel is the shape larger?" (the v4r Comparer) | the two centre patches edge to edge, "Which half is darker?" | rank level from the v4r tally (support > 0.75 above, < 0.25 below, else same) |

## 2. Development (devA + devS, 115 routed puzzles; 173 in all)

| Variant | routed 115 | all 173 |
|---|---|---|
| calibrated references (v5b) | 85.2 | 69.9 |
| **uniform ladder (frozen)** | **68.7** | 59.0 |
| uniform ladder shifted by half a step (sensitivity) | 68.7 | 59.0 |
| uniform, values renumbered by rank within the puzzle | 63.5 | 55.5 |
| uniform, general Verifier only | 61.7 | 54.3 |
| **no references (frozen)** | **38.3** | 38.7 |
| no references, general Verifier only | 38.3 | 38.7 |
| no references, size wording "smallest circle that fits round each shape" (devS only, 49 routed) | 40.8 (against 36.7) | – |

Order agreement with measured values (two panels of a puzzle: smaller / same / larger):

| | calibrated | uniform | none |
|---|---|---|---|
| size, panels of the same level | 98.0 | 84.1 | 50.2 |
| size, one level apart | 98.0 | 98.7 | 82.4 |
| shade, panels of the same level | 100.0 | 97.6 | 99.7 |
| shade, one level apart | 99.6 | 99.6 | 98.9 |
| whole size column right | 152 / 169 | 52 / 169 | 3 / 169 |
| whole shade column right | 150 / 151 | 127 / 151 | 142 / 151 |

Other tally thresholds for the pairwise size answers do not help (at most 4 of 56 size columns right on devS).

## 3. Test runs (one run each of the frozen script)

| RAVEN-140 | n | direct | team direct | calibrated | **uniform** | **none** |
|---|---|---|---|---|---|---|
| **all** | 140 | 42.9 | 51.4 | 63.6 | **52.9** | **46.4** |
| single shape | 14 | 35.7 | 57.1 | 85.7 | 64.3 | 50.0 |
| top + bottom | 21 | 42.9 | 57.1 | 85.7 | 71.4 | 57.1 |
| left + right | 22 | 45.5 | 45.5 | 86.4 | 59.1 | 54.5 |
| outer + inner | 17 | 35.3 | 47.1 | 70.6 | 52.9 | 35.3 |
| four routed layouts | 74 | 40.5 | 51.4 | 82.4 | 62.2 | 50.0 |
| Judge route | 66 | 45.5 | 51.5 | 42.4 | 42.4 | 42.4 |

Exact McNemar (fixes / breaks): uniform vs direct 35 / 21, p = 0.081; vs team direct 29 / 27, p = 0.89; vs calibrated 7 / 22, p = 0.0081. None vs direct 30 / 25, p = 0.59; vs team direct 23 / 30, p = 0.41; vs calibrated 7 / 31, p = 0.00012. Uniform vs none 22 / 13, p = 0.18.

Confirmation set (devC, 247): calibrated 66.0, uniform 55.1 (vs direct 73 / 25, p = 1.3e-06), none 44.9 (vs direct 57 / 34, p = 0.021), direct 35.6. Routed 131: 86.3 / 65.6 / 46.6 against 35.1.

## 4. Issues (not fixed)

1. **About half of the RAVEN gain rests on calibration to the renderer.** On the routed layouts the gain over direct is 41.9 points with calibrated references, 21.7 with the uniform ladder and 9.5 with none. My estimate before the runs ("about 3 points") was wrong; it came from a weak 75-puzzle set.
2. **Uniform ladder: same-size shapes of different types get different values** when a rung falls next to a size level (ring at 15% against shapes of 16%). A half-step shift gives the same development score, so it is not one unlucky placement.
3. **No references: size comparison across shape types has no stable meaning for the model.** Shade by pairs is as good as with calibrated greys.
4. **On RAVEN-140 neither reduced variant is reliably above direct** (p = 0.08 and 0.59); on the 247-item confirmation set both are. Team-prompt direct was not run on devC.
5. **RAVEN-140 has now been run with five frozen systems** (v3, v4r, v5b, the code-mark variant, and these two) and devC with three. All are reported.
6. The no-mark arithmetic Verifier is a weak discriminator (see the addendum of the v5b test write-up).
7. Cached reruns are slow (about 40 cache hits per second) because PNG encoding is behind one lock in `agentic/llm.py`.

## 5. How to reproduce

```
cd CS598_cvh/version2
CMD="../improve_2026-12-12/raven_v6_frozen_2026-12-12.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 ../improve_2026-12-12/out/uniform_test140.jsonl h100a" \
  PERC=uniform LADDER=T BOOK=count VERIFIER=arith_plain QSIZE=larger sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch     # PERC=pairs for the other variant
python probes/improve_2026-12-12/raven_v6_report.py test140     # or devC
```
