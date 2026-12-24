# Support triage

- **Run ID:** 2026-12-24_152112_support-triage
- **Timestamp:** 2026-12-24_152112
- **Temperature:** 0
- **Max tokens:** 2048
- **CI gate:** none

## Summary

| Model | Prompt | Score | 95% CI | Pass/Scored | Errors | Prompt tok | Completion tok | Cost | p50 latency | p95 latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| anthropic/claude-haiku-5.5 | labels | 93.3% | 87–97% | 112/120 | 0 | 17112 | 3457 | $0.003440 | 0.49 s | 1.19 s |
| anthropic/claude-haiku-5.5 | definitions | 90.8% | 84–95% | 109/120 | 0 | 37272 | 3345 | $0.005400 | 0.49 s | 1.15 s |
| google/gemini-3.1-flash-lite | labels | 85.8% | 78–91% | 103/120 | 0 | 11671 | 643 | $0.003882 | 0.68 s | 0.86 s |
| google/gemini-3.1-flash-lite | definitions | 93.3% | 87–97% | 112/120 | 0 | 27511 | 627 | $0.007818 | 0.65 s | 0.81 s |
| mistralai/mistral-5-flash | labels | 94.2% | 88–97% | 113/120 | 0 | 12483 | 12738 | $0.005132 | 0.97 s | 2.48 s |
| mistralai/mistral-5-flash | definitions | 90.8% | 84–95% | 109/120 | 0 | 28203 | 13180 | $0.006915 | 0.89 s | 3.55 s |
| openai/gpt-5.6-luna | labels | 92.5% | 86–96% | 111/120 | 0 | 11593 | 4586 | $0.007822 | 2.25 s | 3.11 s |
| openai/gpt-5.6-luna | definitions | 92.5% | 86–96% | 111/120 | 0 | 27313 | 2958 | $0.009012 | 0.60 s | 3.11 s |
| openai/gpt-5.6-terra | labels | 86.7% | 79–92% | 104/120 | 0 | 11593 | 1485 | $0.041006 | 0.66 s | 2.62 s |
| openai/gpt-5.6-terra | definitions | 93.3% | 87–97% | 112/120 | 0 | 27313 | 1338 | $0.070682 | 0.77 s | 2.54 s |

## anthropic/claude-haiku-5.5 — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000017 | 0.83 s |
| row_0005 | exact_match | True | 1.0000 | $0.000017 | 0.84 s |
| row_0008 | exact_match | True | 1.0000 | $0.000016 | 0.77 s |
| row_0013 | exact_match | True | 1.0000 | $0.000018 | 0.84 s |
| row_0016 | exact_match | True | 1.0000 | $0.000019 | 0.89 s |
| row_0017 | exact_match | True | 1.0000 | $0.000055 | 1.10 s |
| row_0018 | exact_match | True | 1.0000 | $0.000101 | 1.79 s |
| row_0019 | exact_match | True | 1.0000 | $0.000017 | 0.81 s |
| row_0021 | exact_match | True | 1.0000 | $0.000080 | 1.42 s |
| row_0022 | exact_match | True | 1.0000 | $0.000017 | 0.90 s |
| row_0031 | exact_match | True | 1.0000 | $0.000017 | 0.46 s |
| row_0037 | exact_match | True | 1.0000 | $0.000018 | 0.45 s |
| row_0038 | exact_match | True | 1.0000 | $0.000017 | 0.51 s |
| row_0039 | exact_match | True | 1.0000 | $0.000017 | 0.50 s |
| row_0040 | exact_match | True | 1.0000 | $0.000017 | 0.45 s |
| row_0282 | exact_match | False | 0.0000 | $0.000017 | 0.50 s |
| row_0283 | exact_match | False | 0.0000 | $0.000016 | 0.50 s |
| row_0284 | exact_match | True | 1.0000 | $0.000019 | 0.46 s |
| row_0289 | exact_match | True | 1.0000 | $0.000019 | 0.52 s |
| row_0291 | exact_match | True | 1.0000 | $0.000019 | 0.51 s |
| row_0292 | exact_match | True | 1.0000 | $0.000019 | 0.48 s |
| row_0293 | exact_match | True | 1.0000 | $0.000019 | 0.57 s |
| row_0298 | exact_match | True | 1.0000 | $0.000019 | 0.64 s |
| row_0302 | exact_match | True | 1.0000 | $0.000020 | 0.52 s |
| row_0305 | exact_match | True | 1.0000 | $0.000019 | 0.55 s |
| row_0312 | exact_match | True | 1.0000 | $0.000019 | 0.46 s |
| row_0313 | exact_match | False | 0.0000 | $0.000017 | 0.44 s |
| row_0314 | exact_match | True | 1.0000 | $0.000123 | 1.82 s |
| row_0317 | exact_match | False | 0.0000 | $0.000017 | 0.48 s |
| row_0320 | exact_match | True | 1.0000 | $0.000019 | 0.46 s |
| row_0443 | exact_match | True | 1.0000 | $0.000022 | 0.47 s |
| row_0444 | exact_match | True | 1.0000 | $0.000019 | 0.46 s |
| row_0445 | exact_match | True | 1.0000 | $0.000019 | 0.49 s |
| row_0446 | exact_match | True | 1.0000 | $0.000019 | 0.48 s |
| row_0453 | exact_match | True | 1.0000 | $0.000019 | 0.50 s |
| row_0454 | exact_match | True | 1.0000 | $0.000052 | 0.80 s |
| row_0455 | exact_match | True | 1.0000 | $0.000021 | 0.47 s |
| row_0458 | exact_match | True | 1.0000 | $0.000019 | 0.47 s |
| row_0460 | exact_match | True | 1.0000 | $0.000019 | 0.46 s |
| row_0463 | exact_match | True | 1.0000 | $0.000022 | 0.48 s |
| row_0466 | exact_match | True | 1.0000 | $0.000021 | 0.48 s |
| row_0469 | exact_match | True | 1.0000 | $0.000019 | 0.55 s |
| row_0471 | exact_match | True | 1.0000 | $0.000020 | 0.46 s |
| row_0475 | exact_match | True | 1.0000 | $0.000019 | 0.53 s |
| row_0476 | exact_match | True | 1.0000 | $0.000020 | 0.45 s |
| row_1404 | exact_match | True | 1.0000 | $0.000017 | 0.46 s |
| row_1406 | exact_match | True | 1.0000 | $0.000017 | 0.48 s |
| row_1407 | exact_match | True | 1.0000 | $0.000018 | 0.44 s |
| row_1412 | exact_match | True | 1.0000 | $0.000078 | 1.07 s |
| row_1414 | exact_match | True | 1.0000 | $0.000018 | 0.56 s |
| row_1417 | exact_match | True | 1.0000 | $0.000018 | 0.55 s |
| row_1418 | exact_match | True | 1.0000 | $0.000020 | 0.50 s |
| row_1421 | exact_match | True | 1.0000 | $0.000092 | 1.10 s |
| row_1422 | exact_match | False | 0.0000 | $0.000124 | 1.58 s |
| row_1425 | exact_match | True | 1.0000 | $0.000018 | 0.41 s |
| row_1429 | exact_match | True | 1.0000 | $0.000019 | 0.44 s |
| row_1430 | exact_match | True | 1.0000 | $0.000017 | 0.60 s |
| row_1433 | exact_match | True | 1.0000 | $0.000019 | 0.54 s |
| row_1437 | exact_match | True | 1.0000 | $0.000018 | 0.49 s |
| row_1438 | exact_match | True | 1.0000 | $0.000017 | 0.47 s |
| row_1081 | exact_match | True | 1.0000 | $0.000019 | 0.47 s |
| row_1082 | exact_match | True | 1.0000 | $0.000020 | 0.57 s |
| row_1084 | exact_match | True | 1.0000 | $0.000020 | 0.44 s |
| row_1089 | exact_match | True | 1.0000 | $0.000020 | 0.49 s |
| row_1093 | exact_match | True | 1.0000 | $0.000128 | 1.44 s |
| row_1095 | exact_match | True | 1.0000 | $0.000019 | 0.45 s |
| row_1096 | exact_match | True | 1.0000 | $0.000046 | 0.71 s |
| row_1105 | exact_match | True | 1.0000 | $0.000087 | 0.99 s |
| row_1106 | exact_match | True | 1.0000 | $0.000148 | 1.59 s |
| row_1107 | exact_match | True | 1.0000 | $0.000020 | 0.48 s |
| row_1111 | exact_match | False | 0.0000 | $0.000019 | 0.44 s |
| row_1113 | exact_match | True | 1.0000 | $0.000095 | 1.17 s |
| row_1114 | exact_match | True | 1.0000 | $0.000022 | 0.53 s |
| row_1118 | exact_match | True | 1.0000 | $0.000020 | 0.53 s |
| row_1119 | exact_match | True | 1.0000 | $0.000020 | 0.53 s |
| row_1963 | exact_match | True | 1.0000 | $0.000019 | 0.48 s |
| row_1964 | exact_match | True | 1.0000 | $0.000020 | 0.51 s |
| row_1968 | exact_match | True | 1.0000 | $0.000021 | 0.55 s |
| row_1976 | exact_match | True | 1.0000 | $0.000020 | 0.48 s |
| row_1977 | exact_match | True | 1.0000 | $0.000019 | 0.44 s |
| row_1981 | exact_match | True | 1.0000 | $0.000022 | 0.47 s |
| row_1983 | exact_match | True | 1.0000 | $0.000022 | 0.47 s |
| row_1987 | exact_match | True | 1.0000 | $0.000019 | 0.45 s |
| row_1988 | exact_match | True | 1.0000 | $0.000019 | 0.48 s |
| row_1991 | exact_match | True | 1.0000 | $0.000020 | 0.51 s |
| row_1992 | exact_match | True | 1.0000 | $0.000018 | 0.59 s |
| row_1993 | exact_match | True | 1.0000 | $0.000019 | 0.47 s |
| row_1994 | exact_match | True | 1.0000 | $0.000025 | 0.52 s |
| row_1998 | exact_match | True | 1.0000 | $0.000019 | 0.45 s |
| row_2000 | exact_match | True | 1.0000 | $0.000020 | 0.47 s |
| row_1681 | exact_match | True | 1.0000 | $0.000020 | 0.48 s |
| row_1682 | exact_match | True | 1.0000 | $0.000017 | 0.45 s |
| row_1685 | exact_match | True | 1.0000 | $0.000016 | 0.48 s |
| row_1686 | exact_match | True | 1.0000 | $0.000019 | 0.46 s |
| row_1690 | exact_match | True | 1.0000 | $0.000018 | 0.80 s |
| row_1696 | exact_match | True | 1.0000 | $0.000019 | 0.51 s |
| row_1700 | exact_match | True | 1.0000 | $0.000017 | 0.46 s |
| row_1703 | exact_match | True | 1.0000 | $0.000017 | 0.47 s |
| row_1705 | exact_match | True | 1.0000 | $0.000016 | 0.54 s |
| row_1706 | exact_match | True | 1.0000 | $0.000017 | 0.47 s |
| row_1707 | exact_match | True | 1.0000 | $0.000020 | 0.49 s |
| row_1712 | exact_match | True | 1.0000 | $0.000017 | 0.55 s |
| row_1713 | exact_match | True | 1.0000 | $0.000061 | 0.97 s |
| row_1714 | exact_match | True | 1.0000 | $0.000017 | 0.54 s |
| row_1716 | exact_match | True | 1.0000 | $0.000016 | 0.43 s |
| row_1761 | exact_match | True | 1.0000 | $0.000020 | 0.47 s |
| row_1762 | exact_match | True | 1.0000 | $0.000019 | 0.46 s |
| row_1765 | exact_match | True | 1.0000 | $0.000051 | 0.85 s |
| row_1766 | exact_match | True | 1.0000 | $0.000024 | 0.49 s |
| row_1767 | exact_match | True | 1.0000 | $0.000019 | 0.53 s |
| row_1768 | exact_match | False | 0.0000 | $0.000054 | 0.86 s |
| row_1769 | exact_match | True | 1.0000 | $0.000024 | 0.48 s |
| row_1776 | exact_match | True | 1.0000 | $0.000020 | 0.47 s |
| row_1785 | exact_match | True | 1.0000 | $0.000020 | 0.52 s |
| row_1788 | exact_match | True | 1.0000 | $0.000020 | 0.45 s |
| row_1789 | exact_match | True | 1.0000 | $0.000020 | 0.47 s |
| row_1790 | exact_match | True | 1.0000 | $0.000020 | 0.50 s |
| row_1791 | exact_match | False | 0.0000 | $0.000077 | 0.93 s |
| row_1792 | exact_match | True | 1.0000 | $0.000020 | 0.47 s |
| row_1795 | exact_match | True | 1.0000 | $0.000056 | 0.85 s |

### Labels

