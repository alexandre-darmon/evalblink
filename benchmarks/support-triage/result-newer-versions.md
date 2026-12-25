# Support triage

- **Run ID:** 2026-12-25_085102_support-triage
- **Timestamp:** 2026-12-25_085102
- **Temperature:** 0
- **Max tokens:** 2048
- **CI gate:** none

## Summary

| Model | Prompt | Score | 95% CI | Pass/Scored | Errors | Prompt tok | Completion tok | Cost | p50 latency | p95 latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| openai/gpt-6-luna | labels | 90.0% | 83–94% | 108/120 | 0 | 11593 | 5524 | $0.003921 | 2.07 s | 2.71 s |
| openai/gpt-6.1-terra | labels | 93.3% | 87–97% | 112/120 | 0 | 11593 | 4033 | $0.031758 | 2.25 s | 3.58 s |
| google/gemini-3.5-flash-lite | labels | 84.2% | 77–90% | 101/120 | 0 | 11671 | 634 | $0.005086 | 0.89 s | 1.52 s |

## openai/gpt-6-luna — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000071 | 1.79 s |
| row_0005 | exact_match | True | 1.0000 | $0.000021 | 2.17 s |
| row_0008 | exact_match | True | 1.0000 | $0.000030 | 2.23 s |
| row_0013 | exact_match | True | 1.0000 | $0.000041 | 2.63 s |
| row_0016 | exact_match | False | 0.0000 | $0.000020 | 2.54 s |
| row_0017 | exact_match | True | 1.0000 | $0.000059 | 2.99 s |
| row_0018 | exact_match | True | 1.0000 | $0.000043 | 2.80 s |
| row_0019 | exact_match | True | 1.0000 | $0.000077 | 3.20 s |
| row_0021 | exact_match | True | 1.0000 | $0.000054 | 2.91 s |
| row_0022 | exact_match | True | 1.0000 | $0.000065 | 3.19 s |
| row_0031 | exact_match | True | 1.0000 | $0.000025 | 2.11 s |
| row_0037 | exact_match | False | 0.0000 | $0.000051 | 2.67 s |
| row_0038 | exact_match | False | 0.0000 | $0.000033 | 2.28 s |
| row_0039 | exact_match | False | 0.0000 | $0.000024 | 1.97 s |
| row_0040 | exact_match | False | 0.0000 | $0.000040 | 2.16 s |
| row_0282 | exact_match | False | 0.0000 | $0.000036 | 2.11 s |
| row_0283 | exact_match | False | 0.0000 | $0.000039 | 2.28 s |
| row_0284 | exact_match | True | 1.0000 | $0.000024 | 2.17 s |
| row_0289 | exact_match | True | 1.0000 | $0.000025 | 1.95 s |
| row_0291 | exact_match | True | 1.0000 | $0.000019 | 2.57 s |
| row_0292 | exact_match | True | 1.0000 | $0.000032 | 1.85 s |
| row_0293 | exact_match | True | 1.0000 | $0.000041 | 2.26 s |
| row_0298 | exact_match | True | 1.0000 | $0.000039 | 2.31 s |
| row_0302 | exact_match | True | 1.0000 | $0.000026 | 1.81 s |
| row_0305 | exact_match | True | 1.0000 | $0.000035 | 2.01 s |
| row_0312 | exact_match | True | 1.0000 | $0.000028 | 1.97 s |
| row_0313 | exact_match | True | 1.0000 | $0.000072 | 1.47 s |
| row_0314 | exact_match | False | 0.0000 | $0.000068 | 2.66 s |
| row_0317 | exact_match | True | 1.0000 | $0.000037 | 2.31 s |
| row_0320 | exact_match | True | 1.0000 | $0.000037 | 2.32 s |
| row_0443 | exact_match | True | 1.0000 | $0.000025 | 2.02 s |
| row_0444 | exact_match | True | 1.0000 | $0.000026 | 1.99 s |
| row_0445 | exact_match | True | 1.0000 | $0.000022 | 0.84 s |
| row_0446 | exact_match | True | 1.0000 | $0.000021 | 0.80 s |
| row_0453 | exact_match | True | 1.0000 | $0.000021 | 1.83 s |
| row_0454 | exact_match | True | 1.0000 | $0.000031 | 2.06 s |
| row_0455 | exact_match | True | 1.0000 | $0.000022 | 0.79 s |
| row_0458 | exact_match | True | 1.0000 | $0.000023 | 0.85 s |
| row_0460 | exact_match | True | 1.0000 | $0.000021 | 2.05 s |
| row_0463 | exact_match | True | 1.0000 | $0.000041 | 2.19 s |
| row_0466 | exact_match | True | 1.0000 | $0.000023 | 1.92 s |
| row_0469 | exact_match | True | 1.0000 | $0.000022 | 1.87 s |
| row_0471 | exact_match | True | 1.0000 | $0.000022 | 0.80 s |
| row_0475 | exact_match | True | 1.0000 | $0.000019 | 0.82 s |
| row_0476 | exact_match | True | 1.0000 | $0.000021 | 1.19 s |
| row_1404 | exact_match | True | 1.0000 | $0.000024 | 1.81 s |
| row_1406 | exact_match | True | 1.0000 | $0.000027 | 0.98 s |
| row_1407 | exact_match | False | 0.0000 | $0.000057 | 2.62 s |
| row_1412 | exact_match | True | 1.0000 | $0.000036 | 2.37 s |
| row_1414 | exact_match | False | 0.0000 | $0.000049 | 2.36 s |
| row_1417 | exact_match | True | 1.0000 | $0.000049 | 2.46 s |
| row_1418 | exact_match | True | 1.0000 | $0.000030 | 2.04 s |
| row_1421 | exact_match | True | 1.0000 | $0.000029 | 2.70 s |
| row_1422 | exact_match | False | 0.0000 | $0.000046 | 2.29 s |
| row_1425 | exact_match | False | 0.0000 | $0.000045 | 2.59 s |
| row_1429 | exact_match | True | 1.0000 | $0.000031 | 2.15 s |
| row_1430 | exact_match | True | 1.0000 | $0.000041 | 2.30 s |
| row_1433 | exact_match | True | 1.0000 | $0.000035 | 2.25 s |
| row_1437 | exact_match | True | 1.0000 | $0.000026 | 2.15 s |
| row_1438 | exact_match | True | 1.0000 | $0.000025 | 2.05 s |
| row_1081 | exact_match | True | 1.0000 | $0.000032 | 2.19 s |
| row_1082 | exact_match | True | 1.0000 | $0.000035 | 2.57 s |
| row_1084 | exact_match | True | 1.0000 | $0.000032 | 2.41 s |
| row_1089 | exact_match | True | 1.0000 | $0.000035 | 2.19 s |
| row_1093 | exact_match | True | 1.0000 | $0.000059 | 2.80 s |
| row_1095 | exact_match | True | 1.0000 | $0.000032 | 2.17 s |
| row_1096 | exact_match | True | 1.0000 | $0.000036 | 2.24 s |
| row_1105 | exact_match | True | 1.0000 | $0.000044 | 2.41 s |
| row_1106 | exact_match | True | 1.0000 | $0.000064 | 2.56 s |
| row_1107 | exact_match | True | 1.0000 | $0.000022 | 0.82 s |
| row_1111 | exact_match | True | 1.0000 | $0.000051 | 2.41 s |
| row_1113 | exact_match | True | 1.0000 | $0.000062 | 2.60 s |
| row_1114 | exact_match | True | 1.0000 | $0.000026 | 2.04 s |
| row_1118 | exact_match | True | 1.0000 | $0.000040 | 2.24 s |
| row_1119 | exact_match | True | 1.0000 | $0.000025 | 1.93 s |
| row_1963 | exact_match | True | 1.0000 | $0.000023 | 1.03 s |
| row_1964 | exact_match | True | 1.0000 | $0.000022 | 2.23 s |
| row_1968 | exact_match | True | 1.0000 | $0.000023 | 1.93 s |
| row_1976 | exact_match | True | 1.0000 | $0.000025 | 2.22 s |
| row_1977 | exact_match | True | 1.0000 | $0.000030 | 1.92 s |
| row_1981 | exact_match | True | 1.0000 | $0.000035 | 2.06 s |
| row_1983 | exact_match | True | 1.0000 | $0.000028 | 1.91 s |
| row_1987 | exact_match | True | 1.0000 | $0.000025 | 2.34 s |
| row_1988 | exact_match | True | 1.0000 | $0.000023 | 0.93 s |
| row_1991 | exact_match | True | 1.0000 | $0.000024 | 0.86 s |
| row_1992 | exact_match | True | 1.0000 | $0.000027 | 2.08 s |
| row_1993 | exact_match | True | 1.0000 | $0.000026 | 1.98 s |
| row_1994 | exact_match | True | 1.0000 | $0.000028 | 2.12 s |
| row_1998 | exact_match | True | 1.0000 | $0.000025 | 1.98 s |
| row_2000 | exact_match | True | 1.0000 | $0.000024 | 1.79 s |
| row_1681 | exact_match | True | 1.0000 | $0.000027 | 2.04 s |
| row_1682 | exact_match | True | 1.0000 | $0.000021 | 2.04 s |
| row_1685 | exact_match | True | 1.0000 | $0.000025 | 2.67 s |
| row_1686 | exact_match | True | 1.0000 | $0.000035 | 2.33 s |
| row_1690 | exact_match | True | 1.0000 | $0.000039 | 2.21 s |
| row_1696 | exact_match | True | 1.0000 | $0.000034 | 2.20 s |
| row_1700 | exact_match | True | 1.0000 | $0.000022 | 2.01 s |
| row_1703 | exact_match | True | 1.0000 | $0.000028 | 1.84 s |
| row_1705 | exact_match | True | 1.0000 | $0.000025 | 1.94 s |
| row_1706 | exact_match | True | 1.0000 | $0.000024 | 2.02 s |
| row_1707 | exact_match | True | 1.0000 | $0.000031 | 2.07 s |
| row_1712 | exact_match | True | 1.0000 | $0.000026 | 1.94 s |
| row_1713 | exact_match | True | 1.0000 | $0.000032 | 2.00 s |
| row_1714 | exact_match | True | 1.0000 | $0.000025 | 2.00 s |
| row_1716 | exact_match | True | 1.0000 | $0.000021 | 1.87 s |
| row_1761 | exact_match | True | 1.0000 | $0.000022 | 0.93 s |
| row_1762 | exact_match | True | 1.0000 | $0.000022 | 0.84 s |
| row_1765 | exact_match | True | 1.0000 | $0.000025 | 2.02 s |
| row_1766 | exact_match | True | 1.0000 | $0.000024 | 0.82 s |
| row_1767 | exact_match | True | 1.0000 | $0.000032 | 2.31 s |
| row_1768 | exact_match | True | 1.0000 | $0.000045 | 2.29 s |
| row_1769 | exact_match | True | 1.0000 | $0.000026 | 0.91 s |
| row_1776 | exact_match | True | 1.0000 | $0.000029 | 1.76 s |
| row_1785 | exact_match | True | 1.0000 | $0.000022 | 1.01 s |
| row_1788 | exact_match | True | 1.0000 | $0.000022 | 2.22 s |
| row_1789 | exact_match | True | 1.0000 | $0.000022 | 2.05 s |
| row_1790 | exact_match | True | 1.0000 | $0.000022 | 0.95 s |
| row_1791 | exact_match | True | 1.0000 | $0.000034 | 2.13 s |
| row_1792 | exact_match | True | 1.0000 | $0.000023 | 1.94 s |
| row_1795 | exact_match | True | 1.0000 | $0.000030 | 1.94 s |

