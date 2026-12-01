# Benchmark results

25 questions · generator = MODEL_STRONG (`qwen2.5-3b-16k`) · judge = same model, judge cost excluded

prices (USD per 1M tokens in / out, as recorded per row): strong 0.15 / 0.6 · fast 0.15 / 0.6

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 22% | 0% | 4.26 | 1.0 | 52 / 64 | 0.0000 | 0 |
| flat | 50% | 93% | 7.45 | 1.0 | 1006 / 52 | 0.0002 | 0 |
| agentic | 50% | 96% | 10.95 | 3.0 | 3019 / 130 | 0.0005 | 0 |
| wiki | 18% | 20% | 4.10 | 1.0 | 1584 / 22 | 0.0003 | 0 |
| graph | 36% | 44% | 5.02 | 1.0 | 2567 / 55 | 0.0004 | 0 |
| hybrid | 44% | 94% | 3.69 | 1.0 | 2859 / 54 | 0.0005 | 0 |

## Accuracy by question type

| type | closed_book | flat | agentic | wiki | graph | hybrid |
|---|---|---|---|---|---|---|
| aggregation (n=2) | 0% | 25% | 25% | 0% | 0% | 25% |
| conflict (n=1) | 50% | 50% | 50% | 0% | 50% | 50% |
| cross_component (n=3) | 0% | 33% | 50% | 0% | 33% | 17% |
| multi_hop (n=4) | 50% | 50% | 50% | 38% | 38% | 62% |
| single_hop (n=13) | 23% | 50% | 46% | 15% | 31% | 38% |
| unanswerable (n=2) | 0% | 100% | 100% | 50% | 100% | 100% |

## One-off indexing cost

| index | LLM calls | tokens in / out | LLM time (s) | cost (USD) |
|---|---|---|---|---|
| wiki | 132 | 160534 / 29473 | 1010.1 | 0.0418 |
| graph | 110 | 116705 / 33638 | 1069.8 | 0.0377 |

## Per-question scores

| id | type | closed_book | flat | agentic | wiki | graph | hybrid |
|---|---|---|---|---|---|---|---|
| q01 | single_hop | 0.5 | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 |
| q02 | single_hop | 0.5 | 0.5 | 0.0 | 0.0 | 0.5 | 0.0 |
| q03 | single_hop | 0.0 | 0.5 | 0.5 | 0.0 | 0.5 | 0.0 |
| q04 | single_hop | 0.5 | 0.5 | 0.5 | 1.0 | 0.5 | 0.5 |
| q05 | single_hop | 0.0 | 0.5 | 0.5 | 0.5 | 0.0 | 0.5 |
| q06 | multi_hop | 0.5 | 0.5 | 0.5 | 1.0 | 0.5 | 1.0 |
| q07 | aggregation | 0.0 | 0.5 | 0.0 | 0.0 | 0.0 | 0.5 |
| q08 | single_hop | 0.0 | 0.5 | 0.5 | 0.0 | 0.0 | 0.5 |
| q09 | cross_component | 0.0 | 1.0 | 1.0 | 0.0 | 0.5 | 0.5 |
| q10 | cross_component | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| q11 | conflict | 0.5 | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 |
| q12 | single_hop | 0.5 | 0.5 | 0.5 | 0.0 | 0.0 | 0.5 |
| q13 | single_hop | 0.0 | 0.5 | 0.5 | 0.5 | 0.5 | 0.5 |
| q14 | cross_component | 0.0 | 0.0 | 0.5 | 0.0 | 0.5 | 0.0 |
| q15 | single_hop | 0.0 | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 |
| q16 | single_hop | 0.5 | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 |
| q17 | multi_hop | 0.5 | 0.5 | 0.5 | 0.0 | 0.0 | 0.5 |
| q18 | multi_hop | 0.5 | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 |
| q19 | single_hop | 0.5 | 0.5 | 0.5 | 0.0 | 0.0 | 0.5 |
| q20 | single_hop | 0.0 | 0.5 | 0.5 | 0.0 | 0.0 | 0.0 |
| q21 | aggregation | 0.0 | 0.0 | 0.5 | 0.0 | 0.0 | 0.0 |
| q22 | single_hop | 0.0 | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 |
| q23 | multi_hop | 0.5 | 0.5 | 0.5 | 0.5 | 0.5 | 0.5 |
| q24 | unanswerable | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q25 | unanswerable | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |

Prices come from PRICE_* in .env at run time (placeholders unless you set them); indexing cost is priced when the index is built. Latency = max(wall time, recorded LLM time): cache hits replay the original call latency.
