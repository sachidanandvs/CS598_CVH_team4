# Working notes (history)

These are the day-by-day notes written while the project ran, in the order they were written. They are the detailed record behind `../04_what_we_tried_and_why.md` and `../05_results.md`: every probe, every number, every list of issues.

They are kept as written, with three edits: machine-specific paths were replaced by `<repo>` and `<home>`, internal addresses and account names were removed, and passages about the course report were taken out. They use the project's internal labels:

| Label | Meaning |
|---|---|
| v1 | theory → verify → predict loop per puzzle family (`version2/run.py --method v1`) |
| v2 | a plan that was never built; superseded by v3 |
| v3 | theories eliminate, pairwise duels decide; later the tie-break "Judge" |
| v4m, v4r | first describe → table → verify pipelines for MaRs-VQA and RAVEN |
| v5m | final MaRs-VQA system |
| v5b | final RAVEN system (tuned reference marks, no code mark) |
| v6 uniform / v6 pairs | RAVEN with untuned marks / with no marks |
| v7, generic | one system with one prompt set for both benchmarks (`probes/generic_2026-12-12/`) |
| `*_v7_predict_*` | predict-then-match: the v5m / v5b / v6 tables with a Predictor in place of the Verifier (`probes/improve_2026-12-12/`); unrelated to the generic v7 |
| conditions A0, A, Acot, D, C, C0, E, B | the text-only reasoning study on true attribute tables (`probes/reasoning_2026-12-12/`) |
| devA, devS, devC | RAVEN development sets (120 random, 53 single-shape) and the 247-item confirmation set |
| "the user" | the team member who directed the work; "rules" refers to the list in `../06_open_problems_and_next_steps.md` §6.1 |
| team method, `cs598_cvh` | the proposal's proposer-verifier loop and its code |
| symbolic, measuring tool | `cs598_cvh/symbolic/`, offline ground truth only |

Start with `00_HANDOFF_cs598_cogsense.md`: it is the index of the other files, with a one-line summary of each. File names carry the date they were written. The `.py`, `.txt` and `.patch` files are small tools and records from the first two days.

Some paths in these notes point at folders that are not part of the repository (`server/` contents, `Cognition-MLLM/`, `author-kit-CVPR2024-v2/`, the call cache).
