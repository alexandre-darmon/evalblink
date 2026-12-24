# Support triage

- **Run ID:** 2026-12-24_211710_support-triage
- **Timestamp:** 2026-12-24_211710
- **Temperature:** 0
- **Max tokens:** 2048
- **CI gate:** none

## Summary

| Model | Prompt | Score | 95% CI | Pass/Scored | Errors | Prompt tok | Completion tok | Cost | p50 latency | p95 latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| minimax/minimax-m3.1-flash | labels | 77.5% | 69–84% | 93/120 | 0 | 33568 | 12421 | $0.006261 | 0.53 s | 1.38 s |

## minimax/minimax-m3.1-flash — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000100 | 0.97 s |
| row_0005 | exact_match | True | 1.0000 | $0.000077 | 0.99 s |
| row_0008 | exact_match | True | 1.0000 | $0.000098 | 0.99 s |
| row_0013 | exact_match | True | 1.0000 | $0.000114 | 0.85 s |
| row_0016 | exact_match | False | 0.0000 | $0.000022 | 0.39 s |
| row_0017 | exact_match | False | 0.0000 | $0.000080 | 0.80 s |
| row_0018 | exact_match | False | 0.0000 | $0.000046 | 0.71 s |
| row_0019 | exact_match | True | 1.0000 | $0.000308 | 3.17 s |
| row_0021 | exact_match | False | 0.0000 | $0.000170 | 1.01 s |
| row_0022 | exact_match | True | 1.0000 | $0.000088 | 1.22 s |
| row_0031 | exact_match | True | 1.0000 | $0.000105 | 1.16 s |
| row_0037 | exact_match | True | 1.0000 | $0.000122 | 1.07 s |
| row_0038 | exact_match | False | 0.0000 | $0.000045 | 0.56 s |
| row_0039 | exact_match | False | 0.0000 | $0.000087 | 0.67 s |
| row_0040 | exact_match | False | 0.0000 | $0.000057 | 0.58 s |
| row_0282 | exact_match | False | 0.0000 | $0.000089 | 0.95 s |
| row_0283 | exact_match | True | 1.0000 | $0.000135 | 1.63 s |
| row_0284 | exact_match | True | 1.0000 | $0.000019 | 0.43 s |
| row_0289 | exact_match | True | 1.0000 | $0.000015 | 0.42 s |
| row_0291 | exact_match | True | 1.0000 | $0.000014 | 0.39 s |
| row_0292 | exact_match | True | 1.0000 | $0.000048 | 0.62 s |
| row_0293 | exact_match | True | 1.0000 | $0.000070 | 1.02 s |
| row_0298 | exact_match | True | 1.0000 | $0.000046 | 0.55 s |
| row_0302 | exact_match | True | 1.0000 | $0.000025 | 0.35 s |
| row_0305 | exact_match | True | 1.0000 | $0.000062 | 0.52 s |
| row_0312 | exact_match | True | 1.0000 | $0.000017 | 0.23 s |
| row_0313 | exact_match | False | 0.0000 | $0.000048 | 0.67 s |
| row_0314 | exact_match | True | 1.0000 | $0.000122 | 1.37 s |
| row_0317 | exact_match | True | 1.0000 | $0.000078 | 0.78 s |
| row_0320 | exact_match | True | 1.0000 | $0.000018 | 0.36 s |
| row_0443 | exact_match | True | 1.0000 | $0.000056 | 0.41 s |
| row_0444 | exact_match | True | 1.0000 | $0.000036 | 0.47 s |
| row_0445 | exact_match | True | 1.0000 | $0.000019 | 0.60 s |
| row_0446 | exact_match | True | 1.0000 | $0.000015 | 0.24 s |
| row_0453 | exact_match | True | 1.0000 | $0.000016 | 0.36 s |
| row_0454 | exact_match | True | 1.0000 | $0.000044 | 0.52 s |
| row_0455 | exact_match | True | 1.0000 | $0.000022 | 0.34 s |
| row_0458 | exact_match | True | 1.0000 | $0.000018 | 0.65 s |
| row_0460 | exact_match | True | 1.0000 | $0.000018 | 0.62 s |
| row_0463 | exact_match | True | 1.0000 | $0.000025 | 0.60 s |
| row_0466 | exact_match | True | 1.0000 | $0.000017 | 0.45 s |
| row_0469 | exact_match | True | 1.0000 | $0.000014 | 0.48 s |
| row_0471 | exact_match | True | 1.0000 | $0.000018 | 0.29 s |
| row_0475 | exact_match | True | 1.0000 | $0.000040 | 0.55 s |
| row_0476 | exact_match | True | 1.0000 | $0.000017 | 0.37 s |
| row_1404 | exact_match | True | 1.0000 | $0.000052 | 0.47 s |
| row_1406 | exact_match | True | 1.0000 | $0.000035 | 0.48 s |
| row_1407 | exact_match | True | 1.0000 | $0.000072 | 1.09 s |
| row_1412 | exact_match | True | 1.0000 | $0.000053 | 0.79 s |
| row_1414 | exact_match | True | 1.0000 | $0.000044 | 0.74 s |
| row_1417 | exact_match | True | 1.0000 | $0.000031 | 0.68 s |
| row_1418 | exact_match | True | 1.0000 | $0.000056 | 0.91 s |
| row_1421 | exact_match | True | 1.0000 | $0.000055 | 0.80 s |
| row_1422 | exact_match | False | 0.0000 | $0.000095 | 1.12 s |
| row_1425 | exact_match | False | 0.0000 | $0.000063 | 0.57 s |
| row_1429 | exact_match | False | 0.0000 | $0.000115 | 1.55 s |
| row_1430 | exact_match | True | 1.0000 | $0.000026 | 0.40 s |
| row_1433 | exact_match | True | 1.0000 | $0.000121 | 1.62 s |
| row_1437 | exact_match | True | 1.0000 | $0.000033 | 0.53 s |
| row_1438 | exact_match | True | 1.0000 | $0.000039 | 0.46 s |
| row_1081 | exact_match | True | 1.0000 | $0.000032 | 0.39 s |
| row_1082 | exact_match | True | 1.0000 | $0.000028 | 0.52 s |
| row_1084 | exact_match | True | 1.0000 | $0.000023 | 0.88 s |
| row_1089 | exact_match | True | 1.0000 | $0.000030 | 0.31 s |
| row_1093 | exact_match | True | 1.0000 | $0.000085 | 1.05 s |
| row_1095 | exact_match | True | 1.0000 | $0.000039 | 0.70 s |
| row_1096 | exact_match | True | 1.0000 | $0.000018 | 0.80 s |
| row_1105 | exact_match | True | 1.0000 | $0.000103 | 0.77 s |
| row_1106 | exact_match | False | 0.0000 | $0.000215 | 1.91 s |
| row_1107 | exact_match | True | 1.0000 | $0.000019 | 0.26 s |
| row_1111 | exact_match | False | 0.0000 | $0.000242 | 1.76 s |
| row_1113 | exact_match | True | 1.0000 | $0.000034 | 0.83 s |
| row_1114 | exact_match | True | 1.0000 | $0.000040 | 0.53 s |
| row_1118 | exact_match | True | 1.0000 | $0.000057 | 0.59 s |
| row_1119 | exact_match | True | 1.0000 | $0.000035 | 0.43 s |
| row_1963 | exact_match | True | 1.0000 | $0.000031 | 0.46 s |
| row_1964 | exact_match | True | 1.0000 | $0.000008 | 0.35 s |
| row_1968 | exact_match | True | 1.0000 | $0.000044 | 0.33 s |
| row_1976 | exact_match | True | 1.0000 | $0.000033 | 0.46 s |
| row_1977 | exact_match | True | 1.0000 | $0.000021 | 0.42 s |
| row_1981 | exact_match | True | 1.0000 | $0.000051 | 0.49 s |
| row_1983 | exact_match | True | 1.0000 | $0.000065 | 0.61 s |
| row_1987 | exact_match | True | 1.0000 | $0.000030 | 0.96 s |
| row_1988 | exact_match | True | 1.0000 | $0.000008 | 0.34 s |
| row_1991 | exact_match | True | 1.0000 | $0.000010 | 0.17 s |
| row_1992 | exact_match | True | 1.0000 | $0.000007 | 0.44 s |
| row_1993 | exact_match | True | 1.0000 | $0.000032 | 0.69 s |
| row_1994 | exact_match | True | 1.0000 | $0.000062 | 0.98 s |
| row_1998 | exact_match | True | 1.0000 | $0.000031 | 0.60 s |
| row_2000 | exact_match | True | 1.0000 | $0.000038 | 0.46 s |
| row_1681 | exact_match | True | 1.0000 | $0.000021 | 0.35 s |
| row_1682 | exact_match | True | 1.0000 | $0.000021 | 0.25 s |
| row_1685 | exact_match | True | 1.0000 | $0.000017 | 0.31 s |
| row_1686 | exact_match | True | 1.0000 | $0.000055 | 0.50 s |
| row_1690 | exact_match | True | 1.0000 | $0.000074 | 0.72 s |
| row_1696 | exact_match | True | 1.0000 | $0.000038 | 0.54 s |
| row_1700 | exact_match | True | 1.0000 | $0.000021 | 0.41 s |
| row_1703 | exact_match | True | 1.0000 | $0.000047 | 0.59 s |
| row_1705 | exact_match | True | 1.0000 | $0.000030 | 0.25 s |
| row_1706 | exact_match | True | 1.0000 | $0.000021 | 0.42 s |
| row_1707 | exact_match | True | 1.0000 | $0.000027 | 0.40 s |
| row_1712 | exact_match | True | 1.0000 | $0.000020 | 0.49 s |
| row_1713 | exact_match | True | 1.0000 | $0.000123 | 1.05 s |
| row_1714 | exact_match | True | 1.0000 | $0.000033 | 0.51 s |
| row_1716 | exact_match | True | 1.0000 | $0.000050 | 0.63 s |
| row_1761 | exact_match | False | 0.0000 | $0.000019 | 0.29 s |
| row_1762 | exact_match | False | 0.0000 | $0.000033 | 0.35 s |
| row_1765 | exact_match | False | 0.0000 | $0.000037 | 0.36 s |
| row_1766 | exact_match | True | 1.0000 | $0.000022 | 0.50 s |
| row_1767 | exact_match | False | 0.0000 | $0.000030 | 0.49 s |
| row_1768 | exact_match | True | 1.0000 | $0.000133 | 0.99 s |
| row_1769 | exact_match | False | 0.0000 | $0.000018 | 0.36 s |
| row_1776 | exact_match | False | 0.0000 | $0.000050 | 0.49 s |
| row_1785 | exact_match | False | 0.0000 | $0.000049 | 0.92 s |
| row_1788 | exact_match | False | 0.0000 | $0.000029 | 0.44 s |
| row_1789 | exact_match | False | 0.0000 | $0.000020 | 0.20 s |
| row_1790 | exact_match | False | 0.0000 | $0.000030 | 0.48 s |
| row_1791 | exact_match | False | 0.0000 | $0.000042 | 0.52 s |
| row_1792 | exact_match | False | 0.0000 | $0.000054 | 0.55 s |
| row_1795 | exact_match | False | 0.0000 | $0.000035 | 0.41 s |