Macro F1 93% · accuracy 93% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_delivery_estimate" labeled "card_arrival" (4 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 19 | 79% | 100% | 88% | — |
| card_delivery_estimate | 15 | 11 | 100% | 73% | 85% | card_arrival (4) |
| card_payment_not_recognised | 15 | 14 | 100% | 93% | 97% | compromised_card (1) |
| compromised_card | 15 | 15 | 93% | 93% | 93% | lost_or_stolen_card (1) |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 13 | 100% | 87% | 93% | request_refund (2) |
| request_refund | 15 | 17 | 88% | 100% | 94% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 4 | 11 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 14 | 1 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 0 | 14 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 13 | 2 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## anthropic/claude-haiku-5.5 — prompt `definitions`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | False | 0.0000 | $0.000181 | 2.11 s |
| row_0005 | exact_match | True | 1.0000 | $0.000034 | 0.51 s |
| row_0008 | exact_match | True | 1.0000 | $0.000033 | 0.52 s |
| row_0013 | exact_match | True | 1.0000 | $0.000035 | 0.44 s |
| row_0016 | exact_match | True | 1.0000 | $0.000036 | 0.48 s |
| row_0017 | exact_match | True | 1.0000 | $0.000034 | 0.56 s |
| row_0018 | exact_match | True | 1.0000 | $0.000034 | 0.49 s |
| row_0019 | exact_match | True | 1.0000 | $0.000034 | 0.45 s |
| row_0021 | exact_match | True | 1.0000 | $0.000034 | 0.48 s |
| row_0022 | exact_match | True | 1.0000 | $0.000034 | 0.46 s |
| row_0031 | exact_match | True | 1.0000 | $0.000034 | 0.43 s |
| row_0037 | exact_match | True | 1.0000 | $0.000035 | 0.46 s |
| row_0038 | exact_match | True | 1.0000 | $0.000034 | 0.51 s |
| row_0039 | exact_match | True | 1.0000 | $0.000034 | 0.49 s |
| row_0040 | exact_match | True | 1.0000 | $0.000034 | 0.43 s |
| row_0282 | exact_match | False | 0.0000 | $0.000034 | 0.58 s |
| row_0283 | exact_match | False | 0.0000 | $0.000033 | 0.47 s |
| row_0284 | exact_match | True | 1.0000 | $0.000036 | 0.51 s |
| row_0289 | exact_match | True | 1.0000 | $0.000036 | 0.48 s |
| row_0291 | exact_match | True | 1.0000 | $0.000036 | 0.47 s |
| row_0292 | exact_match | True | 1.0000 | $0.000036 | 0.42 s |
| row_0293 | exact_match | True | 1.0000 | $0.000036 | 0.46 s |
| row_0298 | exact_match | True | 1.0000 | $0.000035 | 0.62 s |
| row_0302 | exact_match | True | 1.0000 | $0.000036 | 0.50 s |
| row_0305 | exact_match | False | 0.0000 | $0.000033 | 0.56 s |
| row_0312 | exact_match | True | 1.0000 | $0.000036 | 0.54 s |
| row_0313 | exact_match | False | 0.0000 | $0.000034 | 0.43 s |
| row_0314 | exact_match | True | 1.0000 | $0.000036 | 0.48 s |
| row_0317 | exact_match | False | 0.0000 | $0.000033 | 0.46 s |
| row_0320 | exact_match | True | 1.0000 | $0.000036 | 0.42 s |
| row_0443 | exact_match | True | 1.0000 | $0.000038 | 0.48 s |
| row_0444 | exact_match | True | 1.0000 | $0.000036 | 0.53 s |
| row_0445 | exact_match | True | 1.0000 | $0.000036 | 0.48 s |
| row_0446 | exact_match | True | 1.0000 | $0.000036 | 0.55 s |
| row_0453 | exact_match | True | 1.0000 | $0.000036 | 0.47 s |
| row_0454 | exact_match | True | 1.0000 | $0.000037 | 0.50 s |
| row_0455 | exact_match | True | 1.0000 | $0.000038 | 0.52 s |
| row_0458 | exact_match | True | 1.0000 | $0.000036 | 0.49 s |
| row_0460 | exact_match | True | 1.0000 | $0.000036 | 0.55 s |
| row_0463 | exact_match | True | 1.0000 | $0.000039 | 0.47 s |
| row_0466 | exact_match | True | 1.0000 | $0.000038 | 0.47 s |
| row_0469 | exact_match | True | 1.0000 | $0.000036 | 0.71 s |
| row_0471 | exact_match | True | 1.0000 | $0.000036 | 0.51 s |
| row_0475 | exact_match | True | 1.0000 | $0.000036 | 0.50 s |
| row_0476 | exact_match | True | 1.0000 | $0.000037 | 0.46 s |
| row_1404 | exact_match | True | 1.0000 | $0.000034 | 0.48 s |
| row_1406 | exact_match | True | 1.0000 | $0.000034 | 0.44 s |
| row_1407 | exact_match | True | 1.0000 | $0.000172 | 1.70 s |
| row_1412 | exact_match | True | 1.0000 | $0.000034 | 0.49 s |
| row_1414 | exact_match | True | 1.0000 | $0.000035 | 0.55 s |
| row_1417 | exact_match | True | 1.0000 | $0.000034 | 0.55 s |
| row_1418 | exact_match | True | 1.0000 | $0.000037 | 0.47 s |
| row_1421 | exact_match | True | 1.0000 | $0.000115 | 1.14 s |
| row_1422 | exact_match | True | 1.0000 | $0.000116 | 1.33 s |
| row_1425 | exact_match | False | 0.0000 | $0.000037 | 0.52 s |
| row_1429 | exact_match | True | 1.0000 | $0.000036 | 0.44 s |
| row_1430 | exact_match | True | 1.0000 | $0.000033 | 0.47 s |
| row_1433 | exact_match | True | 1.0000 | $0.000104 | 1.04 s |
| row_1437 | exact_match | True | 1.0000 | $0.000034 | 0.47 s |
| row_1438 | exact_match | True | 1.0000 | $0.000034 | 0.42 s |
| row_1081 | exact_match | True | 1.0000 | $0.000036 | 0.59 s |
| row_1082 | exact_match | True | 1.0000 | $0.000036 | 0.54 s |
| row_1084 | exact_match | True | 1.0000 | $0.000037 | 0.50 s |
| row_1089 | exact_match | True | 1.0000 | $0.000037 | 0.50 s |
| row_1093 | exact_match | True | 1.0000 | $0.000040 | 0.46 s |
| row_1095 | exact_match | True | 1.0000 | $0.000036 | 0.49 s |
| row_1096 | exact_match | True | 1.0000 | $0.000036 | 0.53 s |
| row_1105 | exact_match | True | 1.0000 | $0.000090 | 0.95 s |
| row_1106 | exact_match | False | 0.0000 | $0.000145 | 1.50 s |
| row_1107 | exact_match | True | 1.0000 | $0.000036 | 0.49 s |
| row_1111 | exact_match | True | 1.0000 | $0.000199 | 2.28 s |
| row_1113 | exact_match | False | 0.0000 | $0.000034 | 0.74 s |
| row_1114 | exact_match | True | 1.0000 | $0.000039 | 0.56 s |
| row_1118 | exact_match | True | 1.0000 | $0.000037 | 0.51 s |
| row_1119 | exact_match | True | 1.0000 | $0.000036 | 0.45 s |
| row_1963 | exact_match | True | 1.0000 | $0.000036 | 0.48 s |
| row_1964 | exact_match | True | 1.0000 | $0.000036 | 0.48 s |
| row_1968 | exact_match | True | 1.0000 | $0.000038 | 0.56 s |
| row_1976 | exact_match | True | 1.0000 | $0.000036 | 0.50 s |
| row_1977 | exact_match | True | 1.0000 | $0.000036 | 0.50 s |
| row_1981 | exact_match | True | 1.0000 | $0.000039 | 0.62 s |
| row_1983 | exact_match | True | 1.0000 | $0.000039 | 0.49 s |
| row_1987 | exact_match | True | 1.0000 | $0.000036 | 0.72 s |
| row_1988 | exact_match | True | 1.0000 | $0.000036 | 0.39 s |
| row_1991 | exact_match | True | 1.0000 | $0.000036 | 0.49 s |
| row_1992 | exact_match | True | 1.0000 | $0.000035 | 0.54 s |
| row_1993 | exact_match | True | 1.0000 | $0.000036 | 0.52 s |
| row_1994 | exact_match | True | 1.0000 | $0.000042 | 0.49 s |
| row_1998 | exact_match | True | 1.0000 | $0.000036 | 0.47 s |
| row_2000 | exact_match | True | 1.0000 | $0.000037 | 0.63 s |
| row_1681 | exact_match | True | 1.0000 | $0.000037 | 0.56 s |
| row_1682 | exact_match | True | 1.0000 | $0.000033 | 0.49 s |
| row_1685 | exact_match | True | 1.0000 | $0.000033 | 0.61 s |
| row_1686 | exact_match | True | 1.0000 | $0.000036 | 0.44 s |
| row_1690 | exact_match | True | 1.0000 | $0.000093 | 1.04 s |
| row_1696 | exact_match | True | 1.0000 | $0.000036 | 0.43 s |
| row_1700 | exact_match | True | 1.0000 | $0.000034 | 0.46 s |
| row_1703 | exact_match | True | 1.0000 | $0.000033 | 0.45 s |
| row_1705 | exact_match | True | 1.0000 | $0.000033 | 0.45 s |
| row_1706 | exact_match | True | 1.0000 | $0.000034 | 0.42 s |
| row_1707 | exact_match | True | 1.0000 | $0.000037 | 0.50 s |
| row_1712 | exact_match | True | 1.0000 | $0.000034 | 0.49 s |
| row_1713 | exact_match | True | 1.0000 | $0.000074 | 0.76 s |
| row_1714 | exact_match | True | 1.0000 | $0.000034 | 0.46 s |
| row_1716 | exact_match | True | 1.0000 | $0.000033 | 0.50 s |
| row_1761 | exact_match | True | 1.0000 | $0.000036 | 0.63 s |
| row_1762 | exact_match | True | 1.0000 | $0.000036 | 0.44 s |
| row_1765 | exact_match | True | 1.0000 | $0.000036 | 0.53 s |
| row_1766 | exact_match | True | 1.0000 | $0.000041 | 0.44 s |
| row_1767 | exact_match | True | 1.0000 | $0.000036 | 0.45 s |
| row_1768 | exact_match | False | 0.0000 | $0.000033 | 0.49 s |
| row_1769 | exact_match | True | 1.0000 | $0.000040 | 0.45 s |
| row_1776 | exact_match | True | 1.0000 | $0.000037 | 0.48 s |
| row_1785 | exact_match | True | 1.0000 | $0.000037 | 0.43 s |
| row_1788 | exact_match | True | 1.0000 | $0.000037 | 0.54 s |
| row_1789 | exact_match | True | 1.0000 | $0.000036 | 0.50 s |
| row_1790 | exact_match | True | 1.0000 | $0.000037 | 0.50 s |
| row_1791 | exact_match | False | 0.0000 | $0.000185 | 1.96 s |
| row_1792 | exact_match | True | 1.0000 | $0.000037 | 0.48 s |
| row_1795 | exact_match | True | 1.0000 | $0.000065 | 0.74 s |

### Labels

