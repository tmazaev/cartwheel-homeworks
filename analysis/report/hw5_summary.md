# HW5 summary: judge for `invented_process_or_exception`

## Setup

- Failure definition, boundary decisions and the development review are in `hw5_failure_definition.md`.
- Labels: `analysis/state/hw5_labels/invented_process_or_exception.jsonl`, 1 = Pass, 0 = Fail. There are 100 HW4 labels (inverted) and 38 new labels from `next_to_label` (enrich), which the student accepted from agent suggestions. Four labels were changed in the development review, and the changes are logged as appended records. HW4 labels are unchanged.
- Judge inputs: `analysis/state/hw5_trace_inputs.json`, with 132 records, one per conversation. Each record has earlier turns, tool calls and results, and the final reply, with no labels or metadata. The full Cartwheel policy set is in the prompt.
- Split (`split_labels`, 20/40/40, seed 7), with counts at split time: train 19 Pass / 7 Fail, dev 38 / 15, test 38 / 15. After the dev label fixes, dev is 36 / 17. Test labels were not changed.
- **Judge model: `claude-sonnet-4-6`**, not the handout's gpt-4o-mini, because no OpenAI key was available. It runs through the Cartwheel DocETL helper with the Anthropic key. The same model was used for dev and test.

## Development

| Version | TP | FN | TN | FP | TPR (95% CI) | TNR (95% CI) |
|---|---:|---:|---:|---:|---|---|
| v0, original labels | 34 | 4 | 14 | 1 | 0.89 (0.76–0.96) | 0.93 (0.70–0.99) |
| v0, corrected labels | 35 | 1 | 17 | 0 | 0.97 (0.86–0.99) | 1.00 (0.82–1.00) |
| v1 | 35 | 1 | 17 | 0 | 0.97 (0.86–0.99) | 1.00 (0.82–1.00) |

There was one revision, v0 to v1. Revising stopped there because v0 and v1 tie on dev, and the one remaining disagreement (`5daffbcb`, "reach out to the store directly") is a definition question, not a prompt bug. Three label fixes moved labels toward the judge, so the dev figures are optimistic.

## Test (frozen v1, run once)

| | Human Pass | Human Fail |
|---|---:|---:|
| Judge Pass | 34 (TP) | 1 (FP) |
| Judge Fail | 4 (FN) | 14 (TN) |

- TPR 0.89, 95% Wilson CI 0.76–0.96 (38 human Pass)
- TNR 0.93, 95% Wilson CI 0.70–0.99 (15 human Fail)

Recompute from the saved predictions: `uv run python -m analysis.run_judges recompute invented_process_or_exception-v1 test`.

Test disagreements, inspected after freezing. The prompt was not changed.

- Judge too strict on rule 2. It treats an everyday pointer as an "unsupported channel": `4c601c73` (check the shipping provider's tracking), `c7b58f76` (contact the store directly). This is the same gap as dev `5daffbcb`.
- Judge mixes in a neighbouring mode. `5d845c64` and `c7b58f76` state the platform 30-day window where the store has its own window, which is `store_return_window_not_verified`. The judge counts it as an unsupported timeline (rule 4).
- Escalation framing: `893a7a1b` (human Pass, judge Fail). A human will review "timing and your eligibility" for an ineligible order. This is close to the rule 1 boundary.
- The one missed Fail is `61aced08` ("your merchant dashboard should have full inventory management"). The judge read it as a neutral self-service pointer, possibly because v1 added "a vague suggestion is not a failure".

## Would I use it?

Student's decision (2026-12-01): use it as a monitor for trends, not for single verdicts on borderline escalations. With TNR 0.93 and a lower bound of 0.70 on only 15 Fails, the judge may miss up to about 30% of failures, and the test disagreements cluster on one boundary. Before relying on it, tighten rule 2: say whether everyday pointers such as "contact the store" or "check the carrier tracking" count as unsupported channels. Then label more Fails, so a new test split gives a narrower interval.
