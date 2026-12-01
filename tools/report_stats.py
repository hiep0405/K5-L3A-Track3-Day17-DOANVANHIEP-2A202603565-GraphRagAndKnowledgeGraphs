"""Numbers for REPORT.md that the lab modules do not print themselves (not part of the graded code).

    python -m tools.report_stats graph      # Part 5: node/edge counts per type and layer, triple rejection rates
    python -m tools.report_stats bench      # Part 7: bootstrap CIs, recall vs accuracy, break-even, failures

`graph` re-runs extraction validation on the cached LLM replies (cache hits only, no new calls).
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict

from kb import config


def graph_stats() -> None:
    from kb import graph_build as gb
    from kb import llm
    from kb.crawl import load_pages

    g = gb.load()
    print("nodes", g.number_of_nodes(), "edges", g.number_of_edges())
    print("node types:", dict(Counter(d.get("type") for _, d in g.nodes(data=True)).most_common()))
    by_layer = defaultdict(Counter)
    for *_, d in g.edges(data=True):
        by_layer[d.get("layer")][d["relation"]] += 1
    for layer, c in by_layer.items():
        print(f"layer {layer}: {sum(c.values())} edges", dict(c.most_common()))

    # rejection rates: replay the cached extraction replies through the validator
    total: Counter = Counter()
    for page in load_pages():
        prompt = f"Page: {page['title']} [{page['slug']}]\n\n{page['markdown'][:8000]}"
        raw = llm.chat(prompt, system=gb.EXTRACT_SYSTEM, tier="strong", max_tokens=2500)
        _, stats = gb.validate_triples(llm.parse_json(raw, default=[]), page)
        total.update(stats)
    u = llm.reset_usage()
    print("triples:", dict(total), f"(LLM calls {u.calls}, cached {u.cached_calls})")
    raw_n = max(1, total["raw"])
    for k in ("bad_relation", "bad_evidence", "malformed", "kept"):
        print(f"  {k}: {total[k]} = {100 * total[k] / raw_n:.1f}%")
    llm_edges = [(u_, v, d) for u_, v, d in g.edges(data=True) if d.get("layer") == "llm"]
    print("llm edges by relation:", dict(Counter(d["relation"] for *_, d in llm_edges).most_common()))
    rng = random.Random(17)
    print("\nsample of 25 llm triples (for picking useful / wrong ones):")
    for u_, v, d in rng.sample(llm_edges, min(25, len(llm_edges))):
        print(f"  {g.nodes[u_].get('label')} -[{d['relation']}]-> {g.nodes[v].get('label')}  [{d['source']}] \"{d['evidence']}\"")


def _rows() -> dict:
    rows = [json.loads(line) for line in (config.OUT / "bench_results.jsonl").read_text(encoding="utf-8").splitlines()]
    return {(r["system"], r["id"]): r for r in rows}


def bench_stats() -> None:
    latest = _rows()
    systems = [s for s in ["closed_book", "flat", "agentic", "wiki", "graph", "hybrid"]
               if any(k[0] == s for k in latest)]
    ids = sorted({k[1] for k in latest})
    score = {s: {i: latest[(s, i)]["score"] for i in ids if (s, i) in latest} for s in systems}

    print("== bootstrap 95% CI of accuracy difference (1000 resamples of the 25 questions)")
    rng = random.Random(0)
    pairs = [(a, b) for a in systems for b in systems if a < b]
    for a, b in pairs:
        common = [i for i in ids if i in score[a] and i in score[b]]
        diffs = []
        for _ in range(1000):
            sample = [rng.choice(common) for _ in common]
            diffs.append(sum(score[a][i] - score[b][i] for i in sample) / len(sample))
        diffs.sort()
        obs = sum(score[a][i] - score[b][i] for i in common) / len(common)
        lo, hi = diffs[24], diffs[974]
        flag = "" if lo <= 0 <= hi else "  <- excludes 0"
        print(f"  {a:11s} - {b:11s}: {100 * obs:+6.1f} pp  CI [{100 * lo:+6.1f}, {100 * hi:+6.1f}]{flag}")

    print("\n== group multi_hop + cross_component + conflict")
    types = {i: next(latest[k]["type"] for k in latest if k[1] == i) for i in ids}
    group = [i for i in ids if types[i] in ("multi_hop", "cross_component", "conflict")]
    for s in systems:
        print(f"  {s:11s} {100 * sum(score[s][i] for i in group) / len(group):5.1f}%  (n={len(group)})")

    print("\n== recall vs accuracy (answerable questions)")
    for s in systems:
        rs = [latest[(s, i)] for i in ids if (s, i) in latest and latest[(s, i)]["recall"] is not None]
        full = [r for r in rs if r["recall"] == 1.0]
        part = [r for r in rs if r["recall"] < 1.0]
        hi_wrong = [r["id"] for r in full if r["score"] < 1]
        print(f"  {s:11s} recall=1: n={len(full)} acc={_pct(full)} | recall<1: n={len(part)} acc={_pct(part)}"
              f" | recall=1 but score<1: {hi_wrong}")

    print("\n== per-question cost and break-even vs flat")
    per_q = {s: sum(latest[(s, i)]["cost_usd"] for i in ids if (s, i) in latest) / len(ids) for s in systems}
    tok = {s: sum(latest[(s, i)]["input_tokens"] + latest[(s, i)]["output_tokens"] for i in ids if (s, i) in latest) / len(ids)
           for s in systems}
    costs = json.loads((config.OUT / "index_costs.json").read_text(encoding="utf-8"))
    for s in systems:
        print(f"  {s:11s} cost/q ${per_q[s]:.5f}  tokens/q {tok[s]:.0f}")
    for index, s in (("wiki", "wiki"), ("graph", "graph"), ("graph", "hybrid")):
        c = costs.get(index, {})
        saving = per_q["flat"] - per_q[s]
        be = (c.get("cost_usd", 0) / saving) if saving > 0 else None
        print(f"  {s}: index ${c.get('cost_usd')} ({c.get('calls')} calls, {c.get('input_tokens')}/{c.get('output_tokens')} tok); "
              f"saving vs flat per q ${saving:.5f} -> break-even "
              + (f"{be:.0f} questions" if be else "never (costs more per question than flat)"))

    print("\n== answers for a manual judge check")
    for s, i in (("flat", "q11"), ("graph", "q09"), ("agentic", "q18"), ("wiki", "q07"), ("hybrid", "q13")):
        r = latest.get((s, i))
        if r:
            print(f"--- {s} {i} score={r['score']} reason={r['reason']}\n{r['answer']}\n")


def _pct(rs) -> str:
    return f"{100 * sum(r['score'] for r in rs) / len(rs):.0f}%" if rs else "-"


if __name__ == "__main__":
    {"graph": graph_stats, "bench": bench_stats}[sys.argv[1] if len(sys.argv) > 1 else "bench"]()