Macro F1 91% · accuracy 91% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_delivery_estimate" labeled "card_arrival" (5 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 19 | 74% | 93% | 82% | lost_or_stolen_card (1) |
| card_delivery_estimate | 15 | 10 | 100% | 67% | 80% | card_arrival (5) |
| card_payment_not_recognised | 15 | 14 | 93% | 87% | 90% | compromised_card (2) |
| compromised_card | 15 | 16 | 88% | 93% | 90% | card_payment_not_recognised (1) |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 13 | 100% | 87% | 93% | request_refund (2) |
| request_refund | 15 | 17 | 88% | 100% | 94% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 14 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| card_delivery_estimate | 5 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 13 | 2 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 1 | 14 | 0 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 13 | 2 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## google/gemini-3.1-flash-lite — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000027 | 0.80 s |
| row_0005 | exact_match | True | 1.0000 | $0.000027 | 0.60 s |
| row_0008 | exact_match | True | 1.0000 | $0.000027 | 0.55 s |
| row_0013 | exact_match | True | 1.0000 | $0.000030 | 0.80 s |
| row_0016 | exact_match | False | 0.0000 | $0.000034 | 0.81 s |
| row_0017 | exact_match | False | 0.0000 | $0.000031 | 0.79 s |
| row_0018 | exact_match | False | 0.0000 | $0.000030 | 0.57 s |
| row_0019 | exact_match | False | 0.0000 | $0.000031 | 0.91 s |
| row_0021 | exact_match | True | 1.0000 | $0.000028 | 0.45 s |
| row_0022 | exact_match | False | 0.0000 | $0.000030 | 0.73 s |
| row_0031 | exact_match | True | 1.0000 | $0.000027 | 0.59 s |
| row_0037 | exact_match | True | 1.0000 | $0.000030 | 0.68 s |
| row_0038 | exact_match | False | 0.0000 | $0.000029 | 0.74 s |
| row_0039 | exact_match | False | 0.0000 | $0.000031 | 0.56 s |
| row_0040 | exact_match | False | 0.0000 | $0.000031 | 0.75 s |
| row_0282 | exact_match | False | 0.0000 | $0.000028 | 0.52 s |
| row_0283 | exact_match | True | 1.0000 | $0.000029 | 0.83 s |
| row_0284 | exact_match | True | 1.0000 | $0.000030 | 0.64 s |
| row_0289 | exact_match | True | 1.0000 | $0.000031 | 0.58 s |
| row_0291 | exact_match | True | 1.0000 | $0.000030 | 0.81 s |
| row_0292 | exact_match | True | 1.0000 | $0.000030 | 0.57 s |
| row_0293 | exact_match | True | 1.0000 | $0.000031 | 0.82 s |
| row_0298 | exact_match | True | 1.0000 | $0.000030 | 0.64 s |
| row_0302 | exact_match | True | 1.0000 | $0.000031 | 0.58 s |
| row_0305 | exact_match | True | 1.0000 | $0.000029 | 0.71 s |
| row_0312 | exact_match | True | 1.0000 | $0.000030 | 0.64 s |
| row_0313 | exact_match | False | 0.0000 | $0.000027 | 0.67 s |
| row_0314 | exact_match | True | 1.0000 | $0.000030 | 0.55 s |
| row_0317 | exact_match | False | 0.0000 | $0.000027 | 0.84 s |
| row_0320 | exact_match | True | 1.0000 | $0.000031 | 0.63 s |
| row_0443 | exact_match | True | 1.0000 | $0.000039 | 0.75 s |
| row_0444 | exact_match | True | 1.0000 | $0.000035 | 0.58 s |
| row_0445 | exact_match | True | 1.0000 | $0.000035 | 0.80 s |
| row_0446 | exact_match | True | 1.0000 | $0.000034 | 0.63 s |
| row_0453 | exact_match | True | 1.0000 | $0.000035 | 0.74 s |
| row_0454 | exact_match | True | 1.0000 | $0.000036 | 0.76 s |
| row_0455 | exact_match | True | 1.0000 | $0.000038 | 0.65 s |
| row_0458 | exact_match | True | 1.0000 | $0.000035 | 0.64 s |
| row_0460 | exact_match | True | 1.0000 | $0.000034 | 0.89 s |
| row_0463 | exact_match | True | 1.0000 | $0.000040 | 0.64 s |
| row_0466 | exact_match | True | 1.0000 | $0.000037 | 0.72 s |
| row_0469 | exact_match | True | 1.0000 | $0.000034 | 0.73 s |
| row_0471 | exact_match | True | 1.0000 | $0.000035 | 0.62 s |
| row_0475 | exact_match | True | 1.0000 | $0.000034 | 0.53 s |
| row_0476 | exact_match | True | 1.0000 | $0.000035 | 0.78 s |
| row_1404 | exact_match | True | 1.0000 | $0.000029 | 0.70 s |
| row_1406 | exact_match | True | 1.0000 | $0.000029 | 0.55 s |
| row_1407 | exact_match | True | 1.0000 | $0.000031 | 0.44 s |
| row_1412 | exact_match | True | 1.0000 | $0.000030 | 0.79 s |
| row_1414 | exact_match | True | 1.0000 | $0.000030 | 0.72 s |
| row_1417 | exact_match | True | 1.0000 | $0.000029 | 0.68 s |
| row_1418 | exact_match | True | 1.0000 | $0.000033 | 0.67 s |
| row_1421 | exact_match | True | 1.0000 | $0.000036 | 0.54 s |
| row_1422 | exact_match | False | 0.0000 | $0.000035 | 0.81 s |
| row_1425 | exact_match | True | 1.0000 | $0.000031 | 0.35 s |
| row_1429 | exact_match | True | 1.0000 | $0.000033 | 0.54 s |
| row_1430 | exact_match | True | 1.0000 | $0.000028 | 0.73 s |
| row_1433 | exact_match | True | 1.0000 | $0.000033 | 0.80 s |
| row_1437 | exact_match | True | 1.0000 | $0.000030 | 0.55 s |
| row_1438 | exact_match | True | 1.0000 | $0.000030 | 0.76 s |
| row_1081 | exact_match | True | 1.0000 | $0.000034 | 0.77 s |
| row_1082 | exact_match | True | 1.0000 | $0.000036 | 0.53 s |
| row_1084 | exact_match | True | 1.0000 | $0.000036 | 0.79 s |
| row_1089 | exact_match | True | 1.0000 | $0.000035 | 0.28 s |
| row_1093 | exact_match | False | 0.0000 | $0.000043 | 0.57 s |
| row_1095 | exact_match | True | 1.0000 | $0.000035 | 0.59 s |
| row_1096 | exact_match | True | 1.0000 | $0.000035 | 0.70 s |
| row_1105 | exact_match | True | 1.0000 | $0.000034 | 0.84 s |
| row_1106 | exact_match | False | 0.0000 | $0.000034 | 0.78 s |
| row_1107 | exact_match | True | 1.0000 | $0.000035 | 0.63 s |
| row_1111 | exact_match | False | 0.0000 | $0.000033 | 0.42 s |
| row_1113 | exact_match | False | 0.0000 | $0.000029 | 0.94 s |
| row_1114 | exact_match | True | 1.0000 | $0.000041 | 0.70 s |
| row_1118 | exact_match | False | 0.0000 | $0.000029 | 0.75 s |
| row_1119 | exact_match | True | 1.0000 | $0.000036 | 0.73 s |
| row_1963 | exact_match | True | 1.0000 | $0.000030 | 0.73 s |
| row_1964 | exact_match | True | 1.0000 | $0.000031 | 0.45 s |
| row_1968 | exact_match | True | 1.0000 | $0.000034 | 0.72 s |
| row_1976 | exact_match | True | 1.0000 | $0.000032 | 0.65 s |
| row_1977 | exact_match | True | 1.0000 | $0.000030 | 0.74 s |
| row_1981 | exact_match | True | 1.0000 | $0.000035 | 0.68 s |
| row_1983 | exact_match | True | 1.0000 | $0.000036 | 0.52 s |
| row_1987 | exact_match | True | 1.0000 | $0.000031 | 0.61 s |
| row_1988 | exact_match | True | 1.0000 | $0.000031 | 0.69 s |
| row_1991 | exact_match | True | 1.0000 | $0.000031 | 0.87 s |
| row_1992 | exact_match | True | 1.0000 | $0.000029 | 0.75 s |
| row_1993 | exact_match | True | 1.0000 | $0.000030 | 0.88 s |
| row_1994 | exact_match | True | 1.0000 | $0.000041 | 0.89 s |
| row_1998 | exact_match | True | 1.0000 | $0.000029 | 0.64 s |
| row_2000 | exact_match | True | 1.0000 | $0.000032 | 0.86 s |
| row_1681 | exact_match | True | 1.0000 | $0.000033 | 0.86 s |
| row_1682 | exact_match | True | 1.0000 | $0.000027 | 0.79 s |
| row_1685 | exact_match | True | 1.0000 | $0.000027 | 0.60 s |
| row_1686 | exact_match | True | 1.0000 | $0.000033 | 0.45 s |
| row_1690 | exact_match | True | 1.0000 | $0.000030 | 0.64 s |
| row_1696 | exact_match | True | 1.0000 | $0.000034 | 0.69 s |
| row_1700 | exact_match | True | 1.0000 | $0.000029 | 0.65 s |
| row_1703 | exact_match | True | 1.0000 | $0.000027 | 0.51 s |
| row_1705 | exact_match | True | 1.0000 | $0.000027 | 0.61 s |
| row_1706 | exact_match | True | 1.0000 | $0.000030 | 0.60 s |
| row_1707 | exact_match | True | 1.0000 | $0.000034 | 0.66 s |
| row_1712 | exact_match | True | 1.0000 | $0.000028 | 0.76 s |
| row_1713 | exact_match | True | 1.0000 | $0.000037 | 0.81 s |
| row_1714 | exact_match | True | 1.0000 | $0.000029 | 0.64 s |
| row_1716 | exact_match | True | 1.0000 | $0.000027 | 0.60 s |
| row_1761 | exact_match | True | 1.0000 | $0.000034 | 0.73 s |
| row_1762 | exact_match | True | 1.0000 | $0.000033 | 0.64 s |
| row_1765 | exact_match | True | 1.0000 | $0.000033 | 0.78 s |
| row_1766 | exact_match | True | 1.0000 | $0.000042 | 0.58 s |
| row_1767 | exact_match | True | 1.0000 | $0.000032 | 0.62 s |
| row_1768 | exact_match | True | 1.0000 | $0.000033 | 0.77 s |
| row_1769 | exact_match | True | 1.0000 | $0.000042 | 0.65 s |
| row_1776 | exact_match | True | 1.0000 | $0.000036 | 0.73 s |
| row_1785 | exact_match | True | 1.0000 | $0.000034 | 0.66 s |
| row_1788 | exact_match | True | 1.0000 | $0.000034 | 0.47 s |
| row_1789 | exact_match | True | 1.0000 | $0.000034 | 0.68 s |
| row_1790 | exact_match | True | 1.0000 | $0.000034 | 0.68 s |
| row_1791 | exact_match | True | 1.0000 | $0.000042 | 0.80 s |
| row_1792 | exact_match | True | 1.0000 | $0.000034 | 0.64 s |
| row_1795 | exact_match | True | 1.0000 | $0.000035 | 0.50 s |

### Labels

Macro F1 85% · accuracy 86% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_arrival" labeled "card_delivery_estimate" (8 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.
2. "card_payment_not_recognised" is found in 10 of 15 cases (recall 67%): describe it more precisely, or add an example of it.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 10 | 70% | 47% | 56% | card_delivery_estimate (8) |
| card_delivery_estimate | 15 | 20 | 60% | 80% | 69% | card_arrival (3) |
| card_payment_not_recognised | 15 | 10 | 100% | 67% | 80% | compromised_card (4) |
| compromised_card | 15 | 18 | 78% | 93% | 85% | lost_or_stolen_card (1) |
| lost_or_stolen_card | 15 | 17 | 88% | 100% | 94% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 7 | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 3 | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 10 | 4 | 1 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 0 | 14 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## google/gemini-3.1-flash-lite — prompt `definitions`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000060 | 0.46 s |
| row_0005 | exact_match | True | 1.0000 | $0.000060 | 0.67 s |
| row_0008 | exact_match | True | 1.0000 | $0.000060 | 0.79 s |
| row_0013 | exact_match | True | 1.0000 | $0.000063 | 0.81 s |
| row_0016 | exact_match | True | 1.0000 | $0.000063 | 0.50 s |
| row_0017 | exact_match | True | 1.0000 | $0.000061 | 0.65 s |
| row_0018 | exact_match | True | 1.0000 | $0.000060 | 0.66 s |
| row_0019 | exact_match | True | 1.0000 | $0.000061 | 0.37 s |
| row_0021 | exact_match | True | 1.0000 | $0.000061 | 0.71 s |
| row_0022 | exact_match | True | 1.0000 | $0.000060 | 0.66 s |
| row_0031 | exact_match | True | 1.0000 | $0.000060 | 0.58 s |
| row_0037 | exact_match | True | 1.0000 | $0.000063 | 0.63 s |
| row_0038 | exact_match | True | 1.0000 | $0.000060 | 0.62 s |
| row_0039 | exact_match | True | 1.0000 | $0.000061 | 0.68 s |
| row_0040 | exact_match | True | 1.0000 | $0.000061 | 0.65 s |
| row_0282 | exact_match | False | 0.0000 | $0.000061 | 0.63 s |
| row_0283 | exact_match | True | 1.0000 | $0.000062 | 0.80 s |
| row_0284 | exact_match | True | 1.0000 | $0.000063 | 0.43 s |
| row_0289 | exact_match | True | 1.0000 | $0.000064 | 0.76 s |
| row_0291 | exact_match | True | 1.0000 | $0.000063 | 0.57 s |
| row_0292 | exact_match | True | 1.0000 | $0.000063 | 0.69 s |
| row_0293 | exact_match | True | 1.0000 | $0.000064 | 0.62 s |
| row_0298 | exact_match | True | 1.0000 | $0.000063 | 0.47 s |
| row_0302 | exact_match | False | 0.0000 | $0.000061 | 0.67 s |
| row_0305 | exact_match | True | 1.0000 | $0.000063 | 0.64 s |
| row_0312 | exact_match | True | 1.0000 | $0.000063 | 0.59 s |
| row_0313 | exact_match | False | 0.0000 | $0.000060 | 0.59 s |
| row_0314 | exact_match | True | 1.0000 | $0.000063 | 0.74 s |
| row_0317 | exact_match | True | 1.0000 | $0.000063 | 0.66 s |
| row_0320 | exact_match | True | 1.0000 | $0.000064 | 0.51 s |
| row_0443 | exact_match | True | 1.0000 | $0.000073 | 0.71 s |
| row_0444 | exact_match | True | 1.0000 | $0.000068 | 0.51 s |
| row_0445 | exact_match | True | 1.0000 | $0.000068 | 0.72 s |
| row_0446 | exact_match | True | 1.0000 | $0.000067 | 0.79 s |
| row_0453 | exact_match | True | 1.0000 | $0.000068 | 0.36 s |
| row_0454 | exact_match | True | 1.0000 | $0.000069 | 0.70 s |
| row_0455 | exact_match | True | 1.0000 | $0.000071 | 0.64 s |
| row_0458 | exact_match | True | 1.0000 | $0.000068 | 0.53 s |
| row_0460 | exact_match | True | 1.0000 | $0.000067 | 0.71 s |
| row_0463 | exact_match | True | 1.0000 | $0.000073 | 0.66 s |
| row_0466 | exact_match | True | 1.0000 | $0.000070 | 0.59 s |
| row_0469 | exact_match | True | 1.0000 | $0.000067 | 0.71 s |
| row_0471 | exact_match | True | 1.0000 | $0.000068 | 0.61 s |
| row_0475 | exact_match | True | 1.0000 | $0.000068 | 0.70 s |
| row_0476 | exact_match | True | 1.0000 | $0.000068 | 0.63 s |
| row_1404 | exact_match | True | 1.0000 | $0.000062 | 0.46 s |
| row_1406 | exact_match | True | 1.0000 | $0.000062 | 0.65 s |
| row_1407 | exact_match | True | 1.0000 | $0.000064 | 0.57 s |
| row_1412 | exact_match | True | 1.0000 | $0.000063 | 0.70 s |
| row_1414 | exact_match | True | 1.0000 | $0.000063 | 1.19 s |
| row_1417 | exact_match | True | 1.0000 | $0.000062 | 0.70 s |
| row_1418 | exact_match | True | 1.0000 | $0.000066 | 0.61 s |
| row_1421 | exact_match | True | 1.0000 | $0.000068 | 0.70 s |
| row_1422 | exact_match | False | 0.0000 | $0.000068 | 0.61 s |
| row_1425 | exact_match | True | 1.0000 | $0.000064 | 0.73 s |
| row_1429 | exact_match | True | 1.0000 | $0.000066 | 0.67 s |
| row_1430 | exact_match | True | 1.0000 | $0.000061 | 0.76 s |
| row_1433 | exact_match | True | 1.0000 | $0.000066 | 0.52 s |
| row_1437 | exact_match | True | 1.0000 | $0.000063 | 0.73 s |
| row_1438 | exact_match | True | 1.0000 | $0.000063 | 0.83 s |
| row_1081 | exact_match | True | 1.0000 | $0.000068 | 0.77 s |
| row_1082 | exact_match | True | 1.0000 | $0.000068 | 0.79 s |
| row_1084 | exact_match | True | 1.0000 | $0.000069 | 0.78 s |
| row_1089 | exact_match | True | 1.0000 | $0.000068 | 0.57 s |
| row_1093 | exact_match | False | 0.0000 | $0.000070 | 0.67 s |
| row_1095 | exact_match | True | 1.0000 | $0.000068 | 0.59 s |
| row_1096 | exact_match | True | 1.0000 | $0.000068 | 0.94 s |
| row_1105 | exact_match | True | 1.0000 | $0.000068 | 0.61 s |
| row_1106 | exact_match | False | 0.0000 | $0.000067 | 0.71 s |
| row_1107 | exact_match | True | 1.0000 | $0.000068 | 0.62 s |
| row_1111 | exact_match | False | 0.0000 | $0.000066 | 0.60 s |
| row_1113 | exact_match | False | 0.0000 | $0.000062 | 0.68 s |
| row_1114 | exact_match | True | 1.0000 | $0.000073 | 0.62 s |
| row_1118 | exact_match | True | 1.0000 | $0.000068 | 0.73 s |
| row_1119 | exact_match | True | 1.0000 | $0.000069 | 0.57 s |
| row_1963 | exact_match | True | 1.0000 | $0.000063 | 0.80 s |
| row_1964 | exact_match | True | 1.0000 | $0.000064 | 0.77 s |
| row_1968 | exact_match | True | 1.0000 | $0.000067 | 0.70 s |
| row_1976 | exact_match | True | 1.0000 | $0.000065 | 0.70 s |
| row_1977 | exact_match | True | 1.0000 | $0.000063 | 0.91 s |
| row_1981 | exact_match | True | 1.0000 | $0.000068 | 0.31 s |
| row_1983 | exact_match | True | 1.0000 | $0.000069 | 0.67 s |
| row_1987 | exact_match | True | 1.0000 | $0.000064 | 0.83 s |
| row_1988 | exact_match | True | 1.0000 | $0.000064 | 0.78 s |
| row_1991 | exact_match | True | 1.0000 | $0.000064 | 0.78 s |
| row_1992 | exact_match | True | 1.0000 | $0.000062 | 0.74 s |
| row_1993 | exact_match | True | 1.0000 | $0.000063 | 0.68 s |
| row_1994 | exact_match | True | 1.0000 | $0.000074 | 0.54 s |
| row_1998 | exact_match | True | 1.0000 | $0.000063 | 0.40 s |
| row_2000 | exact_match | True | 1.0000 | $0.000065 | 0.56 s |
| row_1681 | exact_match | True | 1.0000 | $0.000066 | 0.60 s |
| row_1682 | exact_match | True | 1.0000 | $0.000060 | 0.76 s |
| row_1685 | exact_match | True | 1.0000 | $0.000060 | 0.55 s |
| row_1686 | exact_match | True | 1.0000 | $0.000066 | 0.57 s |
| row_1690 | exact_match | True | 1.0000 | $0.000063 | 0.79 s |
| row_1696 | exact_match | True | 1.0000 | $0.000067 | 0.62 s |
| row_1700 | exact_match | True | 1.0000 | $0.000062 | 0.62 s |
| row_1703 | exact_match | True | 1.0000 | $0.000060 | 0.34 s |
| row_1705 | exact_match | True | 1.0000 | $0.000060 | 0.59 s |
| row_1706 | exact_match | True | 1.0000 | $0.000063 | 0.59 s |
| row_1707 | exact_match | True | 1.0000 | $0.000067 | 0.47 s |
| row_1712 | exact_match | True | 1.0000 | $0.000061 | 0.63 s |
| row_1713 | exact_match | True | 1.0000 | $0.000070 | 0.55 s |
| row_1714 | exact_match | True | 1.0000 | $0.000062 | 0.60 s |
| row_1716 | exact_match | True | 1.0000 | $0.000060 | 0.56 s |
| row_1761 | exact_match | True | 1.0000 | $0.000067 | 0.38 s |
| row_1762 | exact_match | True | 1.0000 | $0.000066 | 0.71 s |
| row_1765 | exact_match | True | 1.0000 | $0.000066 | 0.86 s |
| row_1766 | exact_match | True | 1.0000 | $0.000075 | 0.61 s |
| row_1767 | exact_match | True | 1.0000 | $0.000065 | 0.78 s |
| row_1768 | exact_match | True | 1.0000 | $0.000066 | 0.55 s |
| row_1769 | exact_match | True | 1.0000 | $0.000075 | 0.70 s |
| row_1776 | exact_match | True | 1.0000 | $0.000069 | 0.58 s |
| row_1785 | exact_match | True | 1.0000 | $0.000068 | 0.46 s |
| row_1788 | exact_match | True | 1.0000 | $0.000067 | 0.54 s |
| row_1789 | exact_match | True | 1.0000 | $0.000067 | 0.81 s |
| row_1790 | exact_match | True | 1.0000 | $0.000067 | 0.71 s |
| row_1791 | exact_match | True | 1.0000 | $0.000075 | 0.28 s |
| row_1792 | exact_match | True | 1.0000 | $0.000068 | 0.63 s |
| row_1795 | exact_match | True | 1.0000 | $0.000068 | 0.62 s |