### Labels

Macro F1 90% · accuracy 90% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_arrival" labeled "card_delivery_estimate" (5 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 13 | 77% | 67% | 71% | card_delivery_estimate (5) |
| card_delivery_estimate | 15 | 17 | 71% | 80% | 75% | card_arrival (3) |
| card_payment_not_recognised | 15 | 18 | 83% | 100% | 91% | — |
| compromised_card | 15 | 11 | 100% | 73% | 85% | card_payment_not_recognised (3) |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 10 | 5 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 3 | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 15 | 0 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 3 | 11 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## openai/gpt-6.1-terra — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | False | 0.0000 | $0.000419 | 2.75 s |
| row_0005 | exact_match | True | 1.0000 | $0.000269 | 2.40 s |
| row_0008 | exact_match | True | 1.0000 | $0.000258 | 2.68 s |
| row_0013 | exact_match | True | 1.0000 | $0.000399 | 2.85 s |
| row_0016 | exact_match | False | 0.0000 | $0.000334 | 2.53 s |
| row_0017 | exact_match | True | 1.0000 | $0.000322 | 2.56 s |
| row_0018 | exact_match | True | 1.0000 | $0.000284 | 2.55 s |
| row_0019 | exact_match | True | 1.0000 | $0.000470 | 3.11 s |
| row_0021 | exact_match | True | 1.0000 | $0.000354 | 2.83 s |
| row_0022 | exact_match | False | 0.0000 | $0.000484 | 3.60 s |
| row_0031 | exact_match | True | 1.0000 | $0.000318 | 2.70 s |
| row_0037 | exact_match | True | 1.0000 | $0.000455 | 3.18 s |
| row_0038 | exact_match | True | 1.0000 | $0.000613 | 3.69 s |
| row_0039 | exact_match | True | 1.0000 | $0.000398 | 3.06 s |
| row_0040 | exact_match | True | 1.0000 | $0.000409 | 2.81 s |
| row_0282 | exact_match | False | 0.0000 | $0.000314 | 2.48 s |
| row_0283 | exact_match | True | 1.0000 | $0.000377 | 2.56 s |
| row_0284 | exact_match | True | 1.0000 | $0.000242 | 2.18 s |
| row_0289 | exact_match | True | 1.0000 | $0.000135 | 1.04 s |
| row_0291 | exact_match | True | 1.0000 | $0.000200 | 1.23 s |
| row_0292 | exact_match | True | 1.0000 | $0.000200 | 2.43 s |
| row_0293 | exact_match | True | 1.0000 | $0.000418 | 3.01 s |
| row_0298 | exact_match | True | 1.0000 | $0.000129 | 0.84 s |
| row_0302 | exact_match | True | 1.0000 | $0.000254 | 2.49 s |
| row_0305 | exact_match | True | 1.0000 | $0.000263 | 2.50 s |
| row_0312 | exact_match | True | 1.0000 | $0.000197 | 2.21 s |
| row_0313 | exact_match | False | 0.0000 | $0.000421 | 2.70 s |
| row_0314 | exact_match | True | 1.0000 | $0.000571 | 3.60 s |
| row_0317 | exact_match | True | 1.0000 | $0.000263 | 2.34 s |
| row_0320 | exact_match | True | 1.0000 | $0.000853 | 4.42 s |
| row_0443 | exact_match | True | 1.0000 | $0.000155 | 0.92 s |
| row_0444 | exact_match | True | 1.0000 | $0.000136 | 0.84 s |
| row_0445 | exact_match | True | 1.0000 | $0.000137 | 0.89 s |
| row_0446 | exact_match | True | 1.0000 | $0.000131 | 0.84 s |
| row_0453 | exact_match | True | 1.0000 | $0.000136 | 0.85 s |
| row_0454 | exact_match | True | 1.0000 | $0.000346 | 2.59 s |
| row_0455 | exact_match | True | 1.0000 | $0.000149 | 0.83 s |
| row_0458 | exact_match | True | 1.0000 | $0.000211 | 1.20 s |
| row_0460 | exact_match | True | 1.0000 | $0.000134 | 1.26 s |
| row_0463 | exact_match | True | 1.0000 | $0.000296 | 1.56 s |
| row_0466 | exact_match | True | 1.0000 | $0.000145 | 0.85 s |
| row_0469 | exact_match | True | 1.0000 | $0.000132 | 0.89 s |
| row_0471 | exact_match | True | 1.0000 | $0.000137 | 0.84 s |
| row_0475 | exact_match | True | 1.0000 | $0.000135 | 0.83 s |
| row_0476 | exact_match | True | 1.0000 | $0.000138 | 0.98 s |
| row_1404 | exact_match | True | 1.0000 | $0.000300 | 2.50 s |
| row_1406 | exact_match | True | 1.0000 | $0.000249 | 1.29 s |
| row_1407 | exact_match | True | 1.0000 | $0.000267 | 2.50 s |
| row_1412 | exact_match | True | 1.0000 | $0.000135 | 1.41 s |
| row_1414 | exact_match | False | 0.0000 | $0.000402 | 2.59 s |
| row_1417 | exact_match | True | 1.0000 | $0.000283 | 2.86 s |
| row_1418 | exact_match | True | 1.0000 | $0.000211 | 1.07 s |
| row_1421 | exact_match | True | 1.0000 | $0.000303 | 2.63 s |
| row_1422 | exact_match | False | 0.0000 | $0.000337 | 2.66 s |
| row_1425 | exact_match | True | 1.0000 | $0.001099 | 5.18 s |
| row_1429 | exact_match | True | 1.0000 | $0.000286 | 1.33 s |
| row_1430 | exact_match | True | 1.0000 | $0.000258 | 2.61 s |
| row_1433 | exact_match | True | 1.0000 | $0.000325 | 2.54 s |
| row_1437 | exact_match | True | 1.0000 | $0.000261 | 2.42 s |
| row_1438 | exact_match | True | 1.0000 | $0.000260 | 2.70 s |
| row_1081 | exact_match | True | 1.0000 | $0.000140 | 0.95 s |
| row_1082 | exact_match | True | 1.0000 | $0.000144 | 0.81 s |
| row_1084 | exact_match | True | 1.0000 | $0.000288 | 2.38 s |
| row_1089 | exact_match | True | 1.0000 | $0.000143 | 0.83 s |
| row_1093 | exact_match | True | 1.0000 | $0.000506 | 3.16 s |
| row_1095 | exact_match | True | 1.0000 | $0.000299 | 2.82 s |
| row_1096 | exact_match | True | 1.0000 | $0.000291 | 2.53 s |
| row_1105 | exact_match | True | 1.0000 | $0.000335 | 2.90 s |
| row_1106 | exact_match | True | 1.0000 | $0.000571 | 3.58 s |
| row_1107 | exact_match | True | 1.0000 | $0.000220 | 2.16 s |
| row_1111 | exact_match | True | 1.0000 | $0.000430 | 3.33 s |
| row_1113 | exact_match | False | 0.0000 | $0.000445 | 3.04 s |
| row_1114 | exact_match | True | 1.0000 | $0.000278 | 2.47 s |
| row_1118 | exact_match | True | 1.0000 | $0.000471 | 3.11 s |
| row_1119 | exact_match | True | 1.0000 | $0.000145 | 0.81 s |
| row_1963 | exact_match | True | 1.0000 | $0.000222 | 1.20 s |
| row_1964 | exact_match | True | 1.0000 | $0.000146 | 0.84 s |
| row_1968 | exact_match | True | 1.0000 | $0.000155 | 0.97 s |
| row_1976 | exact_match | True | 1.0000 | $0.000147 | 0.89 s |
| row_1977 | exact_match | True | 1.0000 | $0.000222 | 2.39 s |
| row_1981 | exact_match | True | 1.0000 | $0.000251 | 2.48 s |
| row_1983 | exact_match | True | 1.0000 | $0.000161 | 0.91 s |
| row_1987 | exact_match | True | 1.0000 | $0.000142 | 0.63 s |
| row_1988 | exact_match | True | 1.0000 | $0.000145 | 0.82 s |
| row_1991 | exact_match | True | 1.0000 | $0.000146 | 0.77 s |
| row_1992 | exact_match | True | 1.0000 | $0.000136 | 0.91 s |
| row_1993 | exact_match | True | 1.0000 | $0.000141 | 0.97 s |
| row_1994 | exact_match | True | 1.0000 | $0.000283 | 2.63 s |
| row_1998 | exact_match | True | 1.0000 | $0.000138 | 0.78 s |
| row_2000 | exact_match | True | 1.0000 | $0.000148 | 0.76 s |
| row_1681 | exact_match | True | 1.0000 | $0.000148 | 0.85 s |
| row_1682 | exact_match | True | 1.0000 | $0.000126 | 0.75 s |
| row_1685 | exact_match | True | 1.0000 | $0.000188 | 2.02 s |
| row_1686 | exact_match | True | 1.0000 | $0.000208 | 2.16 s |
| row_1690 | exact_match | True | 1.0000 | $0.000370 | 2.55 s |
| row_1696 | exact_match | True | 1.0000 | $0.000145 | 0.74 s |
| row_1700 | exact_match | True | 1.0000 | $0.000134 | 0.87 s |
| row_1703 | exact_match | True | 1.0000 | $0.000249 | 2.24 s |
| row_1705 | exact_match | True | 1.0000 | $0.000124 | 0.77 s |
| row_1706 | exact_match | True | 1.0000 | $0.000195 | 2.45 s |
| row_1707 | exact_match | True | 1.0000 | $0.000151 | 0.79 s |
| row_1712 | exact_match | True | 1.0000 | $0.000189 | 2.34 s |
| row_1713 | exact_match | True | 1.0000 | $0.000231 | 1.26 s |
| row_1714 | exact_match | True | 1.0000 | $0.000223 | 2.25 s |
| row_1716 | exact_match | True | 1.0000 | $0.000302 | 2.69 s |
| row_1761 | exact_match | True | 1.0000 | $0.000136 | 0.80 s |
| row_1762 | exact_match | True | 1.0000 | $0.000135 | 0.81 s |
| row_1765 | exact_match | True | 1.0000 | $0.000134 | 1.04 s |
| row_1766 | exact_match | True | 1.0000 | $0.000170 | 0.76 s |
| row_1767 | exact_match | True | 1.0000 | $0.000312 | 2.42 s |
| row_1768 | exact_match | True | 1.0000 | $0.000321 | 2.56 s |
| row_1769 | exact_match | True | 1.0000 | $0.000171 | 0.91 s |
| row_1776 | exact_match | True | 1.0000 | $0.000144 | 1.25 s |
| row_1785 | exact_match | True | 1.0000 | $0.000289 | 2.56 s |
| row_1788 | exact_match | True | 1.0000 | $0.000138 | 0.99 s |
| row_1789 | exact_match | True | 1.0000 | $0.000137 | 0.83 s |
| row_1790 | exact_match | True | 1.0000 | $0.000138 | 0.86 s |
| row_1791 | exact_match | True | 1.0000 | $0.000786 | 4.01 s |
| row_1792 | exact_match | True | 1.0000 | $0.000141 | 0.69 s |
| row_1795 | exact_match | True | 1.0000 | $0.000217 | 2.77 s |

