# Support triage

- **Run ID:** 2026-12-24_211611_support-triage
- **Timestamp:** 2026-12-24_211611
- **Temperature:** 0
- **Max tokens:** 2048
- **CI gate:** none

## Summary

| Model | Prompt | Score | 95% CI | Pass/Scored | Errors | Prompt tok | Completion tok | Cost | p50 latency | p95 latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| qwen/qwen4-35b-a3b | labels | 86.7% | 79–92% | 104/120 | 0 | 13793 | 11305 | $0.003951 | 0.68 s | 2.06 s |
| deepseek/deepseek-v4.1-flash | labels | 85.7% | 78–91% | 102/119 | 1 | 14005 | 14937 | $0.007990 | 0.68 s | 1.63 s |
| z-ai/glm-5.3-flash | labels | 87.5% | 80–92% | 105/120 | 0 | 11881 | 15376 | $0.005162 | 0.94 s | 2.11 s |
| openai/gpt-oss-120b | labels | 91.7% | 85–95% | 110/120 | 0 | 19329 | 10414 | $0.005391 | 0.52 s | 1.19 s |
| google/gemma-4-31b-it | labels | 87.5% | 80–92% | 105/120 | 0 | 13927 | 764 | $0.001995 | 0.31 s | 0.70 s |

## qwen/qwen4-35b-a3b — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | False | 0.0000 | $0.000011 | 0.87 s |
| row_0005 | exact_match | True | 1.0000 | $0.000041 | 1.00 s |
| row_0008 | exact_match | True | 1.0000 | $0.000065 | 1.42 s |
| row_0013 | exact_match | True | 1.0000 | $0.000042 | 2.13 s |
| row_0016 | exact_match | False | 0.0000 | $0.000013 | 0.74 s |
| row_0017 | exact_match | False | 0.0000 | $0.000018 | 1.42 s |
| row_0018 | exact_match | True | 1.0000 | $0.000119 | 2.78 s |
| row_0019 | exact_match | True | 1.0000 | $0.000050 | 1.83 s |
| row_0021 | exact_match | True | 1.0000 | $0.000142 | 1.76 s |
| row_0022 | exact_match | True | 1.0000 | $0.000075 | 1.03 s |
| row_0031 | exact_match | True | 1.0000 | $0.000014 | 1.27 s |
| row_0037 | exact_match | True | 1.0000 | $0.000062 | 1.94 s |
| row_0038 | exact_match | False | 0.0000 | $0.000006 | 0.46 s |
| row_0039 | exact_match | True | 1.0000 | $0.000062 | 1.10 s |
| row_0040 | exact_match | False | 0.0000 | $0.000015 | 0.67 s |
| row_0282 | exact_match | False | 0.0000 | $0.000023 | 0.78 s |
| row_0283 | exact_match | True | 1.0000 | $0.000073 | 2.02 s |
| row_0284 | exact_match | True | 1.0000 | $0.000078 | 1.13 s |
| row_0289 | exact_match | True | 1.0000 | $0.000013 | 0.24 s |
| row_0291 | exact_match | True | 1.0000 | $0.000013 | 1.09 s |
| row_0292 | exact_match | True | 1.0000 | $0.000040 | 0.63 s |
| row_0293 | exact_match | True | 1.0000 | $0.000075 | 1.23 s |
| row_0298 | exact_match | False | 0.0000 | $0.000054 | 0.77 s |
| row_0302 | exact_match | True | 1.0000 | $0.000011 | 0.57 s |
| row_0305 | exact_match | True | 1.0000 | $0.000059 | 0.69 s |
| row_0312 | exact_match | True | 1.0000 | $0.000017 | 0.61 s |
| row_0313 | exact_match | False | 0.0000 | $0.000067 | 1.68 s |
| row_0314 | exact_match | False | 0.0000 | $0.000105 | 2.25 s |
| row_0317 | exact_match | False | 0.0000 | $0.000056 | 1.95 s |
| row_0320 | exact_match | True | 1.0000 | $0.000053 | 0.65 s |
| row_0443 | exact_match | True | 1.0000 | $0.000013 | 0.91 s |
| row_0444 | exact_match | True | 1.0000 | $0.000014 | 0.66 s |
| row_0445 | exact_match | True | 1.0000 | $0.000011 | 0.21 s |
| row_0446 | exact_match | True | 1.0000 | $0.000011 | 0.32 s |
| row_0453 | exact_match | True | 1.0000 | $0.000006 | 0.39 s |
| row_0454 | exact_match | True | 1.0000 | $0.000037 | 0.55 s |
| row_0455 | exact_match | True | 1.0000 | $0.000020 | 0.54 s |
| row_0458 | exact_match | True | 1.0000 | $0.000011 | 0.32 s |
| row_0460 | exact_match | True | 1.0000 | $0.000011 | 0.37 s |
| row_0463 | exact_match | True | 1.0000 | $0.000085 | 1.54 s |
| row_0466 | exact_match | True | 1.0000 | $0.000009 | 0.60 s |
| row_0469 | exact_match | True | 1.0000 | $0.000015 | 0.40 s |
| row_0471 | exact_match | True | 1.0000 | $0.000025 | 1.07 s |
| row_0475 | exact_match | True | 1.0000 | $0.000022 | 0.51 s |
| row_0476 | exact_match | True | 1.0000 | $0.000010 | 1.17 s |
| row_1404 | exact_match | True | 1.0000 | $0.000010 | 0.43 s |
| row_1406 | exact_match | True | 1.0000 | $0.000009 | 0.40 s |
| row_1407 | exact_match | True | 1.0000 | $0.000018 | 1.99 s |
| row_1412 | exact_match | True | 1.0000 | $0.000028 | 0.90 s |
| row_1414 | exact_match | True | 1.0000 | $0.000014 | 0.84 s |
| row_1417 | exact_match | True | 1.0000 | $0.000022 | 0.47 s |
| row_1418 | exact_match | True | 1.0000 | $0.000011 | 0.37 s |
| row_1421 | exact_match | True | 1.0000 | $0.000022 | 0.55 s |
| row_1422 | exact_match | True | 1.0000 | $0.000024 | 0.98 s |
| row_1425 | exact_match | True | 1.0000 | $0.000005 | 0.47 s |
| row_1429 | exact_match | True | 1.0000 | $0.000011 | 0.70 s |
| row_1430 | exact_match | True | 1.0000 | $0.000051 | 1.09 s |
| row_1433 | exact_match | True | 1.0000 | $0.000009 | 0.61 s |
| row_1437 | exact_match | True | 1.0000 | $0.000005 | 0.45 s |
| row_1438 | exact_match | True | 1.0000 | $0.000010 | 0.42 s |
| row_1081 | exact_match | True | 1.0000 | $0.000015 | 0.46 s |
| row_1082 | exact_match | True | 1.0000 | $0.000056 | 1.01 s |
| row_1084 | exact_match | True | 1.0000 | $0.000111 | 1.91 s |
| row_1089 | exact_match | True | 1.0000 | $0.000136 | 1.54 s |
| row_1093 | exact_match | False | 0.0000 | $0.000027 | 0.69 s |
| row_1095 | exact_match | True | 1.0000 | $0.000076 | 3.73 s |
| row_1096 | exact_match | True | 1.0000 | $0.000123 | 1.57 s |
| row_1105 | exact_match | True | 1.0000 | $0.000060 | 1.77 s |
| row_1106 | exact_match | False | 0.0000 | $0.000022 | 0.86 s |
| row_1107 | exact_match | True | 1.0000 | $0.000007 | 0.77 s |
| row_1111 | exact_match | False | 0.0000 | $0.000070 | 1.63 s |
| row_1113 | exact_match | False | 0.0000 | $0.000010 | 0.35 s |
| row_1114 | exact_match | True | 1.0000 | $0.000025 | 0.59 s |
| row_1118 | exact_match | False | 0.0000 | $0.000011 | 0.86 s |
| row_1119 | exact_match | True | 1.0000 | $0.000031 | 1.66 s |
| row_1963 | exact_match | True | 1.0000 | $0.000016 | 0.55 s |
| row_1964 | exact_match | True | 1.0000 | $0.000007 | 0.65 s |
| row_1968 | exact_match | True | 1.0000 | $0.000016 | 0.30 s |
| row_1976 | exact_match | True | 1.0000 | $0.000011 | 2.05 s |
| row_1977 | exact_match | True | 1.0000 | $0.000035 | 0.61 s |
| row_1981 | exact_match | True | 1.0000 | $0.000074 | 1.15 s |
| row_1983 | exact_match | True | 1.0000 | $0.000031 | 0.92 s |
| row_1987 | exact_match | True | 1.0000 | $0.000019 | 0.47 s |
| row_1988 | exact_match | True | 1.0000 | $0.000008 | 0.38 s |
| row_1991 | exact_match | True | 1.0000 | $0.000016 | 0.30 s |
| row_1992 | exact_match | True | 1.0000 | $0.000007 | 0.54 s |
| row_1993 | exact_match | True | 1.0000 | $0.000017 | 0.51 s |
| row_1994 | exact_match | True | 1.0000 | $0.000017 | 0.59 s |
| row_1998 | exact_match | True | 1.0000 | $0.000007 | 0.35 s |
| row_2000 | exact_match | True | 1.0000 | $0.000016 | 0.46 s |
| row_1681 | exact_match | True | 1.0000 | $0.000033 | 0.48 s |
| row_1682 | exact_match | True | 1.0000 | $0.000015 | 0.57 s |
| row_1685 | exact_match | True | 1.0000 | $0.000018 | 0.36 s |
| row_1686 | exact_match | True | 1.0000 | $0.000029 | 1.23 s |
| row_1690 | exact_match | False | 0.0000 | $0.000039 | 0.78 s |
| row_1696 | exact_match | True | 1.0000 | $0.000033 | 0.71 s |
| row_1700 | exact_match | True | 1.0000 | $0.000013 | 0.24 s |
| row_1703 | exact_match | True | 1.0000 | $0.000022 | 1.09 s |
| row_1705 | exact_match | True | 1.0000 | $0.000025 | 0.61 s |
| row_1706 | exact_match | True | 1.0000 | $0.000016 | 0.57 s |
| row_1707 | exact_match | True | 1.0000 | $0.000007 | 0.57 s |
| row_1712 | exact_match | True | 1.0000 | $0.000017 | 0.44 s |
| row_1713 | exact_match | True | 1.0000 | $0.000197 | 2.45 s |
| row_1714 | exact_match | True | 1.0000 | $0.000033 | 3.07 s |
| row_1716 | exact_match | True | 1.0000 | $0.000009 | 0.88 s |
| row_1761 | exact_match | True | 1.0000 | $0.000006 | 0.55 s |
| row_1762 | exact_match | True | 1.0000 | $0.000016 | 0.39 s |
| row_1765 | exact_match | True | 1.0000 | $0.000021 | 0.63 s |
| row_1766 | exact_match | True | 1.0000 | $0.000005 | 0.61 s |
| row_1767 | exact_match | True | 1.0000 | $0.000048 | 0.59 s |
| row_1768 | exact_match | True | 1.0000 | $0.000080 | 1.74 s |
| row_1769 | exact_match | True | 1.0000 | $0.000007 | 0.36 s |
| row_1776 | exact_match | True | 1.0000 | $0.000024 | 0.91 s |
| row_1785 | exact_match | True | 1.0000 | $0.000017 | 0.90 s |
| row_1788 | exact_match | True | 1.0000 | $0.000015 | 0.67 s |
| row_1789 | exact_match | True | 1.0000 | $0.000016 | 0.76 s |
| row_1790 | exact_match | True | 1.0000 | $0.000012 | 0.36 s |
| row_1791 | exact_match | True | 1.0000 | $0.000024 | 0.52 s |
| row_1792 | exact_match | True | 1.0000 | $0.000018 | 0.39 s |
| row_1795 | exact_match | True | 1.0000 | $0.000036 | 0.71 s |