### Labels

Macro F1 93% · accuracy 93% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_payment_not_recognised" labeled "compromised_card" (4 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 18 | 83% | 100% | 91% | — |
| card_delivery_estimate | 15 | 12 | 100% | 80% | 89% | card_arrival (3) |
| card_payment_not_recognised | 15 | 11 | 100% | 73% | 85% | compromised_card (4) |
| compromised_card | 15 | 18 | 78% | 93% | 85% | lost_or_stolen_card (1) |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 3 | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 11 | 4 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 0 | 14 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## mistralai/mistral-5-flash — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000092 | 1.76 s |
| row_0005 | exact_match | True | 1.0000 | $0.000035 | 9.49 s |
| row_0008 | exact_match | True | 1.0000 | $0.000030 | 1.27 s |
| row_0013 | exact_match | True | 1.0000 | $0.000048 | 1.31 s |
| row_0016 | exact_match | False | 0.0000 | $0.000087 | 2.01 s |
| row_0017 | exact_match | True | 1.0000 | $0.000064 | 1.79 s |
| row_0018 | exact_match | True | 1.0000 | $0.000034 | 0.86 s |
| row_0019 | exact_match | True | 1.0000 | $0.000034 | 1.00 s |
| row_0021 | exact_match | True | 1.0000 | $0.000060 | 1.43 s |
| row_0022 | exact_match | True | 1.0000 | $0.000066 | 2.03 s |
| row_0031 | exact_match | True | 1.0000 | $0.000031 | 1.23 s |
| row_0037 | exact_match | True | 1.0000 | $0.000078 | 1.62 s |
| row_0038 | exact_match | True | 1.0000 | $0.000155 | 3.50 s |
| row_0039 | exact_match | True | 1.0000 | $0.000041 | 1.48 s |
| row_0040 | exact_match | True | 1.0000 | $0.000044 | 1.47 s |
| row_0282 | exact_match | False | 0.0000 | $0.000043 | 1.31 s |
| row_0283 | exact_match | True | 1.0000 | $0.000041 | 1.14 s |
| row_0284 | exact_match | True | 1.0000 | $0.000041 | 0.97 s |
| row_0289 | exact_match | True | 1.0000 | $0.000034 | 1.01 s |
| row_0291 | exact_match | True | 1.0000 | $0.000030 | 0.80 s |
| row_0292 | exact_match | True | 1.0000 | $0.000043 | 1.08 s |
| row_0293 | exact_match | True | 1.0000 | $0.000041 | 1.08 s |
| row_0298 | exact_match | True | 1.0000 | $0.000029 | 1.74 s |
| row_0302 | exact_match | True | 1.0000 | $0.000040 | 0.93 s |
| row_0305 | exact_match | True | 1.0000 | $0.000056 | 1.19 s |
| row_0312 | exact_match | True | 1.0000 | $0.000031 | 1.28 s |
| row_0313 | exact_match | False | 0.0000 | $0.000027 | 1.01 s |
| row_0314 | exact_match | True | 1.0000 | $0.000129 | 2.51 s |
| row_0317 | exact_match | True | 1.0000 | $0.000031 | 0.97 s |
| row_0320 | exact_match | True | 1.0000 | $0.000090 | 2.04 s |
| row_0443 | exact_match | True | 1.0000 | $0.000022 | 0.73 s |
| row_0444 | exact_match | True | 1.0000 | $0.000024 | 1.00 s |
| row_0445 | exact_match | True | 1.0000 | $0.000019 | 0.71 s |
| row_0446 | exact_match | True | 1.0000 | $0.000020 | 0.60 s |
| row_0453 | exact_match | True | 1.0000 | $0.000019 | 0.61 s |
| row_0454 | exact_match | True | 1.0000 | $0.000245 | 5.79 s |
| row_0455 | exact_match | True | 1.0000 | $0.000022 | 0.50 s |
| row_0458 | exact_match | True | 1.0000 | $0.000037 | 1.07 s |
| row_0460 | exact_match | True | 1.0000 | $0.000018 | 0.70 s |
| row_0463 | exact_match | True | 1.0000 | $0.000035 | 0.80 s |
| row_0466 | exact_match | True | 1.0000 | $0.000039 | 0.79 s |
| row_0469 | exact_match | True | 1.0000 | $0.000020 | 0.66 s |
| row_0471 | exact_match | True | 1.0000 | $0.000021 | 0.52 s |
| row_0475 | exact_match | True | 1.0000 | $0.000021 | 0.68 s |
| row_0476 | exact_match | True | 1.0000 | $0.000021 | 0.56 s |
| row_1404 | exact_match | True | 1.0000 | $0.000035 | 0.75 s |
| row_1406 | exact_match | True | 1.0000 | $0.000037 | 0.86 s |
| row_1407 | exact_match | True | 1.0000 | $0.000171 | 3.37 s |
| row_1412 | exact_match | True | 1.0000 | $0.000037 | 1.07 s |
| row_1414 | exact_match | True | 1.0000 | $0.000027 | 0.84 s |
| row_1417 | exact_match | True | 1.0000 | $0.000043 | 1.10 s |
| row_1418 | exact_match | True | 1.0000 | $0.000038 | 0.80 s |
| row_1421 | exact_match | True | 1.0000 | $0.000062 | 1.66 s |
| row_1422 | exact_match | False | 0.0000 | $0.000077 | 2.39 s |
| row_1425 | exact_match | True | 1.0000 | $0.000067 | 1.90 s |
| row_1429 | exact_match | True | 1.0000 | $0.000053 | 1.19 s |
| row_1430 | exact_match | True | 1.0000 | $0.000038 | 1.09 s |
| row_1433 | exact_match | True | 1.0000 | $0.000333 | 7.76 s |
| row_1437 | exact_match | True | 1.0000 | $0.000028 | 0.75 s |
| row_1438 | exact_match | True | 1.0000 | $0.000037 | 1.07 s |
| row_1081 | exact_match | True | 1.0000 | $0.000020 | 0.71 s |
| row_1082 | exact_match | True | 1.0000 | $0.000029 | 0.57 s |
| row_1084 | exact_match | True | 1.0000 | $0.000023 | 0.83 s |
| row_1089 | exact_match | True | 1.0000 | $0.000031 | 0.81 s |
| row_1093 | exact_match | True | 1.0000 | $0.000078 | 1.55 s |
| row_1095 | exact_match | True | 1.0000 | $0.000032 | 0.82 s |
| row_1096 | exact_match | True | 1.0000 | $0.000037 | 0.73 s |
| row_1105 | exact_match | True | 1.0000 | $0.000050 | 1.10 s |
| row_1106 | exact_match | False | 0.0000 | $0.000057 | 1.31 s |
| row_1107 | exact_match | True | 1.0000 | $0.000027 | 0.85 s |
| row_1111 | exact_match | True | 1.0000 | $0.000088 | 1.56 s |
| row_1113 | exact_match | False | 0.0000 | $0.000053 | 1.69 s |
| row_1114 | exact_match | True | 1.0000 | $0.000029 | 0.55 s |
| row_1118 | exact_match | False | 0.0000 | $0.000038 | 1.56 s |
| row_1119 | exact_match | True | 1.0000 | $0.000036 | 0.74 s |
| row_1963 | exact_match | True | 1.0000 | $0.000021 | 1.32 s |
| row_1964 | exact_match | True | 1.0000 | $0.000020 | 0.50 s |
| row_1968 | exact_match | True | 1.0000 | $0.000022 | 0.62 s |
| row_1976 | exact_match | True | 1.0000 | $0.000025 | 0.66 s |
| row_1977 | exact_match | True | 1.0000 | $0.000030 | 0.77 s |
| row_1981 | exact_match | True | 1.0000 | $0.000031 | 0.69 s |
| row_1983 | exact_match | True | 1.0000 | $0.000034 | 0.75 s |
| row_1987 | exact_match | True | 1.0000 | $0.000022 | 0.59 s |
| row_1988 | exact_match | True | 1.0000 | $0.000020 | 0.48 s |
| row_1991 | exact_match | True | 1.0000 | $0.000022 | 0.93 s |
| row_1992 | exact_match | True | 1.0000 | $0.000021 | 0.97 s |
| row_1993 | exact_match | True | 1.0000 | $0.000030 | 1.39 s |
| row_1994 | exact_match | True | 1.0000 | $0.000038 | 1.41 s |
| row_1998 | exact_match | True | 1.0000 | $0.000020 | 0.63 s |
| row_2000 | exact_match | True | 1.0000 | $0.000027 | 0.88 s |
| row_1681 | exact_match | True | 1.0000 | $0.000024 | 0.55 s |
| row_1682 | exact_match | True | 1.0000 | $0.000023 | 0.88 s |
| row_1685 | exact_match | True | 1.0000 | $0.000020 | 0.84 s |
| row_1686 | exact_match | True | 1.0000 | $0.000038 | 0.66 s |
| row_1690 | exact_match | True | 1.0000 | $0.000023 | 0.67 s |
| row_1696 | exact_match | True | 1.0000 | $0.000029 | 0.62 s |
| row_1700 | exact_match | True | 1.0000 | $0.000022 | 1.39 s |
| row_1703 | exact_match | True | 1.0000 | $0.000033 | 1.21 s |
| row_1705 | exact_match | True | 1.0000 | $0.000022 | 1.55 s |
| row_1706 | exact_match | True | 1.0000 | $0.000027 | 0.74 s |
| row_1707 | exact_match | True | 1.0000 | $0.000027 | 0.85 s |
| row_1712 | exact_match | True | 1.0000 | $0.000024 | 0.66 s |
| row_1713 | exact_match | True | 1.0000 | $0.000035 | 0.87 s |
| row_1714 | exact_match | True | 1.0000 | $0.000023 | 1.01 s |
| row_1716 | exact_match | True | 1.0000 | $0.000022 | 0.60 s |
| row_1761 | exact_match | True | 1.0000 | $0.000021 | 0.71 s |
| row_1762 | exact_match | True | 1.0000 | $0.000024 | 0.60 s |
| row_1765 | exact_match | True | 1.0000 | $0.000035 | 1.99 s |
| row_1766 | exact_match | True | 1.0000 | $0.000023 | 0.68 s |
| row_1767 | exact_match | True | 1.0000 | $0.000025 | 0.98 s |
| row_1768 | exact_match | True | 1.0000 | $0.000063 | 2.48 s |
| row_1769 | exact_match | True | 1.0000 | $0.000026 | 0.59 s |
| row_1776 | exact_match | True | 1.0000 | $0.000037 | 1.01 s |
| row_1785 | exact_match | True | 1.0000 | $0.000024 | 1.24 s |
| row_1788 | exact_match | True | 1.0000 | $0.000023 | 0.59 s |
| row_1789 | exact_match | True | 1.0000 | $0.000022 | 1.01 s |
| row_1790 | exact_match | True | 1.0000 | $0.000027 | 0.92 s |
| row_1791 | exact_match | True | 1.0000 | $0.000047 | 1.35 s |
| row_1792 | exact_match | True | 1.0000 | $0.000032 | 0.73 s |
| row_1795 | exact_match | True | 1.0000 | $0.000027 | 0.69 s |

