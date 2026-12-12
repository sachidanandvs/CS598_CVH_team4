# Feasibility: measured attributes + code rule search on CogSense RAVEN (2026-12-10)

Code: `cs598_cvh/symbolic/`
- `perceive.py`: classical image measurement, no model.
- `solver.py`: rule search and option matching.
- `run_feasibility.py`: measured-attribute run.
- `run_vlm_reader.py`: Qwen3-VL reads the attributes instead.

How it works:
1. **Measure each panel** (8 cells and 8 options) with scipy/skimage:
   - shapes: ink mask, filled; in grid layouts each slot is segmented on its own;
   - type from the fill ratio area/(pi R^2), with the radial-profile corner count deciding pentagon vs hexagon;
   - size from the circumradius, quantised to 6 levels with a per-layout scale read from unlabeled size histograms;
   - colour from the shape's core, matched to RAVEN's 10 grey levels;
   - position: slot index; number: count.
2. **Search the rules in code.** For each attribute, try RAVEN's row-wise grammar: constant, progression ±1/±2, arithmetic (a ± b ± k; union/difference for positions), distribute-three. Keep every rule that holds exactly on rows 1 and 2.
3. **Match options.** Each option scores one point per constrained attribute whose value is among the predictions. A unique top option is the answer. On a tie, use direct's answer if it is among the tied options, otherwise a seeded random tied option.

Development used only the 15 pilot RAVEN items. Fixes made on pilot items:
- the leaked-mask edge line;
- per-slot segmentation;
- fill-ratio typing;
- core colour.

The 154 held-out items were run with v1 (frozen before any pilot fix) and again with v2 (after the pilot-motivated fixes).

| split | layout | n | unique top | unique & correct | gold in best set | acc | direct |
|---|---|---|---|---|---|---|---|
| held-out v1 | all | 154 | 113 | 113 | 100% | 89.6% | 39.0% |
| held-out v2 | all | 154 | 133 | 133 | 100% | **94.2%** | 39.0% |
| held-out v2 | center_single | 53 | 51 | 51 | 100% | 96.2% | 24.5% |
| held-out v2 | distribute_four | 55 | 54 | 54 | 100% | 100% | 40.0% |
| held-out v2 | distribute_nine | 46 | 28 | 28 | 100% | 84.8% | 54.3% |
| pilot v2 | all | 15 | 11 | 11 | 100% | 86.7% | 46.7% |

- All 169 RAVEN items (v2): about 158/169 = 93.5%.
- Hybrid estimate for Fluid-276 (code on RAVEN, direct on PGM and MaRs): (158 + 17 + 0)/276 ≈ 63%, against direct 30.4%.

## Model reading (Qwen3-VL-8B, JSON schema output, 15 pilot items)
- Same rule search with model-read attributes: acc 46.7%, equal to direct.
- Only 2 of 15 puzzles had a unique top option. In practice it falls back to direct.

Agreement of the model's reading with the image measurement, per panel:

| layout | number | position | type | size | color |
|---|---|---|---|---|---|
| center_single | 100 | 100 | 100 | 13.8 | 37.5 |
| distribute_four | 100 | 92.5 | 96.2 | 32.5 | 28.8 |
| distribute_nine | 88.8 | 50.0 | 76.2 | 17.5 | 17.5 |

**Conclusion.** The bottleneck is perception of fine attributes (size and shade levels, and positions in 3x3 layouts). The reasoning is not the bottleneck: once attributes are measured, a 60-line rule search solves about 94% of RAVEN.

## Caveats
- RAVEN-specific: the measurement and the rule grammar are hand-built for RAVEN's renderer. It does not cover PGM (94), MaRs (13) or the other CogSense families.
- For RAVEN the model is barely used (only for tie-breaks), so this is tool-augmented, not model reasoning.
- Remaining errors are mostly 3x3 layouts: one misread small shape breaks an exact rule. A tolerant match is the next fix.

Side fix: `src/llm.py` cache temp file is now unique per thread. Identical concurrent requests raced on the same `.tmp` file.