### Labels

Macro F1 86% · accuracy 87% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_delivery_estimate" labeled "card_arrival" (5 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.
2. "card_payment_not_recognised" is found in 10 of 15 cases (recall 67%): describe it more precisely, or add an example of it.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 15 | 67% | 67% | 67% | card_delivery_estimate (4) |
| card_delivery_estimate | 15 | 14 | 71% | 67% | 69% | card_arrival (5) |
| card_payment_not_recognised | 15 | 11 | 91% | 67% | 77% | compromised_card (5) |
| compromised_card | 15 | 20 | 75% | 100% | 86% | — |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 14 | 100% | 93% | 97% | card_payment_not_recognised (1) |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 10 | 4 | 0 | 0 | 1 | 0 | 0 | 0 |
| card_delivery_estimate | 5 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 10 | 5 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 0 | 15 | 0 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 1 | 0 | 0 | 0 | 14 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## deepseek/deepseek-v4.1-flash — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | — | API error | $0.000000 | — |
| row_0005 | exact_match | True | 1.0000 | $0.000054 | 0.80 s |
| row_0008 | exact_match | True | 1.0000 | $0.000037 | 0.58 s |
| row_0013 | exact_match | True | 1.0000 | $0.000069 | 0.96 s |
| row_0016 | exact_match | False | 0.0000 | $0.000082 | 0.86 s |
| row_0017 | exact_match | False | 0.0000 | $0.000052 | 0.83 s |
| row_0018 | exact_match | True | 1.0000 | $0.000294 | 2.17 s |
| row_0019 | exact_match | True | 1.0000 | $0.000051 | 1.05 s |
| row_0021 | exact_match | True | 1.0000 | $0.000051 | 1.27 s |
| row_0022 | exact_match | False | 0.0000 | $0.000346 | 4.22 s |
| row_0031 | exact_match | True | 1.0000 | $0.000037 | 0.81 s |
| row_0037 | exact_match | True | 1.0000 | $0.000039 | 1.02 s |
| row_0038 | exact_match | False | 0.0000 | $0.000159 | 1.02 s |
| row_0039 | exact_match | False | 0.0000 | $0.000111 | 1.39 s |
| row_0040 | exact_match | False | 0.0000 | $0.000182 | 1.48 s |
| row_0282 | exact_match | False | 0.0000 | $0.000074 | 0.74 s |
| row_0283 | exact_match | False | 0.0000 | $0.000054 | 1.39 s |
| row_0284 | exact_match | True | 1.0000 | $0.000074 | 0.79 s |
| row_0289 | exact_match | True | 1.0000 | $0.000032 | 0.45 s |
| row_0291 | exact_match | True | 1.0000 | $0.000041 | 0.54 s |
| row_0292 | exact_match | True | 1.0000 | $0.000056 | 0.70 s |
| row_0293 | exact_match | True | 1.0000 | $0.000048 | 0.77 s |
| row_0298 | exact_match | True | 1.0000 | $0.000016 | 0.36 s |
| row_0302 | exact_match | True | 1.0000 | $0.000106 | 0.72 s |
| row_0305 | exact_match | True | 1.0000 | $0.000035 | 0.71 s |
| row_0312 | exact_match | True | 1.0000 | $0.000044 | 0.49 s |
| row_0313 | exact_match | False | 0.0000 | $0.000018 | 0.46 s |
| row_0314 | exact_match | False | 0.0000 | $0.000093 | 1.29 s |
| row_0317 | exact_match | True | 1.0000 | $0.000036 | 0.45 s |
| row_0320 | exact_match | True | 1.0000 | $0.000137 | 1.37 s |
| row_0443 | exact_match | True | 1.0000 | $0.000055 | 0.48 s |
| row_0444 | exact_match | True | 1.0000 | $0.000028 | 0.28 s |
| row_0445 | exact_match | True | 1.0000 | $0.000049 | 0.90 s |
| row_0446 | exact_match | True | 1.0000 | $0.000024 | 0.32 s |
| row_0453 | exact_match | True | 1.0000 | $0.000032 | 0.73 s |
| row_0454 | exact_match | True | 1.0000 | $0.000090 | 1.55 s |
| row_0455 | exact_match | True | 1.0000 | $0.000126 | 0.49 s |
| row_0458 | exact_match | True | 1.0000 | $0.000064 | 1.10 s |
| row_0460 | exact_match | True | 1.0000 | $0.000031 | 0.51 s |
| row_0463 | exact_match | True | 1.0000 | $0.000115 | 0.80 s |
| row_0466 | exact_match | True | 1.0000 | $0.000021 | 0.34 s |
| row_0469 | exact_match | True | 1.0000 | $0.000038 | 0.57 s |
| row_0471 | exact_match | True | 1.0000 | $0.000025 | 0.38 s |
| row_0475 | exact_match | True | 1.0000 | $0.000037 | 0.68 s |
| row_0476 | exact_match | True | 1.0000 | $0.000049 | 0.47 s |
| row_1404 | exact_match | True | 1.0000 | $0.000018 | 0.33 s |
| row_1406 | exact_match | True | 1.0000 | $0.000095 | 0.96 s |
| row_1407 | exact_match | True | 1.0000 | $0.000067 | 1.01 s |
| row_1412 | exact_match | True | 1.0000 | $0.000056 | 0.64 s |
| row_1414 | exact_match | True | 1.0000 | $0.000038 | 0.34 s |
| row_1417 | exact_match | True | 1.0000 | $0.000079 | 1.27 s |
| row_1418 | exact_match | True | 1.0000 | $0.000045 | 0.90 s |
| row_1421 | exact_match | True | 1.0000 | $0.000025 | 0.73 s |
| row_1422 | exact_match | False | 0.0000 | $0.000457 | 5.18 s |
| row_1425 | exact_match | True | 1.0000 | $0.000046 | 0.57 s |
| row_1429 | exact_match | True | 1.0000 | $0.000043 | 0.86 s |
| row_1430 | exact_match | True | 1.0000 | $0.000045 | 0.57 s |
| row_1433 | exact_match | True | 1.0000 | $0.000081 | 1.41 s |
| row_1437 | exact_match | True | 1.0000 | $0.000036 | 0.88 s |
| row_1438 | exact_match | True | 1.0000 | $0.000047 | 0.56 s |
| row_1081 | exact_match | True | 1.0000 | $0.000014 | 0.42 s |
| row_1082 | exact_match | True | 1.0000 | $0.000127 | 1.11 s |
| row_1084 | exact_match | True | 1.0000 | $0.000061 | 0.46 s |
| row_1089 | exact_match | True | 1.0000 | $0.000121 | 1.62 s |
| row_1093 | exact_match | False | 0.0000 | $0.000032 | 0.67 s |
| row_1095 | exact_match | True | 1.0000 | $0.000016 | 0.42 s |
| row_1096 | exact_match | True | 1.0000 | $0.000034 | 0.53 s |
| row_1105 | exact_match | True | 1.0000 | $0.000115 | 1.28 s |
| row_1106 | exact_match | False | 0.0000 | $0.000084 | 1.28 s |
| row_1107 | exact_match | True | 1.0000 | $0.000125 | 1.29 s |
| row_1111 | exact_match | False | 0.0000 | $0.000028 | 0.81 s |
| row_1113 | exact_match | False | 0.0000 | $0.000042 | 0.84 s |
| row_1114 | exact_match | True | 1.0000 | $0.000108 | 1.08 s |
| row_1118 | exact_match | False | 0.0000 | $0.000054 | 1.17 s |
| row_1119 | exact_match | True | 1.0000 | $0.000044 | 0.53 s |
| row_1963 | exact_match | True | 1.0000 | $0.000038 | 0.50 s |
| row_1964 | exact_match | True | 1.0000 | $0.000017 | 0.52 s |
| row_1968 | exact_match | True | 1.0000 | $0.000085 | 0.83 s |
| row_1976 | exact_match | True | 1.0000 | $0.000041 | 0.68 s |
| row_1977 | exact_match | True | 1.0000 | $0.000036 | 0.64 s |
| row_1981 | exact_match | True | 1.0000 | $0.000055 | 0.61 s |
| row_1983 | exact_match | True | 1.0000 | $0.000061 | 0.53 s |
| row_1987 | exact_match | True | 1.0000 | $0.000045 | 0.49 s |
| row_1988 | exact_match | True | 1.0000 | $0.000052 | 0.47 s |
| row_1991 | exact_match | True | 1.0000 | $0.000027 | 0.33 s |
| row_1992 | exact_match | True | 1.0000 | $0.000017 | 0.99 s |
| row_1993 | exact_match | True | 1.0000 | $0.000016 | 0.45 s |
| row_1994 | exact_match | True | 1.0000 | $0.000136 | 1.73 s |
| row_1998 | exact_match | True | 1.0000 | $0.000020 | 0.63 s |
| row_2000 | exact_match | True | 1.0000 | $0.000029 | 0.39 s |
| row_1681 | exact_match | True | 1.0000 | $0.000031 | 0.39 s |
| row_1682 | exact_match | True | 1.0000 | $0.000012 | 0.36 s |
| row_1685 | exact_match | True | 1.0000 | $0.000028 | 0.39 s |
| row_1686 | exact_match | True | 1.0000 | $0.000038 | 0.65 s |
| row_1690 | exact_match | True | 1.0000 | $0.000120 | 1.75 s |
| row_1696 | exact_match | True | 1.0000 | $0.000123 | 0.78 s |
| row_1700 | exact_match | True | 1.0000 | $0.000027 | 0.34 s |
| row_1703 | exact_match | True | 1.0000 | $0.000076 | 0.85 s |
| row_1705 | exact_match | True | 1.0000 | $0.000032 | 0.51 s |
| row_1706 | exact_match | True | 1.0000 | $0.000043 | 0.61 s |
| row_1707 | exact_match | True | 1.0000 | $0.000071 | 0.67 s |
| row_1712 | exact_match | True | 1.0000 | $0.000020 | 0.72 s |
| row_1713 | exact_match | True | 1.0000 | $0.000093 | 0.87 s |
| row_1714 | exact_match | True | 1.0000 | $0.000111 | 1.00 s |
| row_1716 | exact_match | True | 1.0000 | $0.000095 | 0.69 s |
| row_1761 | exact_match | True | 1.0000 | $0.000016 | 0.25 s |
| row_1762 | exact_match | True | 1.0000 | $0.000017 | 0.25 s |
| row_1765 | exact_match | True | 1.0000 | $0.000026 | 0.34 s |
| row_1766 | exact_match | True | 1.0000 | $0.000032 | 0.38 s |
| row_1767 | exact_match | True | 1.0000 | $0.000051 | 0.81 s |
| row_1768 | exact_match | False | 0.0000 | $0.000431 | 4.93 s |
| row_1769 | exact_match | True | 1.0000 | $0.000036 | 0.46 s |
| row_1776 | exact_match | True | 1.0000 | $0.000024 | 0.59 s |
| row_1785 | exact_match | True | 1.0000 | $0.000056 | 0.64 s |
| row_1788 | exact_match | True | 1.0000 | $0.000018 | 0.74 s |
| row_1789 | exact_match | True | 1.0000 | $0.000069 | 0.52 s |
| row_1790 | exact_match | True | 1.0000 | $0.000057 | 0.50 s |
| row_1791 | exact_match | True | 1.0000 | $0.000101 | 1.26 s |
| row_1792 | exact_match | True | 1.0000 | $0.000034 | 0.35 s |
| row_1795 | exact_match | True | 1.0000 | $0.000035 | 0.39 s |