### Labels

Macro F1 93% · accuracy 93% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_arrival" labeled "card_delivery_estimate" (2 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 14 | 86% | 80% | 83% | card_delivery_estimate (2) |
| card_delivery_estimate | 15 | 15 | 87% | 87% | 87% | card_arrival (2) |
| card_payment_not_recognised | 15 | 15 | 93% | 93% | 93% | compromised_card (1) |
| compromised_card | 15 | 14 | 93% | 87% | 90% | card_payment_not_recognised (1) |
| lost_or_stolen_card | 15 | 17 | 88% | 100% | 94% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 12 | 2 | 0 | 0 | 1 | 0 | 0 | 0 |
| card_delivery_estimate | 2 | 13 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 14 | 1 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 1 | 13 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## google/gemini-3.5-flash-lite — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000034 | 0.92 s |
| row_0005 | exact_match | True | 1.0000 | $0.000034 | 0.93 s |
| row_0008 | exact_match | True | 1.0000 | $0.000034 | 2.12 s |
| row_0013 | exact_match | True | 1.0000 | $0.000038 | 1.30 s |
| row_0016 | exact_match | False | 0.0000 | $0.000044 | 0.68 s |
| row_0017 | exact_match | True | 1.0000 | $0.000036 | 0.69 s |
| row_0018 | exact_match | False | 0.0000 | $0.000040 | 0.48 s |
| row_0019 | exact_match | True | 1.0000 | $0.000036 | 0.89 s |
| row_0021 | exact_match | False | 0.0000 | $0.000048 | 0.51 s |
| row_0022 | exact_match | False | 0.0000 | $0.000039 | 0.72 s |
| row_0031 | exact_match | True | 1.0000 | $0.000034 | 1.04 s |
| row_0037 | exact_match | True | 1.0000 | $0.000039 | 0.67 s |
| row_0038 | exact_match | False | 0.0000 | $0.000039 | 1.21 s |
| row_0039 | exact_match | False | 0.0000 | $0.000040 | 0.45 s |
| row_0040 | exact_match | False | 0.0000 | $0.000041 | 0.74 s |
| row_0282 | exact_match | False | 0.0000 | $0.000036 | 1.01 s |
| row_0283 | exact_match | False | 0.0000 | $0.000034 | 0.97 s |
| row_0284 | exact_match | True | 1.0000 | $0.000040 | 0.69 s |
| row_0289 | exact_match | True | 1.0000 | $0.000041 | 0.88 s |
| row_0291 | exact_match | True | 1.0000 | $0.000039 | 1.30 s |
| row_0292 | exact_match | True | 1.0000 | $0.000039 | 0.91 s |
| row_0293 | exact_match | True | 1.0000 | $0.000040 | 0.98 s |
| row_0298 | exact_match | True | 1.0000 | $0.000039 | 1.05 s |
| row_0302 | exact_match | True | 1.0000 | $0.000041 | 1.26 s |
| row_0305 | exact_match | False | 0.0000 | $0.000034 | 0.63 s |
| row_0312 | exact_match | True | 1.0000 | $0.000040 | 1.09 s |
| row_0313 | exact_match | False | 0.0000 | $0.000035 | 0.78 s |
| row_0314 | exact_match | False | 0.0000 | $0.000035 | 0.89 s |
| row_0317 | exact_match | False | 0.0000 | $0.000034 | 0.65 s |
| row_0320 | exact_match | True | 1.0000 | $0.000040 | 0.63 s |
| row_0443 | exact_match | True | 1.0000 | $0.000053 | 1.50 s |
| row_0444 | exact_match | True | 1.0000 | $0.000048 | 1.42 s |
| row_0445 | exact_match | True | 1.0000 | $0.000048 | 1.22 s |
| row_0446 | exact_match | True | 1.0000 | $0.000046 | 0.80 s |
| row_0453 | exact_match | True | 1.0000 | $0.000047 | 1.13 s |
| row_0454 | exact_match | True | 1.0000 | $0.000049 | 0.90 s |
| row_0455 | exact_match | True | 1.0000 | $0.000051 | 0.41 s |
| row_0458 | exact_match | True | 1.0000 | $0.000048 | 1.23 s |
| row_0460 | exact_match | True | 1.0000 | $0.000047 | 0.84 s |
| row_0463 | exact_match | True | 1.0000 | $0.000053 | 0.90 s |
| row_0466 | exact_match | True | 1.0000 | $0.000050 | 0.64 s |
| row_0469 | exact_match | True | 1.0000 | $0.000046 | 0.57 s |
| row_0471 | exact_match | True | 1.0000 | $0.000048 | 0.40 s |
| row_0475 | exact_match | True | 1.0000 | $0.000047 | 0.72 s |
| row_0476 | exact_match | True | 1.0000 | $0.000048 | 1.23 s |
| row_1404 | exact_match | True | 1.0000 | $0.000037 | 1.23 s |
| row_1406 | exact_match | True | 1.0000 | $0.000037 | 0.61 s |
| row_1407 | exact_match | True | 1.0000 | $0.000040 | 0.89 s |
| row_1412 | exact_match | True | 1.0000 | $0.000039 | 0.84 s |
| row_1414 | exact_match | True | 1.0000 | $0.000039 | 0.89 s |
| row_1417 | exact_match | True | 1.0000 | $0.000038 | 0.81 s |
| row_1418 | exact_match | True | 1.0000 | $0.000043 | 2.57 s |
| row_1421 | exact_match | True | 1.0000 | $0.000045 | 0.74 s |
| row_1422 | exact_match | True | 1.0000 | $0.000038 | 1.18 s |
| row_1425 | exact_match | True | 1.0000 | $0.000040 | 0.97 s |
| row_1429 | exact_match | True | 1.0000 | $0.000042 | 0.58 s |
| row_1430 | exact_match | True | 1.0000 | $0.000036 | 2.31 s |
| row_1433 | exact_match | True | 1.0000 | $0.000042 | 0.92 s |
| row_1437 | exact_match | True | 1.0000 | $0.000039 | 1.93 s |
| row_1438 | exact_match | True | 1.0000 | $0.000039 | 0.37 s |
| row_1081 | exact_match | True | 1.0000 | $0.000047 | 1.38 s |
| row_1082 | exact_match | True | 1.0000 | $0.000048 | 1.18 s |
| row_1084 | exact_match | True | 1.0000 | $0.000049 | 0.81 s |
| row_1089 | exact_match | True | 1.0000 | $0.000048 | 0.85 s |
| row_1093 | exact_match | False | 0.0000 | $0.000057 | 0.75 s |
| row_1095 | exact_match | True | 1.0000 | $0.000047 | 0.79 s |
| row_1096 | exact_match | True | 1.0000 | $0.000047 | 0.94 s |
| row_1105 | exact_match | True | 1.0000 | $0.000047 | 0.80 s |
| row_1106 | exact_match | False | 0.0000 | $0.000044 | 0.68 s |
| row_1107 | exact_match | True | 1.0000 | $0.000048 | 0.85 s |
| row_1111 | exact_match | False | 0.0000 | $0.000042 | 0.71 s |
| row_1113 | exact_match | False | 0.0000 | $0.000037 | 1.25 s |
| row_1114 | exact_match | True | 1.0000 | $0.000054 | 0.77 s |
| row_1118 | exact_match | False | 0.0000 | $0.000037 | 0.93 s |
| row_1119 | exact_match | True | 1.0000 | $0.000048 | 1.24 s |
| row_1963 | exact_match | True | 1.0000 | $0.000040 | 0.81 s |
| row_1964 | exact_match | True | 1.0000 | $0.000041 | 0.75 s |
| row_1968 | exact_match | True | 1.0000 | $0.000044 | 0.81 s |
| row_1976 | exact_match | True | 1.0000 | $0.000042 | 1.03 s |
| row_1977 | exact_match | True | 1.0000 | $0.000040 | 0.69 s |
| row_1981 | exact_match | True | 1.0000 | $0.000046 | 1.16 s |
| row_1983 | exact_match | True | 1.0000 | $0.000046 | 0.89 s |
| row_1987 | exact_match | True | 1.0000 | $0.000041 | 0.78 s |
| row_1988 | exact_match | True | 1.0000 | $0.000041 | 1.17 s |
| row_1991 | exact_match | True | 1.0000 | $0.000041 | 0.86 s |
| row_1992 | exact_match | True | 1.0000 | $0.000038 | 1.40 s |
| row_1993 | exact_match | True | 1.0000 | $0.000040 | 0.81 s |
| row_1994 | exact_match | True | 1.0000 | $0.000053 | 1.04 s |
| row_1998 | exact_match | True | 1.0000 | $0.000039 | 0.78 s |
| row_2000 | exact_match | True | 1.0000 | $0.000042 | 1.33 s |
| row_1681 | exact_match | True | 1.0000 | $0.000041 | 0.78 s |
| row_1682 | exact_match | True | 1.0000 | $0.000035 | 1.12 s |
| row_1685 | exact_match | True | 1.0000 | $0.000034 | 0.92 s |
| row_1686 | exact_match | True | 1.0000 | $0.000042 | 0.89 s |
| row_1690 | exact_match | True | 1.0000 | $0.000038 | 0.75 s |
| row_1696 | exact_match | True | 1.0000 | $0.000042 | 0.77 s |
| row_1700 | exact_match | True | 1.0000 | $0.000037 | 0.89 s |
| row_1703 | exact_match | True | 1.0000 | $0.000034 | 0.71 s |
| row_1705 | exact_match | True | 1.0000 | $0.000034 | 1.00 s |
| row_1706 | exact_match | True | 1.0000 | $0.000038 | 2.87 s |
| row_1707 | exact_match | True | 1.0000 | $0.000043 | 0.98 s |
| row_1712 | exact_match | True | 1.0000 | $0.000036 | 0.85 s |
| row_1713 | exact_match | False | 0.0000 | $0.000047 | 0.79 s |
| row_1714 | exact_match | True | 1.0000 | $0.000037 | 0.94 s |
| row_1716 | exact_match | True | 1.0000 | $0.000034 | 1.82 s |
| row_1761 | exact_match | True | 1.0000 | $0.000045 | 0.99 s |
| row_1762 | exact_match | True | 1.0000 | $0.000044 | 0.58 s |
| row_1765 | exact_match | True | 1.0000 | $0.000045 | 0.70 s |
| row_1766 | exact_match | True | 1.0000 | $0.000055 | 0.72 s |
| row_1767 | exact_match | True | 1.0000 | $0.000044 | 1.08 s |
| row_1768 | exact_match | True | 1.0000 | $0.000045 | 0.92 s |
| row_1769 | exact_match | True | 1.0000 | $0.000055 | 0.95 s |
| row_1776 | exact_match | True | 1.0000 | $0.000048 | 0.94 s |
| row_1785 | exact_match | True | 1.0000 | $0.000046 | 1.12 s |
| row_1788 | exact_match | True | 1.0000 | $0.000046 | 0.72 s |
| row_1789 | exact_match | True | 1.0000 | $0.000045 | 1.03 s |
| row_1790 | exact_match | True | 1.0000 | $0.000046 | 0.66 s |
| row_1791 | exact_match | True | 1.0000 | $0.000055 | 0.76 s |
| row_1792 | exact_match | True | 1.0000 | $0.000046 | 0.83 s |
| row_1795 | exact_match | True | 1.0000 | $0.000047 | 0.91 s |

