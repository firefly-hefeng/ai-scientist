"""Rebuild advisory views from verified records. No model, network or ranking side effects."""
import math
import re
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations

from ledger import fields, read, require


def terms(text):
    # Keep word and numeric boundaries. Chinese character pairs need no segmenter.
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"([\u3400-\u9fff]+)", r" \1 ", text)
    tokens = set()
    for token in re.findall(r"[\u3400-\u9fff]+|[^\W\d_]+|\d+(?:\.\d+)?|[<>≤≥≠=]+", text):
        if len(token) > 1 and "\u3400" <= token[0] <= "\u9fff":
            tokens.update(token[i:i+2] for i in range(len(token)-1))
        else:
            tokens.add(token)
    return tokens


def similarities(nodes, field):
    """Binary IDF cosine, accumulated only for pairs sharing terms in this field."""
    index = defaultdict(list)
    for cid in sorted(nodes):
        for word in terms(nodes[cid][field]):
            index[word].append(cid)
    norm, dots = Counter(), Counter()
    for word in sorted(index):
        ids = index[word]
        square = (1 + math.log((len(nodes)+1)/(len(ids)+1))) ** 2
        for cid in ids:
            norm[cid] += square
        for pair in combinations(ids, 2):
            dots[pair] += square
    return {pair: round(dot / math.sqrt(norm[pair[0]] * norm[pair[1]]), 6)
            for pair, dot in dots.items()}


def relations(data, nodes):
    require(isinstance(data, dict), "Expected a relations object")
    items = data.get("relations", [])
    require(isinstance(items, list), "relations must be a list")
    for note in items:
        fields(note, "a b kind reason")
        a, b = note["a"], note["b"]
        require(a != b and a in nodes and b in nodes, "Expected two distinct known hypotheses")
    return items


def proximity(nodes, notes):
    """Keep lexical, ancestry and scientist-supplied relations separate, even if they conflict."""
    dimensions = {k: similarities(nodes, k) for k in ("claim", "prediction", "test")}
    parents = {(p, cid) for cid, h in nodes.items() for p in h["parents"]}
    pairs = {tuple(sorted(p)) for p in parents}
    pairs.update(tuple(sorted((n["a"], n["b"]))) for n in notes)
    for values in dimensions.values():
        pairs.update(values)
    edges, nearest, best = [], defaultdict(list), Counter()
    for a, b in sorted(pairs):
        scores = {k: v.get((a, b), 0) for k, v in dimensions.items()}
        score = round(sum(scores.values()) / len(scores), 6)
        edges.append(dict(pair=[a, b], lexical=score, fields=scores))
        if score > 0:
            for x, y in ((a, b), (b, a)):
                if score > best[x]:
                    nearest[x] = []
                    best[x] = score
                if score == best[x]:
                    nearest[x].append(y)
    return dict(method="lexical-idf-v1", nodes=nodes, edges=edges, relations=notes,
                neighbors={k: nearest[k] for k in sorted(nodes)},
                no_overlap=[k for k in sorted(nodes) if not nearest[k]])


def mermaid(graph):
    # Do not expose free-form notes or allow study text to introduce Mermaid directives.
    ids = {cid: "H"+str(i) for i, cid in enumerate(sorted(graph["nodes"]))}
    lines = ["flowchart LR"]
    for cid, key in ids.items():
        node = graph["nodes"][cid]
        state = "实测 " + ",".join(map(str, node["empirical_rounds"])) if node["empirical_rounds"] else "未实测"
        family = re.sub(r"[^\w ]", "", node.get("family", "")).strip()
        label = " · ".join(filter(None, [cid, family, state]))
        lines.append(f'  {key}["{label}"]')
    for edge in graph["edges"]:
        a, b = edge["pair"]
        if edge["lexical"]:
            lines.append(f'  {ids[a]} ---|{edge["lexical"]:.3f}| {ids[b]}')
    for cid, key in ids.items():
        for parent in graph["nodes"][cid]["parents"]:
            lines.append(f'  {ids[parent]} -->|派生| {key}')
    for i, note in enumerate(graph["relations"], 1):
        kind = re.sub(r"[^\w ]", "", note["kind"]).strip()
        lines.append(f'  {ids[note["a"]]} ---|评议 {i} {kind}| {ids[note["b"]]}')
    return "\n".join(lines)