### Labels

Macro F1 85% · accuracy 86% over 119 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_arrival" labeled "card_delivery_estimate" (6 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.
2. "card_payment_not_recognised" is found in 10 of 15 cases (recall 67%): describe it more precisely, or add an example of it.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 14 | 12 | 67% | 57% | 62% | card_delivery_estimate (6) |
| card_delivery_estimate | 15 | 17 | 65% | 73% | 69% | card_arrival (4) |
| card_payment_not_recognised | 15 | 10 | 100% | 67% | 80% | compromised_card (5) |
| compromised_card | 15 | 19 | 74% | 93% | 82% | lost_or_stolen_card (1) |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 14 | 100% | 93% | 97% | request_refund (1) |
| request_refund | 15 | 16 | 94% | 100% | 97% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 8 | 6 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 4 | 11 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 10 | 5 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 0 | 14 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 14 | 1 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## z-ai/glm-5.3-flash — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | True | 1.0000 | $0.000031 | 0.99 s |
| row_0005 | exact_match | True | 1.0000 | $0.000054 | 2.39 s |
| row_0008 | exact_match | True | 1.0000 | $0.000039 | 0.81 s |
| row_0013 | exact_match | True | 1.0000 | $0.000035 | 0.81 s |
| row_0016 | exact_match | False | 0.0000 | $0.000048 | 1.64 s |
| row_0017 | exact_match | True | 1.0000 | $0.000047 | 1.59 s |
| row_0018 | exact_match | True | 1.0000 | $0.000106 | 1.59 s |
| row_0019 | exact_match | True | 1.0000 | $0.000043 | 2.10 s |
| row_0021 | exact_match | True | 1.0000 | $0.000070 | 1.47 s |
| row_0022 | exact_match | True | 1.0000 | $0.000109 | 1.92 s |
| row_0031 | exact_match | True | 1.0000 | $0.000060 | 1.32 s |
| row_0037 | exact_match | True | 1.0000 | $0.000062 | 1.55 s |
| row_0038 | exact_match | False | 0.0000 | $0.000072 | 1.30 s |
| row_0039 | exact_match | True | 1.0000 | $0.000042 | 1.06 s |
| row_0040 | exact_match | True | 1.0000 | $0.000033 | 0.94 s |
| row_0282 | exact_match | False | 0.0000 | $0.000038 | 1.06 s |
| row_0283 | exact_match | True | 1.0000 | $0.000034 | 1.40 s |
| row_0284 | exact_match | True | 1.0000 | $0.000011 | 0.62 s |
| row_0289 | exact_match | True | 1.0000 | $0.000032 | 1.07 s |
| row_0291 | exact_match | True | 1.0000 | $0.000030 | 0.67 s |
| row_0292 | exact_match | True | 1.0000 | $0.000033 | 0.48 s |
| row_0293 | exact_match | True | 1.0000 | $0.000077 | 1.39 s |
| row_0298 | exact_match | False | 0.0000 | $0.000136 | 2.71 s |
| row_0302 | exact_match | True | 1.0000 | $0.000043 | 0.92 s |
| row_0305 | exact_match | False | 0.0000 | $0.000084 | 1.99 s |
| row_0312 | exact_match | True | 1.0000 | $0.000036 | 1.12 s |
| row_0313 | exact_match | False | 0.0000 | $0.000056 | 1.20 s |
| row_0314 | exact_match | False | 0.0000 | $0.000032 | 0.90 s |
| row_0317 | exact_match | False | 0.0000 | $0.000182 | 2.83 s |
| row_0320 | exact_match | True | 1.0000 | $0.000014 | 0.61 s |
| row_0443 | exact_match | True | 1.0000 | $0.000029 | 0.71 s |
| row_0444 | exact_match | True | 1.0000 | $0.000034 | 1.13 s |
| row_0445 | exact_match | True | 1.0000 | $0.000014 | 0.61 s |
| row_0446 | exact_match | True | 1.0000 | $0.000020 | 0.60 s |
| row_0453 | exact_match | True | 1.0000 | $0.000016 | 0.56 s |
| row_0454 | exact_match | True | 1.0000 | $0.000045 | 0.71 s |
| row_0455 | exact_match | True | 1.0000 | $0.000035 | 0.74 s |
| row_0458 | exact_match | True | 1.0000 | $0.000034 | 0.96 s |
| row_0460 | exact_match | True | 1.0000 | $0.000022 | 0.56 s |
| row_0463 | exact_match | True | 1.0000 | $0.000058 | 1.25 s |
| row_0466 | exact_match | True | 1.0000 | $0.000024 | 0.83 s |
| row_0469 | exact_match | True | 1.0000 | $0.000021 | 0.57 s |
| row_0471 | exact_match | True | 1.0000 | $0.000020 | 0.78 s |
| row_0475 | exact_match | True | 1.0000 | $0.000024 | 0.66 s |
| row_0476 | exact_match | True | 1.0000 | $0.000024 | 0.64 s |
| row_1404 | exact_match | True | 1.0000 | $0.000056 | 1.15 s |
| row_1406 | exact_match | True | 1.0000 | $0.000017 | 0.49 s |
| row_1407 | exact_match | True | 1.0000 | $0.000043 | 0.85 s |
| row_1412 | exact_match | True | 1.0000 | $0.000028 | 0.94 s |
| row_1414 | exact_match | True | 1.0000 | $0.000061 | 1.27 s |
| row_1417 | exact_match | True | 1.0000 | $0.000040 | 1.29 s |
| row_1418 | exact_match | True | 1.0000 | $0.000071 | 1.51 s |
| row_1421 | exact_match | True | 1.0000 | $0.000055 | 1.22 s |
| row_1422 | exact_match | False | 0.0000 | $0.000067 | 1.82 s |
| row_1425 | exact_match | True | 1.0000 | $0.000092 | 1.56 s |
| row_1429 | exact_match | True | 1.0000 | $0.000021 | 0.59 s |
| row_1430 | exact_match | True | 1.0000 | $0.000014 | 1.80 s |
| row_1433 | exact_match | True | 1.0000 | $0.000035 | 0.95 s |
| row_1437 | exact_match | True | 1.0000 | $0.000035 | 0.85 s |
| row_1438 | exact_match | True | 1.0000 | $0.000041 | 0.88 s |
| row_1081 | exact_match | True | 1.0000 | $0.000033 | 0.78 s |
| row_1082 | exact_match | True | 1.0000 | $0.000045 | 1.13 s |
| row_1084 | exact_match | True | 1.0000 | $0.000043 | 1.06 s |
| row_1089 | exact_match | True | 1.0000 | $0.000072 | 1.58 s |
| row_1093 | exact_match | False | 0.0000 | $0.000088 | 2.21 s |
| row_1095 | exact_match | True | 1.0000 | $0.000042 | 1.14 s |
| row_1096 | exact_match | True | 1.0000 | $0.000029 | 1.20 s |
| row_1105 | exact_match | True | 1.0000 | $0.000053 | 1.13 s |
| row_1106 | exact_match | False | 0.0000 | $0.000014 | 0.77 s |
| row_1107 | exact_match | True | 1.0000 | $0.000027 | 0.77 s |
| row_1111 | exact_match | False | 0.0000 | $0.000050 | 1.03 s |
| row_1113 | exact_match | False | 0.0000 | $0.000075 | 1.34 s |
| row_1114 | exact_match | True | 1.0000 | $0.000041 | 1.44 s |
| row_1118 | exact_match | False | 0.0000 | $0.000075 | 1.22 s |
| row_1119 | exact_match | True | 1.0000 | $0.000039 | 1.08 s |
| row_1963 | exact_match | True | 1.0000 | $0.000024 | 0.62 s |
| row_1964 | exact_match | True | 1.0000 | $0.000020 | 0.54 s |
| row_1968 | exact_match | True | 1.0000 | $0.000028 | 0.61 s |
| row_1976 | exact_match | True | 1.0000 | $0.000026 | 0.60 s |
| row_1977 | exact_match | True | 1.0000 | $0.000036 | 0.77 s |
| row_1981 | exact_match | True | 1.0000 | $0.000037 | 0.76 s |
| row_1983 | exact_match | True | 1.0000 | $0.000062 | 1.28 s |
| row_1987 | exact_match | True | 1.0000 | $0.000029 | 0.58 s |
| row_1988 | exact_match | True | 1.0000 | $0.000014 | 0.41 s |
| row_1991 | exact_match | True | 1.0000 | $0.000021 | 0.87 s |
| row_1992 | exact_match | True | 1.0000 | $0.000012 | 0.41 s |
| row_1993 | exact_match | True | 1.0000 | $0.000028 | 0.76 s |
| row_1994 | exact_match | True | 1.0000 | $0.000065 | 1.18 s |
| row_1998 | exact_match | True | 1.0000 | $0.000022 | 0.62 s |
| row_2000 | exact_match | True | 1.0000 | $0.000030 | 0.50 s |
| row_1681 | exact_match | True | 1.0000 | $0.000024 | 0.56 s |
| row_1682 | exact_match | True | 1.0000 | $0.000010 | 1.37 s |
| row_1685 | exact_match | True | 1.0000 | $0.000022 | 0.84 s |
| row_1686 | exact_match | True | 1.0000 | $0.000017 | 0.66 s |
| row_1690 | exact_match | False | 0.0000 | $0.000119 | 2.28 s |
| row_1696 | exact_match | True | 1.0000 | $0.000052 | 1.03 s |
| row_1700 | exact_match | True | 1.0000 | $0.000019 | 0.60 s |
| row_1703 | exact_match | True | 1.0000 | $0.000030 | 0.92 s |
| row_1705 | exact_match | True | 1.0000 | $0.000033 | 0.73 s |
| row_1706 | exact_match | True | 1.0000 | $0.000042 | 0.98 s |
| row_1707 | exact_match | True | 1.0000 | $0.000032 | 1.08 s |
| row_1712 | exact_match | True | 1.0000 | $0.000042 | 0.86 s |
| row_1713 | exact_match | True | 1.0000 | $0.000039 | 0.83 s |
| row_1714 | exact_match | True | 1.0000 | $0.000093 | 1.63 s |
| row_1716 | exact_match | True | 1.0000 | $0.000042 | 1.06 s |
| row_1761 | exact_match | True | 1.0000 | $0.000027 | 0.62 s |
| row_1762 | exact_match | True | 1.0000 | $0.000029 | 0.57 s |
| row_1765 | exact_match | True | 1.0000 | $0.000022 | 0.59 s |
| row_1766 | exact_match | True | 1.0000 | $0.000044 | 1.12 s |
| row_1767 | exact_match | True | 1.0000 | $0.000030 | 0.79 s |
| row_1768 | exact_match | True | 1.0000 | $0.000117 | 2.29 s |
| row_1769 | exact_match | True | 1.0000 | $0.000036 | 1.00 s |
| row_1776 | exact_match | True | 1.0000 | $0.000027 | 0.86 s |
| row_1785 | exact_match | True | 1.0000 | $0.000069 | 1.45 s |
| row_1788 | exact_match | True | 1.0000 | $0.000030 | 0.61 s |
| row_1789 | exact_match | True | 1.0000 | $0.000010 | 0.79 s |
| row_1790 | exact_match | True | 1.0000 | $0.000034 | 0.65 s |
| row_1791 | exact_match | True | 1.0000 | $0.000046 | 1.39 s |
| row_1792 | exact_match | True | 1.0000 | $0.000031 | 0.89 s |
| row_1795 | exact_match | True | 1.0000 | $0.000032 | 0.56 s |