### Labels

Macro F1 94% · accuracy 94% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_payment_not_recognised" labeled "compromised_card" (3 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 16 | 88% | 93% | 90% | card_delivery_estimate (1) |
| card_delivery_estimate | 15 | 14 | 93% | 87% | 90% | card_arrival (2) |
| card_payment_not_recognised | 15 | 12 | 100% | 80% | 89% | compromised_card (3) |
| compromised_card | 15 | 17 | 82% | 93% | 87% | lost_or_stolen_card (1) |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 14 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 2 | 13 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 12 | 3 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 0 | 14 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## mistralai/mistral-5-flash — prompt `definitions`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000241 | 4.46 s |
| row_0005 | exact_match | True | 1.0000 | $0.000038 | 0.74 s |
| row_0008 | exact_match | True | 1.0000 | $0.000036 | 0.60 s |
| row_0013 | exact_match | True | 1.0000 | $0.000054 | 0.91 s |
| row_0016 | exact_match | True | 1.0000 | $0.000059 | 0.95 s |
| row_0017 | exact_match | True | 1.0000 | $0.000055 | 1.53 s |
| row_0018 | exact_match | True | 1.0000 | $0.000044 | 4.39 s |
| row_0019 | exact_match | True | 1.0000 | $0.000035 | 0.53 s |
| row_0021 | exact_match | True | 1.0000 | $0.000048 | 1.01 s |
| row_0022 | exact_match | True | 1.0000 | $0.000034 | 0.49 s |
| row_0031 | exact_match | True | 1.0000 | $0.000033 | 0.56 s |
| row_0037 | exact_match | True | 1.0000 | $0.000044 | 0.76 s |
| row_0038 | exact_match | True | 1.0000 | $0.000046 | 0.87 s |
| row_0039 | exact_match | True | 1.0000 | $0.000038 | 0.59 s |
| row_0040 | exact_match | True | 1.0000 | $0.000045 | 0.82 s |
| row_0282 | exact_match | False | 0.0000 | $0.000041 | 0.81 s |
| row_0283 | exact_match | True | 1.0000 | $0.000056 | 0.98 s |
| row_0284 | exact_match | True | 1.0000 | $0.000042 | 0.72 s |
| row_0289 | exact_match | True | 1.0000 | $0.000041 | 0.73 s |
| row_0291 | exact_match | True | 1.0000 | $0.000039 | 0.61 s |
| row_0292 | exact_match | True | 1.0000 | $0.000049 | 1.63 s |
| row_0293 | exact_match | True | 1.0000 | $0.000033 | 0.70 s |
| row_0298 | exact_match | False | 0.0000 | $0.000133 | 2.30 s |
| row_0302 | exact_match | False | 0.0000 | $0.000087 | 1.31 s |
| row_0305 | exact_match | True | 1.0000 | $0.000099 | 1.54 s |
| row_0312 | exact_match | True | 1.0000 | $0.000066 | 2.40 s |
| row_0313 | exact_match | False | 0.0000 | $0.000040 | 0.57 s |
| row_0314 | exact_match | True | 1.0000 | $0.000074 | 3.90 s |
| row_0317 | exact_match | False | 0.0000 | $0.000068 | 0.94 s |
| row_0320 | exact_match | True | 1.0000 | $0.000046 | 0.75 s |
| row_0443 | exact_match | True | 1.0000 | $0.000040 | 0.54 s |
| row_0444 | exact_match | True | 1.0000 | $0.000035 | 0.80 s |
| row_0445 | exact_match | True | 1.0000 | $0.000034 | 3.26 s |
| row_0446 | exact_match | True | 1.0000 | $0.000034 | 0.57 s |
| row_0453 | exact_match | True | 1.0000 | $0.000033 | 0.45 s |
| row_0454 | exact_match | True | 1.0000 | $0.000071 | 1.28 s |
| row_0455 | exact_match | True | 1.0000 | $0.000035 | 0.93 s |
| row_0458 | exact_match | True | 1.0000 | $0.000035 | 1.35 s |
| row_0460 | exact_match | True | 1.0000 | $0.000035 | 0.59 s |
| row_0463 | exact_match | False | 0.0000 | $0.000102 | 2.45 s |
| row_0466 | exact_match | True | 1.0000 | $0.000044 | 0.90 s |
| row_0469 | exact_match | True | 1.0000 | $0.000034 | 2.61 s |
| row_0471 | exact_match | True | 1.0000 | $0.000036 | 3.54 s |
| row_0475 | exact_match | True | 1.0000 | $0.000035 | 0.75 s |
| row_0476 | exact_match | True | 1.0000 | $0.000034 | 2.83 s |
| row_1404 | exact_match | True | 1.0000 | $0.000053 | 0.94 s |
| row_1406 | exact_match | True | 1.0000 | $0.000043 | 0.80 s |
| row_1407 | exact_match | False | 0.0000 | $0.000161 | 2.60 s |
| row_1412 | exact_match | True | 1.0000 | $0.000050 | 0.76 s |
| row_1414 | exact_match | False | 0.0000 | $0.000079 | 1.55 s |
| row_1417 | exact_match | True | 1.0000 | $0.000054 | 0.91 s |
| row_1418 | exact_match | True | 1.0000 | $0.000036 | 1.48 s |
| row_1421 | exact_match | True | 1.0000 | $0.000048 | 0.94 s |
| row_1422 | exact_match | False | 0.0000 | $0.000095 | 1.70 s |
| row_1425 | exact_match | False | 0.0000 | $0.000112 | 2.17 s |
| row_1429 | exact_match | True | 1.0000 | $0.000068 | 1.30 s |
| row_1430 | exact_match | True | 1.0000 | $0.000059 | 1.11 s |
| row_1433 | exact_match | True | 1.0000 | $0.000079 | 1.55 s |
| row_1437 | exact_match | True | 1.0000 | $0.000036 | 0.67 s |
| row_1438 | exact_match | True | 1.0000 | $0.000036 | 0.63 s |
| row_1081 | exact_match | True | 1.0000 | $0.000037 | 0.67 s |
| row_1082 | exact_match | True | 1.0000 | $0.000043 | 1.03 s |
| row_1084 | exact_match | True | 1.0000 | $0.000060 | 3.13 s |
| row_1089 | exact_match | True | 1.0000 | $0.000054 | 1.71 s |
| row_1093 | exact_match | True | 1.0000 | $0.000635 | 13.52 s |
| row_1095 | exact_match | True | 1.0000 | $0.000037 | 0.62 s |
| row_1096 | exact_match | True | 1.0000 | $0.000043 | 1.25 s |
| row_1105 | exact_match | True | 1.0000 | $0.000092 | 2.05 s |
| row_1106 | exact_match | True | 1.0000 | $0.000076 | 1.34 s |
| row_1107 | exact_match | True | 1.0000 | $0.000036 | 1.06 s |
| row_1111 | exact_match | True | 1.0000 | $0.000084 | 1.42 s |
| row_1113 | exact_match | False | 0.0000 | $0.000136 | 2.54 s |
| row_1114 | exact_match | True | 1.0000 | $0.000046 | 0.72 s |
| row_1118 | exact_match | True | 1.0000 | $0.000107 | 2.17 s |
| row_1119 | exact_match | True | 1.0000 | $0.000048 | 0.80 s |
| row_1963 | exact_match | True | 1.0000 | $0.000038 | 0.65 s |
| row_1964 | exact_match | True | 1.0000 | $0.000037 | 0.56 s |
| row_1968 | exact_match | True | 1.0000 | $0.000037 | 0.60 s |
| row_1976 | exact_match | True | 1.0000 | $0.000035 | 0.71 s |
| row_1977 | exact_match | True | 1.0000 | $0.000039 | 1.18 s |
| row_1981 | exact_match | True | 1.0000 | $0.000048 | 1.88 s |
| row_1983 | exact_match | True | 1.0000 | $0.000069 | 1.44 s |
| row_1987 | exact_match | True | 1.0000 | $0.000036 | 1.85 s |
| row_1988 | exact_match | True | 1.0000 | $0.000036 | 0.54 s |
| row_1991 | exact_match | True | 1.0000 | $0.000042 | 0.67 s |
| row_1992 | exact_match | True | 1.0000 | $0.000035 | 4.75 s |
| row_1993 | exact_match | True | 1.0000 | $0.000039 | 0.81 s |
| row_1994 | exact_match | True | 1.0000 | $0.000055 | 1.29 s |
| row_1998 | exact_match | True | 1.0000 | $0.000036 | 0.80 s |
| row_2000 | exact_match | True | 1.0000 | $0.000048 | 0.78 s |
| row_1681 | exact_match | True | 1.0000 | $0.000038 | 0.48 s |
| row_1682 | exact_match | True | 1.0000 | $0.000038 | 0.64 s |
| row_1685 | exact_match | True | 1.0000 | $0.000038 | 1.58 s |
| row_1686 | exact_match | True | 1.0000 | $0.000040 | 0.62 s |
| row_1690 | exact_match | True | 1.0000 | $0.000049 | 0.90 s |
| row_1696 | exact_match | True | 1.0000 | $0.000046 | 0.71 s |
| row_1700 | exact_match | True | 1.0000 | $0.000033 | 0.70 s |
| row_1703 | exact_match | True | 1.0000 | $0.000042 | 0.73 s |
| row_1705 | exact_match | True | 1.0000 | $0.000040 | 0.80 s |
| row_1706 | exact_match | True | 1.0000 | $0.000042 | 0.56 s |
| row_1707 | exact_match | True | 1.0000 | $0.000036 | 0.54 s |
| row_1712 | exact_match | True | 1.0000 | $0.000037 | 0.60 s |
| row_1713 | exact_match | True | 1.0000 | $0.000051 | 0.81 s |
| row_1714 | exact_match | True | 1.0000 | $0.000039 | 0.63 s |
| row_1716 | exact_match | True | 1.0000 | $0.000050 | 1.97 s |
| row_1761 | exact_match | True | 1.0000 | $0.000035 | 0.56 s |
| row_1762 | exact_match | True | 1.0000 | $0.000045 | 0.70 s |
| row_1765 | exact_match | True | 1.0000 | $0.000037 | 0.55 s |
| row_1766 | exact_match | True | 1.0000 | $0.000040 | 1.45 s |
| row_1767 | exact_match | True | 1.0000 | $0.000052 | 4.40 s |
| row_1768 | exact_match | True | 1.0000 | $0.000112 | 2.05 s |
| row_1769 | exact_match | True | 1.0000 | $0.000044 | 0.72 s |
| row_1776 | exact_match | True | 1.0000 | $0.000049 | 0.83 s |
| row_1785 | exact_match | True | 1.0000 | $0.000038 | 0.63 s |
| row_1788 | exact_match | True | 1.0000 | $0.000039 | 1.12 s |
| row_1789 | exact_match | True | 1.0000 | $0.000045 | 1.46 s |
| row_1790 | exact_match | True | 1.0000 | $0.000036 | 0.53 s |
| row_1791 | exact_match | True | 1.0000 | $0.000063 | 1.05 s |
| row_1792 | exact_match | True | 1.0000 | $0.000039 | 0.88 s |
| row_1795 | exact_match | True | 1.0000 | $0.000044 | 0.80 s |

### Labels

