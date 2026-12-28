"""Run a study round using the host's agent tools and a local, replayable tournament."""
import argparse
import json
from pathlib import Path

from ledger import append, create, digest, fields, history, last_event, read, require
from study_review import handoff, mermaid, proximity, relations, review
from tournament import candidates, check_vote, packets, rank, tag


def directory(root, number):
    return root / "arena" / f"{number:06d}"


def dispatch(config, prior, result, blocked=None):
    common = dict(question=config["question"], brief=config["brief"])
    if blocked:
        common["blocked"] = dict(selected=blocked, reason=result["limitations"], next=result["next"])
        goals = ("核对阻塞能否解除，原检验能否按原方案恢复。", "检查有没有能区分原解释的其他证据来源。")
    elif prior:
        # Only aggregate exploration feedback goes to builders. Never recycle confirmation data.
        common["feedback"] = {key: result[key] for key in ("decision", "evidence", "limitations", "next")}
        common["tested"] = prior["selected"]
        common["parents"] = prior["candidates"]
        common["priority_only"] = prior["elo"]
        goals = ("检查上轮观察改变了哪些判断，找出仍然成立的替代解释或测量问题。",
                 "从竞争解释出发，组合不同亲本或提出能区分混杂的新预测，保留强对照。")
    else:
        goals = ("根据已有证据提出简洁可检验的解释和可执行检验。",
                 "提出强替代或混杂解释，设计可以推翻首选解释的检验。")
    goals = config.get("directions", goals)
    return dict(common=common, prompts={f"P{i}": g for i, g in enumerate(goals, 1)},
                schema="Return JSON id, author (task name), family, claim, prediction, falsifier, test. "
                       "Children also need parents (IDs), operator (ground/repair/simplify/combine/diverge), "
                       "change (which observation motivates the new discriminating prediction).")


def aligned(folder, config, old, previous):
    obj = read(folder / "pool.json")
    require(obj["config"] == tag(config), "Changed round since preparation")
    active = candidates(obj["pool"], old, previous, config["team"])
    relations(obj["pool"], {**old, **active})
    schedule, panels = packets(config, active)
    return active, schedule, panels


def collect(folder, active, panels, publish=False):
    ballots = {}
    for slot, packet in panels.items():
        path = folder / f"{slot}.json"
        if publish and not path.exists():
            create(path, packet)
        require(read(path) == packet, "Changed review packet")
        path = folder / f"{slot}-vote.json"
        if path.exists():
            vote = read(path)
            require(vote["slot"] == slot, "Wrong slot")
            check_vote(vote, panels, active, ballots)
            ballots[slot] = vote
    return ballots


def replay(root, records):
    old, prior, latest, count = {}, None, None, 0
    for i, plan in enumerate(records[::2], 1):
        if "arena" not in plan:
            prior = None
            continue
        folder = directory(root, i)
        config = read(folder / "round.json")
        base = digest(root / "ledger" / f"{2*i-2:06d}-finish.json") if i > 1 else None
        require(config["base"] == base and config["round"] == i, "Round disconnected from ledger")
        active, schedule, panels = aligned(folder, config, old, prior and prior["selected"])
        ballots = collect(folder, active, panels)
        result = rank(active, schedule, panels, ballots)
        require(result == read(folder / "rank.json"), "Ranking replay mismatch")
        selection = plan["arena"]["selected"]
        c = active[selection]
        require((plan["question"], plan["hypothesis"], plan["prediction"], plan["falsifier"],
                 plan["test"]) == (config["question"], c["claim"], c["prediction"], c["falsifier"],
                                   c["test"]), "Selection does not match plan")
        old.update(active)
        latest = dict(selected=selection, candidates=active, elo=result["elo"])
        completed = len(records) >= 2*i and records[2*i-1]["decision"] != "blocked"
        prior = latest if plan["mode"] == "exploration" and completed else None
        count += 1
    return old, prior, latest, count


def hypothesis_nodes(old):
    return {key: dict(family=h["family"], claim=h["claim"], parents=h.get("parents", []),
                       test=h["test"], prediction=h["prediction"], falsifier=h["falsifier"],
                       operator=h.get("operator", "origin"), change=h.get("change"),
                       appearances=[], tests=[], empirical_rounds=[]) for key, h in old.items()}