### Labels

Macro F1 87% · accuracy 88% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_delivery_estimate" labeled "card_arrival" (6 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.
2. "card_payment_not_recognised" is found in 10 of 15 cases (recall 67%): describe it more precisely, or add an example of it.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 19 | 68% | 87% | 76% | card_delivery_estimate (2) |
| card_delivery_estimate | 15 | 11 | 82% | 60% | 69% | card_arrival (6) |
| card_payment_not_recognised | 15 | 10 | 100% | 67% | 80% | compromised_card (5) |
| compromised_card | 15 | 19 | 74% | 93% | 82% | lost_or_stolen_card (1) |
| lost_or_stolen_card | 15 | 16 | 94% | 100% | 97% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 14 | 100% | 93% | 97% | transaction_charged_twice (1) |
| transaction_charged_twice | 15 | 16 | 94% | 100% | 97% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 13 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_delivery_estimate | 6 | 9 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 10 | 5 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 0 | 14 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 14 | 1 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## openai/gpt-oss-120b — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | False | 0.0000 | $0.000041 | 0.54 s |
| row_0005 | exact_match | True | 1.0000 | $0.000016 | 0.69 s |
| row_0008 | exact_match | True | 1.0000 | $0.000038 | 0.50 s |
| row_0013 | exact_match | True | 1.0000 | $0.000089 | 0.62 s |
| row_0016 | exact_match | False | 0.0000 | $0.000075 | 0.86 s |
| row_0017 | exact_match | True | 1.0000 | $0.000084 | 0.56 s |
| row_0018 | exact_match | True | 1.0000 | $0.000112 | 0.69 s |
| row_0019 | exact_match | True | 1.0000 | $0.000024 | 0.77 s |
| row_0021 | exact_match | True | 1.0000 | $0.000035 | 0.44 s |
| row_0022 | exact_match | True | 1.0000 | $0.000064 | 0.80 s |
| row_0031 | exact_match | True | 1.0000 | $0.000019 | 0.84 s |
| row_0037 | exact_match | True | 1.0000 | $0.000066 | 0.77 s |
| row_0038 | exact_match | False | 0.0000 | $0.000084 | 0.58 s |
| row_0039 | exact_match | True | 1.0000 | $0.000052 | 0.70 s |
| row_0040 | exact_match | True | 1.0000 | $0.000150 | 0.92 s |
| row_0282 | exact_match | False | 0.0000 | $0.000024 | 0.77 s |
| row_0283 | exact_match | True | 1.0000 | $0.000046 | 1.03 s |
| row_0284 | exact_match | True | 1.0000 | $0.000050 | 0.58 s |
| row_0289 | exact_match | True | 1.0000 | $0.000012 | 0.70 s |
| row_0291 | exact_match | True | 1.0000 | $0.000031 | 0.52 s |
| row_0292 | exact_match | True | 1.0000 | $0.000051 | 0.61 s |
| row_0293 | exact_match | True | 1.0000 | $0.000078 | 0.54 s |
| row_0298 | exact_match | True | 1.0000 | $0.000024 | 1.15 s |
| row_0302 | exact_match | True | 1.0000 | $0.000115 | 0.25 s |
| row_0305 | exact_match | True | 1.0000 | $0.000060 | 0.69 s |
| row_0312 | exact_match | True | 1.0000 | $0.000048 | 0.59 s |
| row_0313 | exact_match | False | 0.0000 | $0.000047 | 0.58 s |
| row_0314 | exact_match | True | 1.0000 | $0.000055 | 0.72 s |
| row_0317 | exact_match | False | 0.0000 | $0.000046 | 0.41 s |
| row_0320 | exact_match | True | 1.0000 | $0.000065 | 0.80 s |
| row_0443 | exact_match | True | 1.0000 | $0.000033 | 0.50 s |
| row_0444 | exact_match | True | 1.0000 | $0.000020 | 0.38 s |
| row_0445 | exact_match | True | 1.0000 | $0.000047 | 0.40 s |
| row_0446 | exact_match | True | 1.0000 | $0.000011 | 0.62 s |
| row_0453 | exact_match | True | 1.0000 | $0.000014 | 0.46 s |
| row_0454 | exact_match | True | 1.0000 | $0.000035 | 0.42 s |
| row_0455 | exact_match | True | 1.0000 | $0.000048 | 0.40 s |
| row_0458 | exact_match | True | 1.0000 | $0.000020 | 0.27 s |
| row_0460 | exact_match | True | 1.0000 | $0.000085 | 0.19 s |
| row_0463 | exact_match | True | 1.0000 | $0.000079 | 1.06 s |
| row_0466 | exact_match | True | 1.0000 | $0.000023 | 0.27 s |
| row_0469 | exact_match | True | 1.0000 | $0.000018 | 0.23 s |
| row_0471 | exact_match | True | 1.0000 | $0.000031 | 0.46 s |
| row_0475 | exact_match | True | 1.0000 | $0.000013 | 0.72 s |
| row_0476 | exact_match | True | 1.0000 | $0.000021 | 0.27 s |
| row_1404 | exact_match | True | 1.0000 | $0.000033 | 0.82 s |
| row_1406 | exact_match | True | 1.0000 | $0.000038 | 0.48 s |
| row_1407 | exact_match | False | 0.0000 | $0.000037 | 0.51 s |
| row_1412 | exact_match | True | 1.0000 | $0.000023 | 1.16 s |
| row_1414 | exact_match | True | 1.0000 | $0.000032 | 0.36 s |
| row_1417 | exact_match | True | 1.0000 | $0.000034 | 1.19 s |
| row_1418 | exact_match | True | 1.0000 | $0.000026 | 0.31 s |
| row_1421 | exact_match | True | 1.0000 | $0.000065 | 0.72 s |
| row_1422 | exact_match | False | 0.0000 | $0.000034 | 2.04 s |
| row_1425 | exact_match | False | 0.0000 | $0.000136 | 0.27 s |
| row_1429 | exact_match | True | 1.0000 | $0.000047 | 0.61 s |
| row_1430 | exact_match | True | 1.0000 | $0.000123 | 0.69 s |
| row_1433 | exact_match | True | 1.0000 | $0.000041 | 0.53 s |
| row_1437 | exact_match | True | 1.0000 | $0.000039 | 0.52 s |
| row_1438 | exact_match | True | 1.0000 | $0.000034 | 0.44 s |
| row_1081 | exact_match | True | 1.0000 | $0.000035 | 0.46 s |
| row_1082 | exact_match | True | 1.0000 | $0.000016 | 0.50 s |
| row_1084 | exact_match | True | 1.0000 | $0.000023 | 0.24 s |
| row_1089 | exact_match | True | 1.0000 | $0.000016 | 0.62 s |
| row_1093 | exact_match | True | 1.0000 | $0.000051 | 2.76 s |
| row_1095 | exact_match | True | 1.0000 | $0.000014 | 0.95 s |
| row_1096 | exact_match | True | 1.0000 | $0.000021 | 0.28 s |
| row_1105 | exact_match | True | 1.0000 | $0.000113 | 0.25 s |
| row_1106 | exact_match | True | 1.0000 | $0.000055 | 0.65 s |
| row_1107 | exact_match | True | 1.0000 | $0.000089 | 0.27 s |
| row_1111 | exact_match | False | 0.0000 | $0.000041 | 2.53 s |
| row_1113 | exact_match | True | 1.0000 | $0.000035 | 0.49 s |
| row_1114 | exact_match | True | 1.0000 | $0.000017 | 0.99 s |
| row_1118 | exact_match | True | 1.0000 | $0.000028 | 0.70 s |
| row_1119 | exact_match | True | 1.0000 | $0.000022 | 0.38 s |
| row_1963 | exact_match | True | 1.0000 | $0.000037 | 0.55 s |
| row_1964 | exact_match | True | 1.0000 | $0.000036 | 0.46 s |
| row_1968 | exact_match | True | 1.0000 | $0.000027 | 0.47 s |
| row_1976 | exact_match | True | 1.0000 | $0.000035 | 0.47 s |
| row_1977 | exact_match | True | 1.0000 | $0.000035 | 0.48 s |
| row_1981 | exact_match | True | 1.0000 | $0.000036 | 0.46 s |
| row_1983 | exact_match | True | 1.0000 | $0.000102 | 0.30 s |
| row_1987 | exact_match | True | 1.0000 | $0.000021 | 0.32 s |
| row_1988 | exact_match | True | 1.0000 | $0.000035 | 0.42 s |
| row_1991 | exact_match | True | 1.0000 | $0.000015 | 0.63 s |
| row_1992 | exact_match | True | 1.0000 | $0.000019 | 0.26 s |
| row_1993 | exact_match | True | 1.0000 | $0.000035 | 0.51 s |
| row_1994 | exact_match | True | 1.0000 | $0.000102 | 0.23 s |
| row_1998 | exact_match | True | 1.0000 | $0.000013 | 0.85 s |
| row_2000 | exact_match | True | 1.0000 | $0.000095 | 0.18 s |
| row_1681 | exact_match | True | 1.0000 | $0.000017 | 0.73 s |
| row_1682 | exact_match | True | 1.0000 | $0.000050 | 0.43 s |
| row_1685 | exact_match | True | 1.0000 | $0.000086 | 0.26 s |
| row_1686 | exact_match | True | 1.0000 | $0.000036 | 0.41 s |
| row_1690 | exact_match | True | 1.0000 | $0.000040 | 2.14 s |
| row_1696 | exact_match | True | 1.0000 | $0.000024 | 1.19 s |
| row_1700 | exact_match | True | 1.0000 | $0.000035 | 0.46 s |
| row_1703 | exact_match | True | 1.0000 | $0.000021 | 0.75 s |
| row_1705 | exact_match | True | 1.0000 | $0.000054 | 0.47 s |
| row_1706 | exact_match | True | 1.0000 | $0.000022 | 0.24 s |
| row_1707 | exact_match | True | 1.0000 | $0.000021 | 0.20 s |
| row_1712 | exact_match | True | 1.0000 | $0.000035 | 0.50 s |
| row_1713 | exact_match | True | 1.0000 | $0.000057 | 0.65 s |
| row_1714 | exact_match | True | 1.0000 | $0.000047 | 0.56 s |
| row_1716 | exact_match | True | 1.0000 | $0.000040 | 0.52 s |
| row_1761 | exact_match | True | 1.0000 | $0.000032 | 0.47 s |
| row_1762 | exact_match | True | 1.0000 | $0.000052 | 0.45 s |
| row_1765 | exact_match | True | 1.0000 | $0.000031 | 0.42 s |
| row_1766 | exact_match | True | 1.0000 | $0.000021 | 0.66 s |
| row_1767 | exact_match | True | 1.0000 | $0.000049 | 0.60 s |
| row_1768 | exact_match | True | 1.0000 | $0.000043 | 1.41 s |
| row_1769 | exact_match | True | 1.0000 | $0.000053 | 0.49 s |
| row_1776 | exact_match | True | 1.0000 | $0.000038 | 0.50 s |
| row_1785 | exact_match | True | 1.0000 | $0.000021 | 0.66 s |
| row_1788 | exact_match | True | 1.0000 | $0.000033 | 0.52 s |
| row_1789 | exact_match | True | 1.0000 | $0.000088 | 0.30 s |
| row_1790 | exact_match | True | 1.0000 | $0.000095 | 0.30 s |
| row_1791 | exact_match | True | 1.0000 | $0.000053 | 0.60 s |
| row_1792 | exact_match | True | 1.0000 | $0.000022 | 0.27 s |
| row_1795 | exact_match | True | 1.0000 | $0.000017 | 0.77 s |