Macro F1 91% · accuracy 91% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_delivery_estimate" labeled "card_arrival" (5 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 20 | 75% | 100% | 86% | — |
| card_delivery_estimate | 15 | 10 | 100% | 67% | 80% | card_arrival (5) |
| card_payment_not_recognised | 15 | 17 | 82% | 93% | 87% | compromised_card (1) |
| compromised_card | 15 | 13 | 85% | 73% | 79% | card_payment_not_recognised (3) |
| lost_or_stolen_card | 15 | 15 | 93% | 93% | 93% | compromised_card (1) |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 5 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 14 | 1 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 3 | 11 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 1 | 14 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## openai/gpt-5.6-luna — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000133 | 2.91 s |
| row_0005 | exact_match | True | 1.0000 | $0.000026 | 0.55 s |
| row_0008 | exact_match | True | 1.0000 | $0.000026 | 0.54 s |
| row_0013 | exact_match | True | 1.0000 | $0.000088 | 2.31 s |
| row_0016 | exact_match | True | 1.0000 | $0.000118 | 2.70 s |
| row_0017 | exact_match | True | 1.0000 | $0.000027 | 0.54 s |
| row_0018 | exact_match | True | 1.0000 | $0.000026 | 0.64 s |
| row_0019 | exact_match | True | 1.0000 | $0.000083 | 2.59 s |
| row_0021 | exact_match | True | 1.0000 | $0.000135 | 2.72 s |
| row_0022 | exact_match | True | 1.0000 | $0.000092 | 2.68 s |
| row_0031 | exact_match | True | 1.0000 | $0.000026 | 0.62 s |
| row_0037 | exact_match | True | 1.0000 | $0.000111 | 2.81 s |
| row_0038 | exact_match | True | 1.0000 | $0.000076 | 2.29 s |
| row_0039 | exact_match | True | 1.0000 | $0.000027 | 0.51 s |
| row_0040 | exact_match | True | 1.0000 | $0.000076 | 2.24 s |
| row_0282 | exact_match | False | 0.0000 | $0.000079 | 2.24 s |
| row_0283 | exact_match | True | 1.0000 | $0.000091 | 2.50 s |
| row_0284 | exact_match | True | 1.0000 | $0.000064 | 2.13 s |
| row_0289 | exact_match | True | 1.0000 | $0.000063 | 2.05 s |
| row_0291 | exact_match | True | 1.0000 | $0.000049 | 2.27 s |
| row_0292 | exact_match | True | 1.0000 | $0.000056 | 2.04 s |
| row_0293 | exact_match | True | 1.0000 | $0.000065 | 2.25 s |
| row_0298 | exact_match | True | 1.0000 | $0.000027 | 0.61 s |
| row_0302 | exact_match | True | 1.0000 | $0.000056 | 1.90 s |
| row_0305 | exact_match | True | 1.0000 | $0.000027 | 0.65 s |
| row_0312 | exact_match | True | 1.0000 | $0.000028 | 0.58 s |
| row_0313 | exact_match | False | 0.0000 | $0.000027 | 0.49 s |
| row_0314 | exact_match | True | 1.0000 | $0.000132 | 3.07 s |
| row_0317 | exact_match | True | 1.0000 | $0.000027 | 0.70 s |
| row_0320 | exact_match | True | 1.0000 | $0.000129 | 3.13 s |
| row_0443 | exact_match | True | 1.0000 | $0.000033 | 0.63 s |
| row_0444 | exact_match | True | 1.0000 | $0.000029 | 0.60 s |
| row_0445 | exact_match | True | 1.0000 | $0.000029 | 0.57 s |
| row_0446 | exact_match | True | 1.0000 | $0.000028 | 0.82 s |
| row_0453 | exact_match | True | 1.0000 | $0.000029 | 0.56 s |
| row_0454 | exact_match | True | 1.0000 | $0.000112 | 2.63 s |
| row_0455 | exact_match | True | 1.0000 | $0.000032 | 0.61 s |
| row_0458 | exact_match | True | 1.0000 | $0.000029 | 0.59 s |
| row_0460 | exact_match | True | 1.0000 | $0.000029 | 0.51 s |
| row_0463 | exact_match | True | 1.0000 | $0.000101 | 2.98 s |
| row_0466 | exact_match | True | 1.0000 | $0.000060 | 2.16 s |
| row_0469 | exact_match | True | 1.0000 | $0.000028 | 0.65 s |
| row_0471 | exact_match | True | 1.0000 | $0.000029 | 0.55 s |
| row_0475 | exact_match | True | 1.0000 | $0.000029 | 0.66 s |
| row_0476 | exact_match | True | 1.0000 | $0.000029 | 0.56 s |
| row_1404 | exact_match | True | 1.0000 | $0.000107 | 2.82 s |
| row_1406 | exact_match | True | 1.0000 | $0.000072 | 2.34 s |
| row_1407 | exact_match | False | 0.0000 | $0.000137 | 3.32 s |
| row_1412 | exact_match | True | 1.0000 | $0.000101 | 2.62 s |
| row_1414 | exact_match | False | 0.0000 | $0.000179 | 3.55 s |
| row_1417 | exact_match | True | 1.0000 | $0.000079 | 2.42 s |
| row_1418 | exact_match | True | 1.0000 | $0.000064 | 2.52 s |
| row_1421 | exact_match | True | 1.0000 | $0.000088 | 2.44 s |
| row_1422 | exact_match | False | 0.0000 | $0.000112 | 2.90 s |
| row_1425 | exact_match | False | 0.0000 | $0.000113 | 2.82 s |
| row_1429 | exact_match | False | 0.0000 | $0.000297 | 4.45 s |
| row_1430 | exact_match | True | 1.0000 | $0.000076 | 2.25 s |
| row_1433 | exact_match | False | 0.0000 | $0.000152 | 3.11 s |
| row_1437 | exact_match | True | 1.0000 | $0.000029 | 0.52 s |
| row_1438 | exact_match | True | 1.0000 | $0.000065 | 2.39 s |
| row_1081 | exact_match | True | 1.0000 | $0.000073 | 2.50 s |
| row_1082 | exact_match | True | 1.0000 | $0.000111 | 2.95 s |
| row_1084 | exact_match | True | 1.0000 | $0.000076 | 2.60 s |
| row_1089 | exact_match | True | 1.0000 | $0.000069 | 2.31 s |
| row_1093 | exact_match | True | 1.0000 | $0.000124 | 3.01 s |
| row_1095 | exact_match | True | 1.0000 | $0.000078 | 2.46 s |
| row_1096 | exact_match | True | 1.0000 | $0.000071 | 2.68 s |
| row_1105 | exact_match | True | 1.0000 | $0.000106 | 3.01 s |
| row_1106 | exact_match | True | 1.0000 | $0.000107 | 2.94 s |
| row_1107 | exact_match | True | 1.0000 | $0.000061 | 2.48 s |
| row_1111 | exact_match | True | 1.0000 | $0.000137 | 3.86 s |
| row_1113 | exact_match | False | 0.0000 | $0.000178 | 3.59 s |
| row_1114 | exact_match | True | 1.0000 | $0.000115 | 2.98 s |
| row_1118 | exact_match | True | 1.0000 | $0.000079 | 2.70 s |
| row_1119 | exact_match | True | 1.0000 | $0.000086 | 2.44 s |
| row_1963 | exact_match | True | 1.0000 | $0.000030 | 0.55 s |
| row_1964 | exact_match | True | 1.0000 | $0.000031 | 0.57 s |
| row_1968 | exact_match | True | 1.0000 | $0.000033 | 0.64 s |
| row_1976 | exact_match | True | 1.0000 | $0.000031 | 0.58 s |
| row_1977 | exact_match | True | 1.0000 | $0.000063 | 2.48 s |
| row_1981 | exact_match | True | 1.0000 | $0.000063 | 2.32 s |
| row_1983 | exact_match | True | 1.0000 | $0.000071 | 2.60 s |
| row_1987 | exact_match | True | 1.0000 | $0.000030 | 0.61 s |
| row_1988 | exact_match | True | 1.0000 | $0.000031 | 0.55 s |
| row_1991 | exact_match | True | 1.0000 | $0.000031 | 0.57 s |
| row_1992 | exact_match | True | 1.0000 | $0.000029 | 0.59 s |
| row_1993 | exact_match | True | 1.0000 | $0.000030 | 0.64 s |
| row_1994 | exact_match | True | 1.0000 | $0.000088 | 2.70 s |
| row_1998 | exact_match | True | 1.0000 | $0.000052 | 2.14 s |
| row_2000 | exact_match | True | 1.0000 | $0.000032 | 0.49 s |
| row_1681 | exact_match | True | 1.0000 | $0.000078 | 2.60 s |
| row_1682 | exact_match | True | 1.0000 | $0.000027 | 0.53 s |
| row_1685 | exact_match | True | 1.0000 | $0.000042 | 2.36 s |
| row_1686 | exact_match | True | 1.0000 | $0.000069 | 2.46 s |
| row_1690 | exact_match | True | 1.0000 | $0.000086 | 2.79 s |
| row_1696 | exact_match | True | 1.0000 | $0.000082 | 2.80 s |
| row_1700 | exact_match | True | 1.0000 | $0.000028 | 0.49 s |
| row_1703 | exact_match | True | 1.0000 | $0.000053 | 2.28 s |
| row_1705 | exact_match | True | 1.0000 | $0.000026 | 0.56 s |
| row_1706 | exact_match | True | 1.0000 | $0.000028 | 0.65 s |
| row_1707 | exact_match | True | 1.0000 | $0.000032 | 0.50 s |
| row_1712 | exact_match | True | 1.0000 | $0.000055 | 2.13 s |
| row_1713 | exact_match | True | 1.0000 | $0.000080 | 2.59 s |
| row_1714 | exact_match | True | 1.0000 | $0.000071 | 2.72 s |
| row_1716 | exact_match | True | 1.0000 | $0.000041 | 2.36 s |
| row_1761 | exact_match | True | 1.0000 | $0.000029 | 0.61 s |
| row_1762 | exact_match | True | 1.0000 | $0.000029 | 0.51 s |
| row_1765 | exact_match | True | 1.0000 | $0.000029 | 0.57 s |
| row_1766 | exact_match | True | 1.0000 | $0.000036 | 0.54 s |
| row_1767 | exact_match | True | 1.0000 | $0.000064 | 2.55 s |
| row_1768 | exact_match | True | 1.0000 | $0.000084 | 2.31 s |
| row_1769 | exact_match | True | 1.0000 | $0.000036 | 0.52 s |
| row_1776 | exact_match | True | 1.0000 | $0.000050 | 2.08 s |
| row_1785 | exact_match | True | 1.0000 | $0.000030 | 0.56 s |
| row_1788 | exact_match | True | 1.0000 | $0.000029 | 0.56 s |
| row_1789 | exact_match | True | 1.0000 | $0.000029 | 0.62 s |
| row_1790 | exact_match | True | 1.0000 | $0.000029 | 0.53 s |
| row_1791 | exact_match | True | 1.0000 | $0.000055 | 2.78 s |
| row_1792 | exact_match | True | 1.0000 | $0.000030 | 0.55 s |
| row_1795 | exact_match | True | 1.0000 | $0.000057 | 2.33 s |

### Labels

