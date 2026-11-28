# Evaluation results

Written by `python scripts/eval.py` on 2026-11-28. Every number below was computed in that run.

Engine: rule-based parser and intent rules, no language model, no network. Inputs are text transcripts of the kind a speech engine returns (Latin, Devanagari and Telugu script), so this measures understanding, not speech recognition accuracy. Recognition accuracy with real voices has not been measured yet. The parser rules were tuned on the first 30 wage sentences, so those scores are a regression check. The held-out row is the honest estimate for sentences the rules have not seen.

| Test | Cases | Pass mark | Result | Pass |
|---|---|---|---|---|
| Wage sentences fully correct | 30 | at least 90% | 30/30 (100%) | yes |
| Wage rows with every amount correct | 46 | at least 95% | 46/46 (100%) | yes |
| Held-out wage sentences fully correct (not used for tuning) | 12 | at least 80% | 11/12 (92%) | yes |
| Worker replies classified correctly | 40 | at least 95% | 40/40 (100%) | yes |
| False seals (sealed without a clear yes) | 40 | exactly 0 | 0 | yes |
| Clear yes that failed to seal | 12 | exactly 0 | 0 | yes |
| Median time to turn a sentence into saved rows | 20 | under 50 ms | 0.3 ms | yes |

## Cases that did not match

```
held-out: 'Ramesh 700 Lakshmi 600 dono ko 100 advance'
    expected [['Ramesh', 700, 100, 0, 0], ['Lakshmi', 600, 100, 0, 0]]
    got      [['Ramesh', 700, 0, 0, 0], ['Lakshmi', 600, 100, 0, 0]]
```
