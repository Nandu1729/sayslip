# Evaluation results

Written by `python scripts/eval.py` on 2026-12-05. Every number below was computed in that run.

Engine: rule-based parser and intent rules, no language model, no network. Inputs are text transcripts of the kind a speech engine returns (Latin, Devanagari and Telugu script), so this measures understanding, not speech recognition accuracy. Recognition accuracy with real voices has not been measured yet. The parser rules were tuned on the first set of wage sentences, so those scores are a regression check. The held-out row is the estimate for sentences the rules have not seen. One held-out sentence that failed in an earlier run was fixed in the parser and moved to the tuned set, and new held-out sentences were written before the rerun.

| Test | Cases | Pass mark | Result | Pass |
|---|---|---|---|---|
| Wage sentences fully correct | 31 | at least 90% | 31/31 (100%) | yes |
| Wage rows with every amount correct | 48 | at least 95% | 48/48 (100%) | yes |
| Held-out wage sentences fully correct (not used for tuning) | 15 | at least 80% | 15/15 (100%) | yes |
| Worker replies classified correctly | 40 | at least 95% | 40/40 (100%) | yes |
| False seals (sealed without a clear yes) | 40 | exactly 0 | 0 | yes |
| Clear yes that failed to seal | 12 | exactly 0 | 0 | yes |
| Median time to turn a sentence into saved rows | 20 | under 50 ms | 0.3 ms | yes |

## Cases that did not match

None.