Macro F1 92% · accuracy 92% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "compromised_card" labeled "card_payment_not_recognised" (5 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 17 | 88% | 100% | 94% | — |
| card_delivery_estimate | 15 | 13 | 100% | 87% | 93% | card_arrival (2) |
| card_payment_not_recognised | 15 | 19 | 74% | 93% | 82% | compromised_card (1) |
| compromised_card | 15 | 10 | 90% | 60% | 72% | card_payment_not_recognised (5) |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 2 | 13 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 14 | 1 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 5 | 9 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## openai/gpt-5.6-luna — prompt `definitions`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000102 | 2.50 s |
| row_0005 | exact_match | True | 1.0000 | $0.000052 | 0.51 s |
| row_0008 | exact_match | True | 1.0000 | $0.000052 | 0.49 s |
| row_0013 | exact_match | True | 1.0000 | $0.000054 | 0.67 s |
| row_0016 | exact_match | True | 1.0000 | $0.000084 | 2.47 s |
| row_0017 | exact_match | True | 1.0000 | $0.000053 | 0.50 s |
| row_0018 | exact_match | True | 1.0000 | $0.000052 | 0.55 s |
| row_0019 | exact_match | True | 1.0000 | $0.000054 | 0.59 s |
| row_0021 | exact_match | True | 1.0000 | $0.000053 | 0.56 s |
| row_0022 | exact_match | True | 1.0000 | $0.000052 | 0.59 s |
| row_0031 | exact_match | True | 1.0000 | $0.000052 | 0.66 s |
| row_0037 | exact_match | True | 1.0000 | $0.000100 | 2.62 s |
| row_0038 | exact_match | True | 1.0000 | $0.000161 | 1.59 s |
| row_0039 | exact_match | True | 1.0000 | $0.000053 | 0.60 s |
| row_0040 | exact_match | True | 1.0000 | $0.000091 | 2.70 s |
| row_0282 | exact_match | False | 0.0000 | $0.000053 | 0.58 s |
| row_0283 | exact_match | True | 1.0000 | $0.000053 | 0.60 s |
| row_0284 | exact_match | True | 1.0000 | $0.000054 | 0.53 s |
| row_0289 | exact_match | True | 1.0000 | $0.000055 | 0.60 s |
| row_0291 | exact_match | True | 1.0000 | $0.000054 | 0.54 s |
| row_0292 | exact_match | True | 1.0000 | $0.000054 | 0.55 s |
| row_0293 | exact_match | True | 1.0000 | $0.000054 | 0.56 s |
| row_0298 | exact_match | True | 1.0000 | $0.000054 | 0.59 s |
| row_0302 | exact_match | False | 0.0000 | $0.000053 | 0.53 s |
| row_0305 | exact_match | True | 1.0000 | $0.000053 | 0.70 s |
| row_0312 | exact_match | True | 1.0000 | $0.000054 | 0.59 s |
| row_0313 | exact_match | False | 0.0000 | $0.000053 | 0.60 s |
| row_0314 | exact_match | True | 1.0000 | $0.000097 | 2.17 s |
| row_0317 | exact_match | True | 1.0000 | $0.000053 | 0.59 s |
| row_0320 | exact_match | True | 1.0000 | $0.000054 | 0.59 s |
| row_0443 | exact_match | True | 1.0000 | $0.000059 | 0.50 s |
| row_0444 | exact_match | True | 1.0000 | $0.000055 | 0.58 s |
| row_0445 | exact_match | True | 1.0000 | $0.000055 | 0.57 s |
| row_0446 | exact_match | True | 1.0000 | $0.000054 | 0.65 s |
| row_0453 | exact_match | True | 1.0000 | $0.000055 | 0.50 s |
| row_0454 | exact_match | True | 1.0000 | $0.000137 | 2.92 s |
| row_0455 | exact_match | True | 1.0000 | $0.000058 | 0.53 s |
| row_0458 | exact_match | True | 1.0000 | $0.000055 | 0.52 s |
| row_0460 | exact_match | True | 1.0000 | $0.000055 | 0.64 s |
| row_0463 | exact_match | False | 0.0000 | $0.000180 | 3.27 s |
| row_0466 | exact_match | True | 1.0000 | $0.000075 | 0.88 s |
| row_0469 | exact_match | True | 1.0000 | $0.000054 | 0.54 s |
| row_0471 | exact_match | True | 1.0000 | $0.000055 | 0.55 s |
| row_0475 | exact_match | True | 1.0000 | $0.000055 | 0.58 s |
| row_0476 | exact_match | True | 1.0000 | $0.000056 | 0.59 s |
| row_1404 | exact_match | True | 1.0000 | $0.000054 | 0.59 s |
| row_1406 | exact_match | True | 1.0000 | $0.000094 | 2.80 s |
| row_1407 | exact_match | False | 0.0000 | $0.000181 | 3.43 s |
| row_1412 | exact_match | True | 1.0000 | $0.000102 | 2.49 s |
| row_1414 | exact_match | False | 0.0000 | $0.000133 | 2.54 s |
| row_1417 | exact_match | True | 1.0000 | $0.000137 | 2.82 s |
| row_1418 | exact_match | True | 1.0000 | $0.000058 | 0.65 s |
| row_1421 | exact_match | True | 1.0000 | $0.000140 | 2.92 s |
| row_1422 | exact_match | True | 1.0000 | $0.000162 | 3.57 s |
| row_1425 | exact_match | False | 0.0000 | $0.000131 | 2.72 s |
| row_1429 | exact_match | False | 0.0000 | $0.000181 | 3.96 s |
| row_1430 | exact_match | True | 1.0000 | $0.000097 | 2.37 s |
| row_1433 | exact_match | True | 1.0000 | $0.000106 | 2.52 s |
| row_1437 | exact_match | True | 1.0000 | $0.000055 | 0.62 s |
| row_1438 | exact_match | True | 1.0000 | $0.000055 | 0.74 s |
| row_1081 | exact_match | True | 1.0000 | $0.000056 | 0.54 s |
| row_1082 | exact_match | True | 1.0000 | $0.000057 | 0.83 s |
| row_1084 | exact_match | True | 1.0000 | $0.000089 | 2.57 s |
| row_1089 | exact_match | True | 1.0000 | $0.000057 | 0.56 s |
| row_1093 | exact_match | True | 1.0000 | $0.000170 | 3.67 s |
| row_1095 | exact_match | True | 1.0000 | $0.000056 | 0.59 s |
| row_1096 | exact_match | True | 1.0000 | $0.000056 | 0.56 s |
| row_1105 | exact_match | True | 1.0000 | $0.000092 | 2.54 s |
| row_1106 | exact_match | True | 1.0000 | $0.000198 | 1.91 s |
| row_1107 | exact_match | True | 1.0000 | $0.000056 | 0.58 s |
| row_1111 | exact_match | True | 1.0000 | $0.000137 | 3.10 s |
| row_1113 | exact_match | False | 0.0000 | $0.000054 | 0.54 s |
| row_1114 | exact_match | True | 1.0000 | $0.000060 | 0.62 s |
| row_1118 | exact_match | True | 1.0000 | $0.000106 | 3.10 s |
| row_1119 | exact_match | True | 1.0000 | $0.000057 | 1.32 s |
| row_1963 | exact_match | True | 1.0000 | $0.000057 | 0.60 s |
| row_1964 | exact_match | True | 1.0000 | $0.000057 | 0.56 s |
| row_1968 | exact_match | True | 1.0000 | $0.000059 | 0.79 s |
| row_1976 | exact_match | True | 1.0000 | $0.000058 | 0.77 s |
| row_1977 | exact_match | True | 1.0000 | $0.000057 | 0.60 s |
| row_1981 | exact_match | True | 1.0000 | $0.000128 | 2.60 s |
| row_1983 | exact_match | True | 1.0000 | $0.000095 | 2.42 s |
| row_1987 | exact_match | True | 1.0000 | $0.000057 | 0.67 s |
| row_1988 | exact_match | True | 1.0000 | $0.000057 | 0.56 s |
| row_1991 | exact_match | True | 1.0000 | $0.000057 | 0.63 s |
| row_1992 | exact_match | True | 1.0000 | $0.000055 | 0.62 s |
| row_1993 | exact_match | True | 1.0000 | $0.000056 | 0.60 s |
| row_1994 | exact_match | True | 1.0000 | $0.000065 | 0.54 s |
| row_1998 | exact_match | True | 1.0000 | $0.000056 | 0.63 s |
| row_2000 | exact_match | True | 1.0000 | $0.000058 | 0.58 s |
| row_1681 | exact_match | True | 1.0000 | $0.000057 | 0.68 s |
| row_1682 | exact_match | True | 1.0000 | $0.000053 | 0.58 s |
| row_1685 | exact_match | True | 1.0000 | $0.000052 | 0.55 s |
| row_1686 | exact_match | True | 1.0000 | $0.000108 | 2.21 s |
| row_1690 | exact_match | True | 1.0000 | $0.000124 | 3.10 s |
| row_1696 | exact_match | True | 1.0000 | $0.000097 | 2.51 s |
| row_1700 | exact_match | True | 1.0000 | $0.000054 | 0.58 s |
| row_1703 | exact_match | True | 1.0000 | $0.000080 | 2.15 s |
| row_1705 | exact_match | True | 1.0000 | $0.000052 | 0.56 s |
| row_1706 | exact_match | True | 1.0000 | $0.000055 | 0.59 s |
| row_1707 | exact_match | True | 1.0000 | $0.000058 | 0.59 s |
| row_1712 | exact_match | True | 1.0000 | $0.000053 | 0.53 s |
| row_1713 | exact_match | True | 1.0000 | $0.000108 | 1.97 s |
| row_1714 | exact_match | True | 1.0000 | $0.000054 | 0.53 s |
| row_1716 | exact_match | True | 1.0000 | $0.000052 | 0.53 s |
| row_1761 | exact_match | True | 1.0000 | $0.000055 | 0.59 s |
| row_1762 | exact_match | True | 1.0000 | $0.000055 | 0.58 s |
| row_1765 | exact_match | True | 1.0000 | $0.000055 | 0.67 s |
| row_1766 | exact_match | True | 1.0000 | $0.000062 | 0.56 s |
| row_1767 | exact_match | True | 1.0000 | $0.000054 | 0.56 s |
| row_1768 | exact_match | True | 1.0000 | $0.000222 | 3.77 s |
| row_1769 | exact_match | True | 1.0000 | $0.000062 | 0.66 s |
| row_1776 | exact_match | True | 1.0000 | $0.000057 | 0.71 s |
| row_1785 | exact_match | True | 1.0000 | $0.000056 | 0.63 s |
| row_1788 | exact_match | True | 1.0000 | $0.000056 | 0.56 s |
| row_1789 | exact_match | True | 1.0000 | $0.000055 | 0.57 s |
| row_1790 | exact_match | True | 1.0000 | $0.000056 | 0.54 s |
| row_1791 | exact_match | True | 1.0000 | $0.000061 | 0.54 s |
| row_1792 | exact_match | True | 1.0000 | $0.000056 | 0.57 s |
| row_1795 | exact_match | True | 1.0000 | $0.000056 | 0.54 s |

### Labels

Macro F1 92% · accuracy 92% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "compromised_card" labeled "card_payment_not_recognised" (4 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 18 | 83% | 100% | 91% | — |
| card_delivery_estimate | 15 | 12 | 100% | 80% | 89% | card_arrival (3) |
| card_payment_not_recognised | 15 | 18 | 78% | 93% | 85% | compromised_card (1) |
| compromised_card | 15 | 13 | 85% | 73% | 79% | card_payment_not_recognised (4) |
| lost_or_stolen_card | 15 | 14 | 100% | 93% | 97% | compromised_card (1) |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 3 | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 14 | 1 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 4 | 11 | 0 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 1 | 14 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## openai/gpt-5.6-terra — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | False | 0.0000 | $0.001330 | 3.45 s |
| row_0005 | exact_match | True | 1.0000 | $0.000262 | 0.59 s |
| row_0008 | exact_match | True | 1.0000 | $0.000260 | 0.66 s |
| row_0013 | exact_match | True | 1.0000 | $0.000282 | 0.69 s |
| row_0016 | exact_match | False | 0.0000 | $0.000304 | 0.63 s |
| row_0017 | exact_match | True | 1.0000 | $0.000268 | 0.67 s |
| row_0018 | exact_match | True | 1.0000 | $0.000262 | 0.79 s |
| row_0019 | exact_match | True | 1.0000 | $0.000274 | 0.67 s |
| row_0021 | exact_match | True | 1.0000 | $0.000272 | 0.57 s |
| row_0022 | exact_match | True | 1.0000 | $0.000262 | 0.64 s |
| row_0031 | exact_match | True | 1.0000 | $0.000260 | 0.65 s |
| row_0037 | exact_match | True | 1.0000 | $0.000284 | 0.70 s |
| row_0038 | exact_match | True | 1.0000 | $0.000260 | 0.63 s |
| row_0039 | exact_match | True | 1.0000 | $0.000270 | 0.76 s |
| row_0040 | exact_match | True | 1.0000 | $0.000272 | 0.65 s |
| row_0282 | exact_match | False | 0.0000 | $0.000272 | 0.69 s |
| row_0283 | exact_match | False | 0.0000 | $0.000258 | 0.66 s |
| row_0284 | exact_match | True | 1.0000 | $0.000280 | 0.92 s |
| row_0289 | exact_match | True | 1.0000 | $0.000286 | 0.60 s |
| row_0291 | exact_match | True | 1.0000 | $0.000276 | 0.66 s |
| row_0292 | exact_match | True | 1.0000 | $0.000276 | 0.59 s |
| row_0293 | exact_match | False | 0.0000 | $0.000270 | 0.60 s |
| row_0298 | exact_match | True | 1.0000 | $0.000274 | 0.59 s |
| row_0302 | exact_match | True | 1.0000 | $0.000284 | 0.56 s |
| row_0305 | exact_match | False | 0.0000 | $0.000260 | 0.60 s |
| row_0312 | exact_match | False | 0.0000 | $0.000268 | 0.97 s |
| row_0313 | exact_match | False | 0.0000 | $0.000266 | 0.53 s |
| row_0314 | exact_match | False | 0.0000 | $0.000266 | 0.65 s |
| row_0317 | exact_match | False | 0.0000 | $0.000260 | 0.57 s |
| row_0320 | exact_match | False | 0.0000 | $0.000270 | 0.64 s |
| row_0443 | exact_match | True | 1.0000 | $0.000328 | 0.58 s |
| row_0444 | exact_match | True | 1.0000 | $0.000290 | 0.70 s |
| row_0445 | exact_match | True | 1.0000 | $0.000292 | 0.55 s |
| row_0446 | exact_match | True | 1.0000 | $0.000280 | 0.58 s |
| row_0453 | exact_match | True | 1.0000 | $0.000290 | 0.59 s |
| row_0454 | exact_match | True | 1.0000 | $0.000840 | 3.34 s |
| row_0455 | exact_match | True | 1.0000 | $0.000316 | 0.62 s |
| row_0458 | exact_match | True | 1.0000 | $0.000290 | 0.60 s |
| row_0460 | exact_match | True | 1.0000 | $0.000286 | 0.67 s |
| row_0463 | exact_match | True | 1.0000 | $0.000330 | 0.85 s |
| row_0466 | exact_match | True | 1.0000 | $0.000308 | 0.59 s |
| row_0469 | exact_match | True | 1.0000 | $0.000282 | 0.57 s |
| row_0471 | exact_match | True | 1.0000 | $0.000292 | 0.57 s |
| row_0475 | exact_match | True | 1.0000 | $0.000288 | 0.71 s |
| row_0476 | exact_match | True | 1.0000 | $0.000294 | 0.57 s |
| row_1404 | exact_match | True | 1.0000 | $0.000276 | 0.51 s |
| row_1406 | exact_match | True | 1.0000 | $0.000574 | 2.61 s |
| row_1407 | exact_match | False | 0.0000 | $0.000314 | 0.58 s |
| row_1412 | exact_match | True | 1.0000 | $0.000286 | 0.54 s |
| row_1414 | exact_match | False | 0.0000 | $0.001010 | 2.65 s |
| row_1417 | exact_match | True | 1.0000 | $0.000654 | 2.48 s |
| row_1418 | exact_match | True | 1.0000 | $0.000318 | 0.69 s |
| row_1421 | exact_match | True | 1.0000 | $0.000332 | 0.55 s |
| row_1422 | exact_match | False | 0.0000 | $0.000292 | 0.65 s |
| row_1425 | exact_match | True | 1.0000 | $0.000294 | 0.70 s |
| row_1429 | exact_match | True | 1.0000 | $0.000308 | 0.55 s |
| row_1430 | exact_match | True | 1.0000 | $0.000272 | 0.63 s |
| row_1433 | exact_match | True | 1.0000 | $0.000306 | 0.59 s |
| row_1437 | exact_match | True | 1.0000 | $0.000288 | 0.67 s |
| row_1438 | exact_match | True | 1.0000 | $0.000286 | 0.55 s |
| row_1081 | exact_match | True | 1.0000 | $0.000300 | 0.64 s |
| row_1082 | exact_match | True | 1.0000 | $0.000308 | 0.61 s |
| row_1084 | exact_match | True | 1.0000 | $0.000316 | 0.70 s |
| row_1089 | exact_match | True | 1.0000 | $0.000306 | 0.72 s |
| row_1093 | exact_match | False | 0.0000 | $0.000338 | 0.73 s |
| row_1095 | exact_match | True | 1.0000 | $0.000298 | 0.75 s |
| row_1096 | exact_match | True | 1.0000 | $0.000302 | 0.65 s |
| row_1105 | exact_match | True | 1.0000 | $0.000612 | 2.45 s |
| row_1106 | exact_match | True | 1.0000 | $0.000342 | 0.82 s |
| row_1107 | exact_match | True | 1.0000 | $0.000300 | 0.81 s |
| row_1111 | exact_match | False | 0.0000 | $0.000306 | 0.61 s |
| row_1113 | exact_match | True | 1.0000 | $0.000300 | 0.71 s |
| row_1114 | exact_match | True | 1.0000 | $0.000336 | 0.80 s |
| row_1118 | exact_match | True | 1.0000 | $0.000302 | 0.70 s |
| row_1119 | exact_match | True | 1.0000 | $0.000310 | 0.90 s |
| row_1963 | exact_match | True | 1.0000 | $0.000304 | 0.60 s |
| row_1964 | exact_match | True | 1.0000 | $0.000312 | 0.90 s |
| row_1968 | exact_match | True | 1.0000 | $0.000330 | 0.79 s |
| row_1976 | exact_match | True | 1.0000 | $0.000314 | 0.63 s |
| row_1977 | exact_match | True | 1.0000 | $0.000304 | 0.80 s |
| row_1981 | exact_match | True | 1.0000 | $0.000342 | 0.60 s |
| row_1983 | exact_match | True | 1.0000 | $0.000342 | 0.75 s |
| row_1987 | exact_match | True | 1.0000 | $0.000304 | 0.81 s |
| row_1988 | exact_match | True | 1.0000 | $0.000310 | 0.84 s |
| row_1991 | exact_match | True | 1.0000 | $0.000312 | 1.34 s |
| row_1992 | exact_match | True | 1.0000 | $0.000292 | 0.79 s |
| row_1993 | exact_match | True | 1.0000 | $0.000302 | 0.76 s |
| row_1994 | exact_match | True | 1.0000 | $0.000386 | 0.62 s |
| row_1998 | exact_match | True | 1.0000 | $0.000296 | 0.59 s |
| row_2000 | exact_match | True | 1.0000 | $0.000316 | 0.74 s |
| row_1681 | exact_match | True | 1.0000 | $0.000310 | 0.93 s |
| row_1682 | exact_match | True | 1.0000 | $0.000266 | 0.77 s |
| row_1685 | exact_match | True | 1.0000 | $0.000260 | 0.65 s |
| row_1686 | exact_match | True | 1.0000 | $0.000310 | 0.74 s |
| row_1690 | exact_match | True | 1.0000 | $0.000728 | 2.81 s |
| row_1696 | exact_match | True | 1.0000 | $0.000664 | 2.33 s |
| row_1700 | exact_match | True | 1.0000 | $0.000282 | 0.55 s |
| row_1703 | exact_match | True | 1.0000 | $0.000262 | 0.71 s |
| row_1705 | exact_match | True | 1.0000 | $0.000262 | 0.64 s |
| row_1706 | exact_match | True | 1.0000 | $0.000284 | 0.65 s |
| row_1707 | exact_match | True | 1.0000 | $0.000316 | 0.60 s |
| row_1712 | exact_match | True | 1.0000 | $0.000272 | 0.59 s |
| row_1713 | exact_match | True | 1.0000 | $0.001330 | 3.68 s |
| row_1714 | exact_match | True | 1.0000 | $0.000280 | 0.79 s |
| row_1716 | exact_match | True | 1.0000 | $0.000258 | 0.65 s |
| row_1761 | exact_match | True | 1.0000 | $0.000290 | 0.64 s |
| row_1762 | exact_match | True | 1.0000 | $0.000288 | 0.64 s |
| row_1765 | exact_match | True | 1.0000 | $0.000286 | 0.72 s |
| row_1766 | exact_match | True | 1.0000 | $0.000358 | 0.56 s |
| row_1767 | exact_match | True | 1.0000 | $0.000534 | 2.38 s |
| row_1768 | exact_match | True | 1.0000 | $0.000290 | 0.66 s |
| row_1769 | exact_match | True | 1.0000 | $0.000360 | 0.69 s |
| row_1776 | exact_match | True | 1.0000 | $0.000306 | 0.67 s |
| row_1785 | exact_match | True | 1.0000 | $0.000296 | 0.63 s |
| row_1788 | exact_match | True | 1.0000 | $0.000294 | 0.71 s |
| row_1789 | exact_match | True | 1.0000 | $0.000292 | 0.89 s |
| row_1790 | exact_match | True | 1.0000 | $0.000294 | 0.59 s |
| row_1791 | exact_match | True | 1.0000 | $0.000686 | 2.66 s |
| row_1792 | exact_match | True | 1.0000 | $0.000300 | 0.61 s |
| row_1795 | exact_match | True | 1.0000 | $0.000302 | 0.62 s |

### Labels

Macro F1 86% · accuracy 87% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_delivery_estimate" labeled "card_arrival" (9 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 22 | 59% | 87% | 70% | lost_or_stolen_card (1) |
| card_delivery_estimate | 15 | 7 | 86% | 40% | 55% | card_arrival (9) |
| card_payment_not_recognised | 15 | 15 | 87% | 87% | 87% | compromised_card (2) |
| compromised_card | 15 | 14 | 86% | 80% | 83% | card_payment_not_recognised (2) |
| lost_or_stolen_card | 15 | 17 | 88% | 100% | 94% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 13 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| card_delivery_estimate | 9 | 6 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 13 | 2 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 2 | 12 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## openai/gpt-5.6-terra — prompt `definitions`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.001376 | 3.50 s |
| row_0005 | exact_match | True | 1.0000 | $0.000524 | 0.74 s |
| row_0008 | exact_match | True | 1.0000 | $0.000522 | 0.61 s |
| row_0013 | exact_match | True | 1.0000 | $0.000544 | 0.76 s |
| row_0016 | exact_match | True | 1.0000 | $0.000554 | 0.63 s |
| row_0017 | exact_match | True | 1.0000 | $0.000530 | 0.68 s |
| row_0018 | exact_match | True | 1.0000 | $0.000524 | 0.74 s |
| row_0019 | exact_match | True | 1.0000 | $0.000536 | 0.75 s |
| row_0021 | exact_match | True | 1.0000 | $0.000534 | 0.66 s |
| row_0022 | exact_match | True | 1.0000 | $0.000524 | 0.78 s |
| row_0031 | exact_match | True | 1.0000 | $0.000522 | 0.75 s |
| row_0037 | exact_match | True | 1.0000 | $0.000546 | 1.05 s |
| row_0038 | exact_match | True | 1.0000 | $0.000522 | 0.66 s |
| row_0039 | exact_match | True | 1.0000 | $0.000532 | 0.77 s |
| row_0040 | exact_match | True | 1.0000 | $0.000534 | 0.71 s |
| row_0282 | exact_match | False | 0.0000 | $0.000534 | 0.79 s |
| row_0283 | exact_match | True | 1.0000 | $0.000532 | 0.82 s |
| row_0284 | exact_match | True | 1.0000 | $0.000542 | 0.74 s |
| row_0289 | exact_match | True | 1.0000 | $0.000548 | 0.79 s |
| row_0291 | exact_match | True | 1.0000 | $0.000538 | 0.79 s |
| row_0292 | exact_match | True | 1.0000 | $0.000538 | 0.93 s |
| row_0293 | exact_match | True | 1.0000 | $0.000544 | 1.03 s |
| row_0298 | exact_match | True | 1.0000 | $0.000536 | 0.68 s |
| row_0302 | exact_match | False | 0.0000 | $0.000534 | 0.80 s |
| row_0305 | exact_match | True | 1.0000 | $0.000534 | 0.78 s |
| row_0312 | exact_match | True | 1.0000 | $0.000542 | 0.69 s |
| row_0313 | exact_match | False | 0.0000 | $0.000528 | 0.81 s |
| row_0314 | exact_match | True | 1.0000 | $0.000888 | 2.55 s |
| row_0317 | exact_match | False | 0.0000 | $0.000522 | 0.79 s |
| row_0320 | exact_match | True | 1.0000 | $0.000544 | 0.74 s |
| row_0443 | exact_match | True | 1.0000 | $0.000590 | 0.77 s |
| row_0444 | exact_match | True | 1.0000 | $0.000552 | 0.69 s |
| row_0445 | exact_match | True | 1.0000 | $0.000554 | 0.77 s |
| row_0446 | exact_match | True | 1.0000 | $0.000542 | 0.80 s |
| row_0453 | exact_match | True | 1.0000 | $0.000552 | 0.86 s |
| row_0454 | exact_match | True | 1.0000 | $0.000802 | 1.15 s |
| row_0455 | exact_match | True | 1.0000 | $0.000578 | 0.68 s |
| row_0458 | exact_match | True | 1.0000 | $0.000552 | 1.15 s |
| row_0460 | exact_match | True | 1.0000 | $0.000548 | 0.77 s |
| row_0463 | exact_match | True | 1.0000 | $0.000592 | 0.76 s |
| row_0466 | exact_match | True | 1.0000 | $0.000570 | 0.71 s |
| row_0469 | exact_match | True | 1.0000 | $0.000544 | 0.84 s |
| row_0471 | exact_match | True | 1.0000 | $0.000554 | 0.85 s |
| row_0475 | exact_match | True | 1.0000 | $0.000550 | 0.71 s |
| row_0476 | exact_match | True | 1.0000 | $0.000556 | 0.74 s |
| row_1404 | exact_match | True | 1.0000 | $0.000538 | 0.86 s |
| row_1406 | exact_match | True | 1.0000 | $0.000536 | 0.80 s |
| row_1407 | exact_match | True | 1.0000 | $0.000552 | 0.78 s |
| row_1412 | exact_match | True | 1.0000 | $0.000548 | 0.80 s |
| row_1414 | exact_match | False | 0.0000 | $0.001032 | 2.58 s |
| row_1417 | exact_match | True | 1.0000 | $0.000988 | 2.75 s |
| row_1418 | exact_match | True | 1.0000 | $0.000580 | 0.65 s |
| row_1421 | exact_match | True | 1.0000 | $0.000594 | 0.79 s |
| row_1422 | exact_match | False | 0.0000 | $0.000554 | 0.96 s |
| row_1425 | exact_match | True | 1.0000 | $0.000556 | 0.67 s |
| row_1429 | exact_match | True | 1.0000 | $0.000570 | 0.83 s |
| row_1430 | exact_match | True | 1.0000 | $0.000534 | 0.65 s |
| row_1433 | exact_match | True | 1.0000 | $0.000568 | 0.88 s |
| row_1437 | exact_match | True | 1.0000 | $0.000550 | 0.71 s |
| row_1438 | exact_match | True | 1.0000 | $0.000548 | 0.73 s |
| row_1081 | exact_match | True | 1.0000 | $0.000562 | 0.93 s |
| row_1082 | exact_match | True | 1.0000 | $0.000570 | 0.78 s |
| row_1084 | exact_match | True | 1.0000 | $0.000578 | 0.77 s |
| row_1089 | exact_match | True | 1.0000 | $0.000568 | 1.05 s |
| row_1093 | exact_match | True | 1.0000 | $0.000624 | 0.90 s |
| row_1095 | exact_match | True | 1.0000 | $0.000560 | 0.87 s |
| row_1096 | exact_match | True | 1.0000 | $0.000564 | 1.00 s |
| row_1105 | exact_match | True | 1.0000 | $0.000910 | 2.54 s |
| row_1106 | exact_match | False | 0.0000 | $0.000580 | 0.72 s |
| row_1107 | exact_match | True | 1.0000 | $0.000562 | 0.75 s |
| row_1111 | exact_match | True | 1.0000 | $0.000964 | 2.80 s |
| row_1113 | exact_match | False | 0.0000 | $0.000538 | 0.74 s |
| row_1114 | exact_match | True | 1.0000 | $0.000598 | 0.77 s |
| row_1118 | exact_match | True | 1.0000 | $0.000564 | 0.80 s |
| row_1119 | exact_match | True | 1.0000 | $0.000572 | 0.77 s |
| row_1963 | exact_match | True | 1.0000 | $0.000566 | 0.71 s |
| row_1964 | exact_match | True | 1.0000 | $0.000574 | 0.91 s |
| row_1968 | exact_match | True | 1.0000 | $0.000592 | 0.80 s |
| row_1976 | exact_match | True | 1.0000 | $0.000576 | 0.73 s |
| row_1977 | exact_match | True | 1.0000 | $0.000566 | 0.88 s |
| row_1981 | exact_match | True | 1.0000 | $0.000604 | 0.75 s |
| row_1983 | exact_match | True | 1.0000 | $0.000604 | 0.83 s |
| row_1987 | exact_match | True | 1.0000 | $0.000566 | 0.73 s |
| row_1988 | exact_match | True | 1.0000 | $0.000572 | 0.85 s |
| row_1991 | exact_match | True | 1.0000 | $0.000574 | 0.80 s |
| row_1992 | exact_match | True | 1.0000 | $0.000554 | 0.85 s |
| row_1993 | exact_match | True | 1.0000 | $0.000564 | 0.74 s |
| row_1994 | exact_match | True | 1.0000 | $0.000648 | 0.76 s |
| row_1998 | exact_match | True | 1.0000 | $0.000558 | 0.75 s |
| row_2000 | exact_match | True | 1.0000 | $0.000578 | 0.77 s |
| row_1681 | exact_match | True | 1.0000 | $0.000572 | 0.75 s |
| row_1682 | exact_match | True | 1.0000 | $0.000528 | 0.64 s |
| row_1685 | exact_match | True | 1.0000 | $0.000522 | 0.78 s |
| row_1686 | exact_match | True | 1.0000 | $0.000572 | 0.71 s |
| row_1690 | exact_match | True | 1.0000 | $0.000546 | 0.79 s |
| row_1696 | exact_match | True | 1.0000 | $0.000806 | 2.40 s |
| row_1700 | exact_match | True | 1.0000 | $0.000544 | 0.64 s |
| row_1703 | exact_match | True | 1.0000 | $0.000524 | 0.72 s |
| row_1705 | exact_match | True | 1.0000 | $0.000524 | 0.67 s |
| row_1706 | exact_match | True | 1.0000 | $0.000546 | 0.67 s |
| row_1707 | exact_match | True | 1.0000 | $0.000578 | 0.63 s |
| row_1712 | exact_match | True | 1.0000 | $0.000534 | 0.73 s |
| row_1713 | exact_match | True | 1.0000 | $0.000968 | 2.70 s |
| row_1714 | exact_match | True | 1.0000 | $0.000542 | 0.94 s |
| row_1716 | exact_match | True | 1.0000 | $0.000520 | 0.86 s |
| row_1761 | exact_match | True | 1.0000 | $0.000552 | 0.75 s |
| row_1762 | exact_match | True | 1.0000 | $0.000550 | 0.69 s |
| row_1765 | exact_match | True | 1.0000 | $0.000548 | 0.67 s |
| row_1766 | exact_match | True | 1.0000 | $0.000620 | 0.92 s |
| row_1767 | exact_match | True | 1.0000 | $0.000544 | 0.72 s |
| row_1768 | exact_match | True | 1.0000 | $0.000552 | 0.91 s |
| row_1769 | exact_match | True | 1.0000 | $0.000622 | 0.69 s |
| row_1776 | exact_match | True | 1.0000 | $0.000568 | 0.67 s |
| row_1785 | exact_match | True | 1.0000 | $0.000558 | 0.87 s |
| row_1788 | exact_match | True | 1.0000 | $0.000556 | 0.75 s |
| row_1789 | exact_match | True | 1.0000 | $0.000554 | 0.68 s |
| row_1790 | exact_match | True | 1.0000 | $0.000556 | 0.74 s |
| row_1791 | exact_match | True | 1.0000 | $0.000828 | 1.18 s |
| row_1792 | exact_match | True | 1.0000 | $0.000562 | 0.66 s |
| row_1795 | exact_match | True | 1.0000 | $0.000564 | 0.73 s |

### Labels

Macro F1 93% · accuracy 93% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_delivery_estimate" labeled "card_arrival" (4 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 19 | 79% | 100% | 88% | — |
| card_delivery_estimate | 15 | 11 | 100% | 73% | 85% | card_arrival (4) |
| card_payment_not_recognised | 15 | 14 | 93% | 87% | 90% | compromised_card (2) |
| compromised_card | 15 | 15 | 87% | 87% | 87% | card_payment_not_recognised (1) |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 4 | 11 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 13 | 2 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 1 | 13 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## Quality by tag — best combo (mistralai/mistral-5-flash / labels)

| Tag | Cases | Quality | Errors | |
| --- | --- | --- | --- | --- |
| card_security | 30 | 97% | 0 |  |
| delivery | 30 | 90% | 0 |  |
| refund | 30 | 100% | 0 |  |
| unexpected_payment | 30 | 90% | 0 |  |

## Recommendation

- **Best quality:** mistralai/mistral-5-flash / labels (94.2%, 95% CI 88–97%)
- **Within noise:** anthropic/claude-haiku-5.5 / labels (93.3%), google/gemini-3.1-flash-lite / definitions (93.3%) and 5 more — not distinguishable from the best at 95%; add test cases to separate them.
- **Best value:** anthropic/claude-haiku-5.5 / labels (93.3% · $0.0034)
- **Fastest:** anthropic/claude-haiku-5.5 / definitions (p50 0.49 s · 90.8%)