### Labels

Macro F1 79% · accuracy 78% over 120 case(s), 8 labels · 13 replies were not a label.

**To fix first**

1. 13 of 120 replies were not one of the labels (e.g. "Refund_not_showingup"): ask for the label alone, from the list, and fix this first.
2. Most frequent confusion: "card_arrival" labeled "card_delivery_estimate" (7 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.
3. "Refund_not_showing_up" is found in 2 of 15 cases (recall 13%): describe it more precisely, or add an example of it.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 10 | 80% | 53% | 64% | card_delivery_estimate (7) |
| card_delivery_estimate | 15 | 20 | 65% | 87% | 74% | card_arrival (2) |
| card_payment_not_recognised | 15 | 15 | 87% | 87% | 87% | compromised_card (2) |
| compromised_card | 15 | 14 | 86% | 80% | 83% | card_payment_not_recognised (2) |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 2 | 100% | 13% | 24% | not a label (13) |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice | not a label |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 8 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 2 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 13 | 2 | 0 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 2 | 12 | 1 | 0 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 13 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |

## Quality by tag — best combo (minimax/minimax-m3.1-flash / labels)

| Tag | Cases | Quality | Errors | |
| --- | --- | --- | --- | --- |
| refund | 30 | 57% | 0 | ⚠️ |
| card_security | 30 | 90% | 0 |  |
| delivery | 30 | 70% | 0 |  |
| unexpected_payment | 30 | 93% | 0 |  |

## Recommendation

- **Best quality:** minimax/minimax-m3.1-flash / labels (77.5%, 95% CI 69–84%)
- **Best value:** minimax/minimax-m3.1-flash / labels (77.5% · $0.0063)
- ⚠️ **Warning:** `refund` quality is below 70%.
