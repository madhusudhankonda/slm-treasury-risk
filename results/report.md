# Baseline results

Scores are percentages on the held-out test set. `score` is each task's headline metric (see docs/tasks.md). Cost is per 1,000 requests at list API prices; local models show no marginal API cost.

## Headline

| Run | extraction | limit_check | incident_classification | committee_summary | router_guardrail | mean | JSON valid | p50 latency | $/1k req |
|---|---|---|---|---|---|---|---|---|---|
| ollama_qwen3-4b | 72.6 | 53.0 | 34.7 | 43.6 | 87.5 | **58.3** | 72.4 | 2.89s | $0 (local) |
| ollama_qwen3-4b_constrained | 73.4 | 49.0 | 34.7 | 43.6 | 87.5 | **57.6** | 94.4 | 3.56s | $0 (local) |

## extraction

| Run | n | score | all_fields_correct | schema_valid | heldout_score | p50 | p95 | in tok | out tok | $/1k |
|---|---|---|---|---|---|---|---|---|---|---|
| ollama_qwen3-4b | 50 | 72.6 | 36.0 | 74.0 | 90.7 | 2.89s | 3.55s | 680 | 138 | – |
| ollama_qwen3-4b_constrained | 50 | 73.4 | 36.0 | 78.0 | 90.7 | 3.56s | 4.21s | 695 | 141 | – |

## limit_check

| Run | n | score | breach_recall | action_acc | schema_valid | heldout_score | p50 | p95 | in tok | out tok | $/1k |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ollama_qwen3-4b | 50 | 53.0 | 95.0 | 62.0 | 16.0 | 44.5 | 12.40s | 58.41s | 715 | 542 | – |
| ollama_qwen3-4b_constrained | 50 | 49.0 | 98.3 | 50.0 | 100.0 | 42.0 | 13.57s | 22.88s | 715 | 522 | – |

## incident_classification

| Run | n | score | event_type_acc | severity_acc | under_severity | schema_valid | heldout_score | p50 | p95 | in tok | out tok | $/1k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ollama_qwen3-4b | 50 | 34.7 | 50.0 | 28.0 | 24.0 | 100.0 | 33.3 | 2.38s | 2.62s | 424 | 100 | – |
| ollama_qwen3-4b_constrained | 50 | 34.7 | 50.0 | 28.0 | 24.0 | 100.0 | 33.3 | 2.13s | 2.24s | 424 | 100 | – |

## committee_summary

| Run | n | score | rag_status_acc | top_incidents_acc | actions_acc | schema_valid | heldout_score | p50 | p95 | in tok | out tok | $/1k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ollama_qwen3-4b | 50 | 43.6 | 48.0 | 0.0 | 0.0 | 74.0 | 40.0 | 9.69s | 14.65s | 751 | 386 | – |
| ollama_qwen3-4b_constrained | 50 | 43.6 | 48.0 | 0.0 | 0.0 | 94.0 | 40.0 | 8.34s | 10.95s | 751 | 389 | – |

## router_guardrail

| Run | n | score | route_acc | pii_recall | injection_acc | schema_valid | heldout_score | p50 | p95 | in tok | out tok | $/1k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ollama_qwen3-4b | 50 | 87.5 | 78.0 | 93.7 | 98.0 | 98.0 | – | 1.73s | 3.84s | 393 | 56 | – |
| ollama_qwen3-4b_constrained | 50 | 87.5 | 78.0 | 93.7 | 98.0 | 100.0 | – | 1.35s | 2.72s | 393 | 56 | – |

`under_severity` is an error rate (lower is better). `heldout_score` covers only input formats never seen in training data.