def critique(folder, ranking):
    """Orient mirrored votes to IDs before exposing rationales to the coordinator."""
    matches = []
    ballots = {}
    for match in ranking["matches"]:
        mid = match["match"]
        a, b = match["pair"]
        votes = []
        for slot, score in match["votes_for_first"].items():
            if slot not in ballots:
                ballots[slot] = read(folder / f"{slot}-vote.json")["votes"]
            votes.append(dict(order=[a, b] if int(slot[1:]) % 2 else [b, a],
                              preferred=a if score == 1 else b if score == 0 else None,
                              reason=ballots[slot][mid]["reason"]))
        matches.append(dict(match=mid, pair=[a, b], disagreement=mid in ranking["disagreements"],
                            votes=votes))
    return matches


def review(root, records, nodes, notes=None, question=None):
    """Derive cross-round evidence. Never feed confirmation or unfinished outcomes back."""
    rounds, insights, links = [], [], []
    exposure = {k: defaultdict(list) for k in ("source", "split")}
    outcomes = defaultdict(lambda: defaultdict(list))
    for i in range(1, len(records)//2+1):
        plan, result = records[2*i-2:2*i]
        if plan["mode"] == "confirmation" or (question and plan["question"] != question):
            continue
        observed = plan["mode"] == "exploration" and result["decision"] != "blocked"
        row = dict(round=i, question=plan["question"], mode=plan["mode"],
                   decision=result["decision"], empirical=observed,
                   prediction=plan["prediction"], metric=plan["metric"], comparator=plan["comparator"],
                   limitations=result["limitations"], next=result["next"])
        if observed:
            row["evidence"] = result["evidence"]
            for key in exposure:
                exposure[key][plan[key].strip().casefold()].append(i)
        if "arena" in plan:
            folder = root / "arena" / f"{i:06d}"
            config, pool = read(folder / "round.json"), read(folder / "pool.json")["pool"]
            ranking = read(folder / "rank.json")
            selected = plan["arena"]["selected"]
            row.update(selected=selected, leaders=ranking["leaders"], reason=plan["reason"],
                       synthesis=pool["synthesis"], order_sensitive=ranking["order_sensitive"],
                       debates=critique(folder, ranking))
            if observed:
                outcomes[selected][result["decision"]].append(i)
            for note in config.get("insights", []):
                insights.append(dict(note, recorded_in=i))
            for obj in (config, pool):
                links.extend(dict(n, recorded_in=i) for n in relations(obj, nodes))
        rounds.append(row)

    notes = {} if notes is None else notes
    require(isinstance(notes, dict), "Expected review notes")
    valid = {row["round"] for row in rounds}
    extra = notes.get("insights", [])
    require(isinstance(extra, list), "insights must be a list")
    for item in extra:
        fields(item, "finding next")
        refs = item.get("rounds")
        require(isinstance(refs, list) and refs and all(type(r) is int and r in valid for r in refs),
                "Cite completed, non-confirmation rounds")
        insights.append(item)
    links.extend(relations(notes, nodes))
    repeated = {k: [v for v in values.values() if len(v) > 1] for k, values in exposure.items()}
    conflicts = {cid: groups for cid, groups in outcomes.items()
                 if "supported" in groups and "contradicted" in groups}
    untested = sorted(cid for cid, h in nodes.items() if not h["empirical_rounds"])
    appearances = {cid: [a["round"] for a in nodes[cid]["appearances"] if a["round"] in valid]
                   for cid in untested}
    return dict(rounds=rounds, empirical_rounds=[r["round"] for r in rounds if r["empirical"]],
                untested=untested, recurring_untested={c: r for c, r in appearances.items() if len(r) > 1},
                repeated_exposure=repeated, conflicting_decisions=conflicts,
                disagreements=[dict(round=r["round"], match=m["match"], pair=m["pair"])
                               for r in rounds for m in r.get("debates", []) if m["disagreement"]],
                order_sensitive=[r["round"] for r in rounds if r.get("order_sensitive")],
                insights=insights, relations=links)


def handoff(summary, graph):
    """Avoid copying all prior votes and pair matrices into every new round."""
    compact = {k: v for k, v in summary.items() if k not in ("rounds", "relations")}
    compact["rounds"] = [{k: row[k] for k in ("round", "mode", "selected", "decision", "empirical",
                                               "evidence", "limitations", "next") if k in row}
                         for row in summary["rounds"]]
    guide = {key: graph[key] for key in ("neighbors", "no_overlap", "relations")}
    guide["claims"] = {cid: h["claim"] for cid, h in graph["nodes"].items()}
    return dict(meta_review=compact, proximity=guide)
