# Visual matrix puzzles with one small vision-language model working as several agents

CS598 course project (University of Illinois Urbana-Champaign), proposal title *"Can an Independent Verifier Improve Visual Matrix Reasoning?"*

**Question.** Does a vision-language model solve 3×3 matrix puzzles better when it works as several agents with separate jobs than when it answers in one call?

**Setting.** One open model, Qwen3-VL-8B-Instruct, no fine-tuning, no other model. Two test sets from VCog-Bench: MaRs-VQA (4 options) and RAVEN (8 options).

**Answer so far.**
- *Reasoning.* Given correct attribute values as text, the model solves 84–97 % of RAVEN puzzles when it checks one attribute and one candidate at a time, against 25 % in one call. It does not need to be told the attributes or the rules; it does need the procedure imposed from outside.
- *Images.* The same procedure with no benchmark-specific help lifts MaRs-VQA from 25.5 % to 56.0 %. On RAVEN it fails (24.3 %): the model cannot read fine size and shade levels. Benchmark-specific views recover that (63.6 %), and about half of that gain depends on reference marks tuned to the renderer.
- *Predicting instead of scoring.* On the same tables, an agent that simply writes the missing value of each attribute and lets a Selector match the option ("predict-then-match") reaches 48.4 % on MaRs-VQA and 55.7 % on RAVEN. Scoring every candidate value with the Verifier is what lifts these to 65.9 % and 63.6 %: it tolerates errors in the table. With untuned marks the two are level on RAVEN (54.3 / 52.9).
- *Controls.* A majority vote over 42 direct answers per puzzle (the pipeline's call budget) gets 30.5 % on MaRs-VQA, the same as one call. The proposal's five-agent loop, which reasons over whole images, gets 35.7 %.

| System (same model everywhere) | MaRs-VQA, 384 held-out items | RAVEN, 140-item sample |
|---|---|---|
| chance | 25.0 | 12.5 |
| one call, benchmark prompt ("direct") | 25.5 | 42.9 |
| one call, our best direct prompt | 29.9 | 51.4 |
| 42 direct answers per puzzle, majority vote (same call budget) | 30.5 | not run |
| the proposal's five-agent loop (rules in words, whole images) | 35.7 | not run |
| agents, per-benchmark perception, **predict-then-match** | 48.4 | 55.7 with tuned marks, 54.3 with untuned marks |
| **agents, per-benchmark perception, candidate scoring (Verifier)** | **65.9** | **63.6** with tuned reference marks |
| | | 52.9 with untuned, evenly spaced marks |
| | | 46.4 with no drawn marks |
| agents, one generic system for both benchmarks | 56.0 | 24.3 |
| for reference, from the benchmark paper (all 480 / 560 items, its own protocol): human | 81.00 | 84.41 |
| for reference, from the benchmark paper: Qwen2-VL-7B fine-tuned on MaRs-VQA | 72.71 | 31.96 |

Reasoning alone, with perfect perception (1,006 RAVEN puzzles written out as text from the generator's own attribute values; answer sets rebuilt so the options alone give nothing; chance 12.5):

| What the model is given | accuracy |
|---|---|
| the options only | 11.8 |
| the puzzle, one call | 25.4 |
| the puzzle, one call with free step-by-step reasoning | 31.8 (93 % right when it finishes; it loops in two thirds) |
| nothing but the procedure: it names the attributes, builds its own table, checks one candidate at a time | **88.1** |
| the attribute columns, rule families and a Calculator call | **97.2** |

All numbers are accuracy in percent from one run of a script frozen before it saw the test items. Full tables, paired tests and caveats are in [docs/05_results.md](docs/05_results.md).

## The method in five lines

1. **Perception agents** look at one panel at a time and answer one small question per call ("what is at this place?", "does the shape reach beyond this ring?", "which half is darker?").
2. **Code** copies the answers into a table: one row per panel, one column per attribute.
3. A **Verifier** is asked, for one column and one candidate value at a time, whether the three rows follow one rule with that value in the empty cell. It sees only that text.
4. The best-supported values pick the option.
5. A tie-break **Judge** decides between options the table cannot tell apart.

In the **predict-then-match** variant, steps 3 and 4 are replaced by a **Predictor** that writes the missing value of each column itself (it sees no candidate) and a **Selector** that picks the option with the predicted values. The course report presents predict-then-match as the basic variant and step 3 ("candidate verification") as the improvement.

Code may change what the model sees (crop, blank out, draw a fixed mark) and may count its answers. Code never measures pixels, decides a rule, or picks an option.

## Where to start

| If you want to | Read |
|---|---|
| understand the method with a worked puzzle | [docs/01_method.md](docs/01_method.md) |
| find a script or learn what a folder is for | [docs/02_code_map.md](docs/02_code_map.md) |
| set up and re-run the experiments | [docs/03_reproduce.md](docs/03_reproduce.md) |
| know everything that was tried and why each choice was made | [docs/04_what_we_tried_and_why.md](docs/04_what_we_tried_and_why.md) |
| see every result table | [docs/05_results.md](docs/05_results.md) |
| pick up the work: open problems, rules, pitfalls | [docs/06_open_problems_and_next_steps.md](docs/06_open_problems_and_next_steps.md) |
| read the original day-by-day working notes | [docs/history/](docs/history/) |

## What is in the repository

```
README.md, requirements.txt, env.sh.example, .gitignore
docs/            the six documents above, figures, and the unedited working notes (history/)
version2/        the agent harness (agentic/, run.py, score.py), benchmark files (benches/), all experiment scripts
                 (probes/), and the stored outputs of every reported run (probes/*/out/, runs/)
cs598_cvh/       the team's first code base: data preparation, the direct baselines, the proposer-verifier loop of the
                 proposal, and an offline measuring tool used only for diagnosis
server/          where the model server's address and key go (not committed)
```

**Not in the repository:** benchmark images (rebuilt by a script from the public download), the model-call cache, the API key, and the upstream CogSense code and data (cloned separately). See [docs/03_reproduce.md](docs/03_reproduce.md).

**Quick check without a GPU.** The stored per-puzzle outputs are included, so the headline tables can be recomputed in seconds:

```
export CS598_ROOT=$PWD
python version2/probes/improve_2026-12-12/raven_v6_report.py test140
python version2/probes/reasoning_2026-12-12/reasoning_report.py test            # needs pyarrow
python version2/probes/improve_2026-12-11/mars_v5_report.py version2/probes/improve_2026-12-11/out/mars_v5m_test.jsonl \
       version2/probes/matrix_2026-12-11/out/mars_v4m_test_order_0.jsonl
python version2/probes/improve_2026-12-12/score_predict_2026-12-12.py           # predict-then-match against the Verifier and direct
python version2/probes/improve_2026-12-12/score_controls_2026-12-12.py          # same-budget vote, team direct on the confirmation set
```

## Data and licences

- VCog-Bench (MaRs-VQA, RAVEN): Cao et al., *What is the Visual Cognition Gap between Humans and Multimodal LLMs?*, arXiv 2406.10424, dataset `IrohXu/VCog-Bench` on Hugging Face, CC BY-NC 3.0. The split files, answer keys and the few example images in `docs/img/` derive from it.
- CogSense-Bench: Li et al., *Toward Cognitive Supersensing in Multimodal Large Language Models*, arXiv 2602.01541, dataset `PediaMedAI/CogSense-Bench`. Used for the direct-prompt protocol and for development puzzles.
- Model: `Qwen/Qwen3-VL-8B-Instruct`, served with vLLM 0.11.2.

No licence file has been chosen for the code in this repository yet.