def lineage(root, records, old):
    """Preserve untested branches and all decisions rather than a single best result."""
    nodes = hypothesis_nodes(old)
    for i, plan in enumerate(records[::2], 1):
        if "arena" not in plan:
            continue
        scores = read(directory(root, i) / "rank.json")["elo"]
        for cid, score in scores.items():
            nodes[cid]["appearances"].append(dict(round=i, elo=score))
        result = records[2*i-1] if len(records) >= 2*i else {}
        node = nodes[plan["arena"]["selected"]]
        if plan["mode"] == "exploration" and result.get("decision") in (
                "supported", "contradicted", "inconclusive"):
            node["empirical_rounds"].append(i)
        node["tests"].append(dict(
            round=i, mode=plan["mode"], split=plan["split"],
            decision=result.get("decision", "pending"), evidence=result.get("evidence")))
    return nodes


def study_view(root, records, old, prior, head, action, notes):
    nodes = lineage(root, records, old)
    if action == "meta-review":
        return review(root, records, nodes, notes)
    # Include prepared hypotheses before a vote without disclosing any partial ballots.
    number = len(records) // 2 + 1
    folder = directory(root, number)
    links = review(root, records, nodes)["relations"]
    if (folder / "round.json").exists():
        config = read(folder / "round.json")
        if len(records) % 2:
            require("arena" in records[-1], "Unexpected active round")
        else:
            require(config["base"] == head and config["round"] == number, "Stale round")
        links.extend(relations(config, nodes))
        if (folder / "pool.json").exists():
            saved = read(folder / "pool.json")
            require(saved["config"] == tag(config), "Changed round since preparation")
            pool = saved["pool"]
            if not len(records) % 2:
                active = candidates(pool, old, prior and prior["selected"], config["team"])
                nodes.update(hypothesis_nodes({k: h for k, h in active.items() if k not in old}))
            links.extend(relations(pool, nodes))
    if notes is not None:
        links.extend(relations(notes, nodes))
    return proximity(nodes, links)