### Labels

Macro F1 92% · accuracy 92% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_delivery_estimate" labeled "card_arrival" (3 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 15 | 80% | 80% | 80% | card_delivery_estimate (2) |
| card_delivery_estimate | 15 | 14 | 86% | 80% | 83% | card_arrival (3) |
| card_payment_not_recognised | 15 | 16 | 88% | 93% | 90% | compromised_card (1) |
| compromised_card | 15 | 13 | 92% | 80% | 86% | card_payment_not_recognised (2) |
| lost_or_stolen_card | 15 | 17 | 88% | 100% | 94% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 12 | 2 | 0 | 0 | 1 | 0 | 0 | 0 |
| card_delivery_estimate | 3 | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 14 | 1 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 2 | 12 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## google/gemma-4-31b-it — prompt `labels`

| Test case | Evaluation | Match | Score | Cost | Latency |
| --- | --- | --- | --- | --- | --- |
| row_0001 | exact_match | False | 0.0000 | $0.000038 | 0.81 s |
| row_0005 | exact_match | True | 1.0000 | $0.000013 | 0.29 s |
| row_0008 | exact_match | True | 1.0000 | $0.000016 | 0.25 s |
| row_0013 | exact_match | True | 1.0000 | $0.000012 | 0.32 s |
| row_0016 | exact_match | False | 0.0000 | $0.000014 | 0.52 s |
| row_0017 | exact_match | False | 0.0000 | $0.000018 | 0.23 s |
| row_0018 | exact_match | True | 1.0000 | $0.000011 | 0.44 s |
| row_0019 | exact_match | True | 1.0000 | $0.000012 | 0.28 s |
| row_0021 | exact_match | True | 1.0000 | $0.000012 | 1.96 s |
| row_0022 | exact_match | False | 0.0000 | $0.000010 | 0.32 s |
| row_0031 | exact_match | True | 1.0000 | $0.000015 | 0.24 s |
| row_0037 | exact_match | True | 1.0000 | $0.000027 | 0.28 s |
| row_0038 | exact_match | False | 0.0000 | $0.000015 | 0.27 s |
| row_0039 | exact_match | False | 0.0000 | $0.000013 | 0.90 s |
| row_0040 | exact_match | False | 0.0000 | $0.000012 | 0.37 s |
| row_0282 | exact_match | False | 0.0000 | $0.000015 | 0.22 s |
| row_0283 | exact_match | True | 1.0000 | $0.000021 | 0.29 s |
| row_0284 | exact_match | True | 1.0000 | $0.000023 | 0.28 s |
| row_0289 | exact_match | True | 1.0000 | $0.000011 | 0.31 s |
| row_0291 | exact_match | True | 1.0000 | $0.000010 | 0.34 s |
| row_0292 | exact_match | True | 1.0000 | $0.000010 | 0.33 s |
| row_0293 | exact_match | True | 1.0000 | $0.000016 | 0.22 s |
| row_0298 | exact_match | True | 1.0000 | $0.000011 | 0.30 s |
| row_0302 | exact_match | True | 1.0000 | $0.000011 | 0.64 s |
| row_0305 | exact_match | True | 1.0000 | $0.000011 | 0.40 s |
| row_0312 | exact_match | True | 1.0000 | $0.000016 | 0.45 s |
| row_0313 | exact_match | False | 0.0000 | $0.000012 | 0.31 s |
| row_0314 | exact_match | False | 0.0000 | $0.000010 | 0.41 s |
| row_0317 | exact_match | True | 1.0000 | $0.000011 | 0.29 s |
| row_0320 | exact_match | True | 1.0000 | $0.000020 | 0.30 s |
| row_0443 | exact_match | True | 1.0000 | $0.000014 | 1.42 s |
| row_0444 | exact_match | True | 1.0000 | $0.000012 | 0.41 s |
| row_0445 | exact_match | True | 1.0000 | $0.000019 | 0.22 s |
| row_0446 | exact_match | True | 1.0000 | $0.000024 | 0.57 s |
| row_0453 | exact_match | True | 1.0000 | $0.000017 | 0.25 s |
| row_0454 | exact_match | True | 1.0000 | $0.000013 | 0.43 s |
| row_0455 | exact_match | True | 1.0000 | $0.000043 | 0.31 s |
| row_0458 | exact_match | True | 1.0000 | $0.000024 | 0.28 s |
| row_0460 | exact_match | True | 1.0000 | $0.000016 | 0.28 s |
| row_0463 | exact_match | True | 1.0000 | $0.000017 | 0.34 s |
| row_0466 | exact_match | True | 1.0000 | $0.000029 | 0.41 s |
| row_0469 | exact_match | True | 1.0000 | $0.000022 | 0.28 s |
| row_0471 | exact_match | True | 1.0000 | $0.000012 | 0.41 s |
| row_0475 | exact_match | True | 1.0000 | $0.000014 | 0.32 s |
| row_0476 | exact_match | True | 1.0000 | $0.000019 | 0.92 s |
| row_1404 | exact_match | True | 1.0000 | $0.000022 | 0.26 s |
| row_1406 | exact_match | True | 1.0000 | $0.000017 | 0.24 s |
| row_1407 | exact_match | True | 1.0000 | $0.000012 | 0.44 s |
| row_1412 | exact_match | True | 1.0000 | $0.000011 | 0.38 s |
| row_1414 | exact_match | True | 1.0000 | $0.000012 | 0.40 s |
| row_1417 | exact_match | True | 1.0000 | $0.000013 | 0.48 s |
| row_1418 | exact_match | True | 1.0000 | $0.000029 | 0.27 s |
| row_1421 | exact_match | True | 1.0000 | $0.000017 | 0.27 s |
| row_1422 | exact_match | False | 0.0000 | $0.000014 | 0.36 s |
| row_1425 | exact_match | True | 1.0000 | $0.000012 | 0.37 s |
| row_1429 | exact_match | True | 1.0000 | $0.000028 | 0.33 s |
| row_1430 | exact_match | True | 1.0000 | $0.000011 | 0.37 s |
| row_1433 | exact_match | True | 1.0000 | $0.000013 | 0.38 s |
| row_1437 | exact_match | True | 1.0000 | $0.000013 | 0.32 s |
| row_1438 | exact_match | True | 1.0000 | $0.000024 | 0.29 s |
| row_1081 | exact_match | True | 1.0000 | $0.000017 | 0.25 s |
| row_1082 | exact_match | True | 1.0000 | $0.000014 | 0.33 s |
| row_1084 | exact_match | True | 1.0000 | $0.000018 | 0.37 s |
| row_1089 | exact_match | True | 1.0000 | $0.000012 | 0.40 s |
| row_1093 | exact_match | False | 0.0000 | $0.000016 | 0.32 s |
| row_1095 | exact_match | True | 1.0000 | $0.000011 | 0.37 s |
| row_1096 | exact_match | True | 1.0000 | $0.000017 | 0.24 s |
| row_1105 | exact_match | True | 1.0000 | $0.000038 | 0.27 s |
| row_1106 | exact_match | False | 0.0000 | $0.000020 | 0.26 s |
| row_1107 | exact_match | True | 1.0000 | $0.000012 | 0.33 s |
| row_1111 | exact_match | False | 0.0000 | $0.000022 | 0.28 s |
| row_1113 | exact_match | False | 0.0000 | $0.000015 | 0.43 s |
| row_1114 | exact_match | True | 1.0000 | $0.000014 | 0.31 s |
| row_1118 | exact_match | True | 1.0000 | $0.000014 | 0.32 s |
| row_1119 | exact_match | True | 1.0000 | $0.000024 | 0.29 s |
| row_1963 | exact_match | True | 1.0000 | $0.000025 | 0.59 s |
| row_1964 | exact_match | True | 1.0000 | $0.000016 | 0.21 s |
| row_1968 | exact_match | True | 1.0000 | $0.000014 | 0.29 s |
| row_1976 | exact_match | True | 1.0000 | $0.000016 | 0.24 s |
| row_1977 | exact_match | True | 1.0000 | $0.000011 | 0.69 s |
| row_1981 | exact_match | True | 1.0000 | $0.000023 | 0.28 s |
| row_1983 | exact_match | True | 1.0000 | $0.000014 | 0.36 s |
| row_1987 | exact_match | True | 1.0000 | $0.000011 | 0.29 s |
| row_1988 | exact_match | True | 1.0000 | $0.000024 | 0.27 s |
| row_1991 | exact_match | True | 1.0000 | $0.000012 | 0.41 s |
| row_1992 | exact_match | True | 1.0000 | $0.000015 | 0.27 s |
| row_1993 | exact_match | True | 1.0000 | $0.000016 | 0.27 s |
| row_1994 | exact_match | True | 1.0000 | $0.000021 | 0.23 s |
| row_1998 | exact_match | True | 1.0000 | $0.000022 | 0.26 s |
| row_2000 | exact_match | True | 1.0000 | $0.000017 | 0.28 s |
| row_1681 | exact_match | True | 1.0000 | $0.000018 | 0.19 s |
| row_1682 | exact_match | True | 1.0000 | $0.000015 | 0.27 s |
| row_1685 | exact_match | True | 1.0000 | $0.000012 | 0.29 s |
| row_1686 | exact_match | True | 1.0000 | $0.000012 | 0.40 s |
| row_1690 | exact_match | True | 1.0000 | $0.000012 | 0.46 s |
| row_1696 | exact_match | True | 1.0000 | $0.000015 | 0.38 s |
| row_1700 | exact_match | True | 1.0000 | $0.000011 | 0.28 s |
| row_1703 | exact_match | True | 1.0000 | $0.000022 | 0.27 s |
| row_1705 | exact_match | True | 1.0000 | $0.000010 | 0.32 s |
| row_1706 | exact_match | True | 1.0000 | $0.000011 | 0.30 s |
| row_1707 | exact_match | True | 1.0000 | $0.000018 | 0.20 s |
| row_1712 | exact_match | True | 1.0000 | $0.000015 | 0.37 s |
| row_1713 | exact_match | True | 1.0000 | $0.000036 | 0.31 s |
| row_1714 | exact_match | True | 1.0000 | $0.000025 | 0.28 s |
| row_1716 | exact_match | True | 1.0000 | $0.000015 | 0.24 s |
| row_1761 | exact_match | True | 1.0000 | $0.000011 | 0.83 s |
| row_1762 | exact_match | True | 1.0000 | $0.000018 | 0.23 s |
| row_1765 | exact_match | True | 1.0000 | $0.000023 | 0.26 s |
| row_1766 | exact_match | True | 1.0000 | $0.000015 | 0.29 s |
| row_1767 | exact_match | True | 1.0000 | $0.000013 | 0.34 s |
| row_1768 | exact_match | True | 1.0000 | $0.000018 | 0.22 s |
| row_1769 | exact_match | True | 1.0000 | $0.000017 | 0.33 s |
| row_1776 | exact_match | True | 1.0000 | $0.000013 | 0.45 s |
| row_1785 | exact_match | True | 1.0000 | $0.000017 | 0.27 s |
| row_1788 | exact_match | True | 1.0000 | $0.000017 | 0.25 s |
| row_1789 | exact_match | True | 1.0000 | $0.000019 | 0.23 s |
| row_1790 | exact_match | True | 1.0000 | $0.000012 | 0.66 s |
| row_1791 | exact_match | True | 1.0000 | $0.000021 | 0.28 s |
| row_1792 | exact_match | True | 1.0000 | $0.000012 | 0.57 s |
| row_1795 | exact_match | True | 1.0000 | $0.000012 | 0.27 s |