### Labels

Macro F1 84% · accuracy 84% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_arrival" labeled "card_delivery_estimate" (6 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.
2. "card_payment_not_recognised" is found in 10 of 15 cases (recall 67%): describe it more precisely, or add an example of it.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 15 | 53% | 53% | 53% | card_delivery_estimate (6) |
| card_delivery_estimate | 15 | 15 | 60% | 60% | 60% | card_arrival (6) |
| card_payment_not_recognised | 15 | 10 | 100% | 67% | 80% | compromised_card (4) |
| compromised_card | 15 | 19 | 79% | 100% | 88% | — |
| lost_or_stolen_card | 15 | 17 | 88% | 100% | 94% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 14 | 100% | 93% | 97% | card_arrival (1) |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 8 | 6 | 0 | 0 | 1 | 0 | 0 | 0 |
| card_delivery_estimate | 6 | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 10 | 4 | 1 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 0 | 15 | 0 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 1 | 0 | 0 | 0 | 0 | 0 | 14 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## Quality by tag — best combo (openai/gpt-6.1-terra / labels)

| Tag | Cases | Quality | Errors | |
| --- | --- | --- | --- | --- |
| card_security | 30 | 93% | 0 |  |
| delivery | 30 | 83% | 0 |  |
| refund | 30 | 100% | 0 |  |
| unexpected_payment | 30 | 97% | 0 |  |

## Recommendation

- **Best quality:** openai/gpt-6.1-terra / labels (93.3%, 95% CI 87–97%)
- **Within noise:** openai/gpt-6-luna / labels (90.0%) — not distinguishable from the best at 95%; add test cases to separate them.
- **Best value:** openai/gpt-6-luna / labels (90.0% · $0.0039)
- **Fastest:** google/gemini-3.5-flash-lite / labels (p50 0.89 s · 84.2%)