def execute(root, action, data=None):
    # All mutations are single-writer. Host workers only return proposals or ballots.
    records, head = history(root)
    old, prior, latest, count = replay(root, records)
    if action == "lineage":
        return lineage(root, records, old)
    if action in ("proximity", "meta-review"):
        return study_view(root, records, old, prior, head, action, data)
    number = len(records) // 2 + 1
    folder = directory(root, number)
    start = folder / "round.json"
    status = dict(events=len(records), tournaments=count, round=number, head=head)
    if latest:
        status["last_tournament"] = dict(selected=latest["selected"], elo=latest["elo"])
    if len(records) % 2:
        status.update(next="finish", plan=last_event(records),
                      via="arena.py" if "arena" in records[-1] else "ledger.py")
        if action in ("status", "verify"):
            return status
        require(action == "finish" and "arena" in records[-1], "Finish outstanding plan using its original workflow")
        fields(data, "decision evidence limitations next")
        require(data["decision"] == "blocked" or len(set(data.get("files", []))) >= 2,
                "Attach code and separate result files")
        chosen = records[-1]["arena"]["selected"]
        require(data.get("selected") == chosen, "Result must identify selected candidate")
        return append(root, records, head, "finish", data)
    if records:
        status["last_result"] = last_event(records)
    if action == "begin":
        fields(data, "question brief team")
        require(data["team"] in ("parallel", "serial", "solo"), "Invalid team")
        require(not start.exists(), "Round exists; use status")
        if records and "arena" in records[-2]:
            require(data["question"] == records[-2]["question"], "Use a fresh study for another question")
        config = dict(round=number, base=head, question=data["question"], brief=data["brief"], team=data["team"])
        if "directions" in data:
            directions = data["directions"]
            require(isinstance(directions, list) and directions and
                    all(isinstance(d, str) and d.strip() for d in directions), "Invalid directions")
            config["directions"] = directions
        if "review_pairs" in data:
            pairs = data["review_pairs"]
            require(type(pairs) is int and pairs > 0 and config["team"] != "solo",
                    "review_pairs is a positive integer for a multi-agent panel")
            config["review_pairs"] = pairs
        blocked = None
        if (records and "arena" in records[-2] and records[-2]["mode"] == "exploration"
                and records[-1]["decision"] == "blocked"):
            blocked = records[-2]["arena"]["selected"]
        config["tasks"] = dispatch(config, prior, last_event(records) if records else None, blocked)
        nodes = lineage(root, records, old)
        summary = review(root, records, nodes, data, config["question"])
        for key in ("relations", "insights"):
            if data.get(key):
                config[key] = data[key]
        if summary["rounds"] or nodes:
            graph = proximity(nodes, summary["relations"])
            config["tasks"]["common"].update(handoff(summary, graph))
        create(start, config)
        return config
    if not start.exists():
        require(action in ("status", "verify"), "Run begin first")
        return dict(status, next="review" if records else "begin", available="begin")
    config = read(start)
    require(config["base"] == head and config["round"] == number, "Stale round")
    status["team"] = config["team"]
    poolfile = folder / "pool.json"
    if action == "prepare":
        proposed = candidates(data, old, prior and prior["selected"], config["team"])
        relations(data, {**old, **proposed})
        create(poolfile, dict(config=tag(config), pool=data))
    if not poolfile.exists():
        require(action in ("status", "verify"), "Run prepare first")
        return dict(status, next="prepare", tasks=config["tasks"])
    active, schedule, panels = aligned(folder, config, old, prior and prior["selected"])
    if action in ("status", "verify") and any(not (folder / f"{s}.json").is_file() for s in panels):
        return dict(status, next="packets")
    ballots = collect(folder, active, panels, publish=action in ("prepare", "packets"))
    if action in ("prepare", "packets"):
        return dict(packets=[str(folder / f"{slot}.json") for slot in panels if slot not in ballots])
    if action == "vote":
        check_vote(data, panels, active, ballots)
        create(folder / (data["slot"] + "-vote.json"), data)
        ballots[data["slot"]] = data
    missing = sorted(panels.keys() - ballots.keys())
    if missing:
        require(action in ("vote", "status", "verify"), "Pending votes: " + str(missing))
        return dict(status, next="vote", missing=missing)
    result = rank(active, schedule, panels, ballots)
    rankfile = folder / "rank.json"
    if action == "rank" and not rankfile.exists():
        create(rankfile, result)
    if not rankfile.exists():
        require(action in ("vote", "status", "verify"), "Run rank before plan")
        return dict(status, next="rank")
    require(read(rankfile) == result, "Ranking replay mismatch")
    if action == "rank":
        return result
    if action in ("verify", "status"):
        return dict(status, next="plan", ranking=result)
    require(action == "plan", "Expected plan")
    fields(data, "selected reason rules")
    require(data.get("mode") in ("exploration", "simulation"),
            "Use ledger.py for separate confirmation without tournament feedback")
    require(all((p["mode"] == "simulation") == (data["mode"] == "simulation")
                for p in records[::2]), "Keep simulations in a separate study")
    require(isinstance(data.get("files"), list) and data["files"], "Freeze study code or protocol")
    key = data["selected"]
    require(key in active, "Unknown selection")
    item = active[key]
    files = [start, poolfile, rankfile]
    for slot in panels:
        files.extend([folder / f"{slot}.json", folder / f"{slot}-vote.json"])
    plan = dict(data, arena=dict(selected=key, team=config["team"], round=number),
                question=config["question"], hypothesis=item["claim"], prediction=item["prediction"],
                falsifier=item["falsifier"], test=item["test"],
                files=data["files"] + [p.relative_to(root).as_posix() for p in files])
    return append(root, records, head, "plan", plan)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("action", choices="begin prepare packets vote rank plan finish status verify lineage proximity meta-review".split())
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--mermaid", action="store_true", help="Render proximity as Mermaid source")
    args = parser.parse_args()
    needs_file = args.action in ("begin", "prepare", "vote", "plan", "finish")
    require(args.action in ("proximity", "meta-review") or bool(args.file) == needs_file,
            "Pass JSON for begin, prepare, vote, plan, finish; optional for proximity and meta-review")
    require(not args.mermaid or args.action == "proximity", "Use --mermaid with proximity")
    result = execute(args.directory.resolve(), args.action, read(args.file) if args.file else None)
    print(mermaid(result) if args.mermaid else json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError) as exc:
        raise SystemExit(str(exc))