### Labels

Macro F1 87% · accuracy 88% over 120 case(s), 8 labels.

**To fix first**

1. Most frequent confusion: "card_arrival" labeled "card_delivery_estimate" (6 cases). Make the boundary between these two labels explicit in the prompt, with an example of each.

| Label | Cases | Given | Precision | Recall | F1 | Most often given instead |
| --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 15 | 11 | 73% | 53% | 62% | card_delivery_estimate (6) |
| card_delivery_estimate | 15 | 18 | 67% | 80% | 73% | card_arrival (3) |
| card_payment_not_recognised | 15 | 11 | 100% | 73% | 85% | compromised_card (4) |
| compromised_card | 15 | 18 | 78% | 93% | 85% | lost_or_stolen_card (1) |
| lost_or_stolen_card | 15 | 17 | 88% | 100% | 94% | — |
| Refund_not_showing_up | 15 | 15 | 100% | 100% | 100% | — |
| request_refund | 15 | 15 | 100% | 100% | 100% | — |
| transaction_charged_twice | 15 | 15 | 100% | 100% | 100% | — |

*Precision*: when the model gives the label, how often it is right. *Recall*: of the cases expecting it, how many get it. *F1*: both together.

Confusion matrix (rows: expected label, columns: the reply):

| Expected | card_arrival | card_delivery_estimate | card_payment_not_recognised | compromised_card | lost_or_stolen_card | Refund_not_showing_up | request_refund | transaction_charged_twice |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| card_arrival | 8 | 6 | 0 | 0 | 1 | 0 | 0 | 0 |
| card_delivery_estimate | 3 | 12 | 0 | 0 | 0 | 0 | 0 | 0 |
| card_payment_not_recognised | 0 | 0 | 11 | 4 | 0 | 0 | 0 | 0 |
| compromised_card | 0 | 0 | 0 | 14 | 1 | 0 | 0 | 0 |
| lost_or_stolen_card | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 0 |
| Refund_not_showing_up | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 |
| request_refund | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 |
| transaction_charged_twice | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |

## Quality by tag — best combo (openai/gpt-oss-120b / labels)

| Tag | Cases | Quality | Errors | |
| --- | --- | --- | --- | --- |
| card_security | 30 | 90% | 0 |  |
| delivery | 30 | 80% | 0 |  |
| refund | 30 | 100% | 0 |  |
| unexpected_payment | 30 | 97% | 0 |  |

## Recommendation

- **Best quality:** openai/gpt-oss-120b / labels (91.7%, 95% CI 85–95%)
- **Within noise:** z-ai/glm-5.3-flash / labels (87.5%), google/gemma-4-31b-it / labels (87.5%) and 2 more — not distinguishable from the best at 95%; add test cases to separate them.
- **Best value:** google/gemma-4-31b-it / labels (87.5% · $0.0020)
- **Fastest:** google/gemma-4-31b-it / labels (p50 0.31 s · 87.5%)
- ℹ️ **1 pipeline error(s)** excluded from scoring.
