"""Pure tournament logic. Input and output are JSON-serializable for exact replay."""
import hashlib
import itertools
import json
import re
import unicodedata

from ledger import fields, require

INITIAL, K = 1200, 32
OPERATORS = {"ground", "repair", "simplify", "combine", "diverge"}
RUBRIC = ("评估哪项最值得下一次验证。优先区分竞争解释、可证伪、强对照、"
          "规避混杂和可执行性，兼顾科学依据、增量价值和成本。"
          "不要预测谁会显著。缺乏区分依据可平局。每场给出具体取舍及首要风险。")


def tag(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()[:20]


def norm(text):
    return "".join(unicodedata.normalize("NFKC", text).casefold().split())


def candidates(pool, old, tested, team):
    fields(pool, "synthesis")
    new, carry = pool["candidates"], pool.get("carry", [])
    require(isinstance(new, list) and new and isinstance(carry, list), "Provide new candidates and optional carry list")
    require(len(carry) == len(set(carry)) and set(carry) <= old.keys(), "Unknown or duplicate carry")
    active = {cid: old[cid] for cid in carry}
    ids = {norm(cid) for cid in old}
    tests = {(norm(c["prediction"]), norm(c["test"])) for c in old.values()}
    linked = False
    for item in new:
        fields(item, "id author family claim prediction falsifier test")
        cid = item["id"]
        require(re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,39}", cid) and norm(cid) not in ids,
                "Invalid or recycled candidate ID: " + cid)
        ids.add(norm(cid))
        key = norm(item["prediction"]), norm(item["test"])
        require(key not in tests, "Repeated prediction and test; reuse via carry")
        tests.add(key)
        parents = item.get("parents", [])
        require(isinstance(parents, list) and len(parents) == len(set(parents))
                and set(parents) <= old.keys(), "Unknown or duplicate parent")
        if parents:
            fields(item, "operator change")
            op = item["operator"]
            require(op in OPERATORS, "Unknown evolution operator")
            require(len(parents) >= 2 if op == "combine" else len(parents) == 1,
                    "combine needs distinct parents, other operators take one")
            require(all(norm(old[p]["prediction"]) != key[0] for p in parents),
                    "A child must make a distinguishable prediction")
            linked |= tested in parents
        else:
            require("operator" not in item, "Evolution needs parents")
        active[cid] = item
    if tested and not linked:
        fields(pool, "pivot")
    require(len(active) >= 2, "A comparison needs distinct hypotheses")

    return active


def packets(config, active):
    # Pseudonyms are local to a match. A second reviewer sees mirrored positions.
    pairs = list(itertools.combinations(sorted(active), 2))
    pairs.sort(key=lambda p: tag([config["round"], p]))
    schedule = {}
    for i, (a, b) in enumerate(pairs, 1):
        if int(tag([a, b, config["round"]]), 16) % 2:
            a, b = b, a
        schedule[f"M{i}"] = [a, b]
    panels = {}
    count = 1 if config["team"] == "solo" else 2 * config.get("review_pairs", 1)
    for index in range(count):
        slot = f"J{index+1}"
        matches = {}
        for mid, pair in schedule.items():
            order = pair if index % 2 == 0 else pair[::-1]
            matches[mid] = {side: {k: active[cid][k] for k in ("claim", "prediction", "falsifier", "test")}
                            for side, cid in zip(("left", "right"), order)}
        body = dict(slot=slot, question=config["question"], brief=config["brief"], rubric=RUBRIC,
                    matches=matches, format="Return JSON {slot,ticket,reviewer,votes:{M1:{pick,reason},...}}. "
                    "Use your task name as reviewer. pick = left | right | tie.")
        panels[slot] = dict(body, ticket=tag([config["round"], config["base"], body]))
    return schedule, panels


def check_vote(ballot, panels, active, prior):
    fields(ballot, "slot reviewer ticket")
    slot, who = ballot["slot"], norm(ballot["reviewer"])
    require(slot in panels and slot not in prior, "Unknown or repeated review slot")
    require(ballot["ticket"] == panels[slot]["ticket"], "Ballot from a different packet")
    if len(panels) > 1:
        require(who not in {norm(c["author"]) for c in active.values()}, "Self-review")
        require(who not in {norm(b["reviewer"]) for b in prior.values()}, "Repeated reviewer")
    votes = ballot["votes"]
    require(isinstance(votes, dict) and votes.keys() == panels[slot]["matches"].keys(),
            "Vote once on every match in this packet")
    for vote in votes.values():
        fields(vote, "pick reason")
        require(vote["pick"] in ("left", "right", "tie"), "Invalid pick")


def elo(ids, games):
    ratings = dict.fromkeys(ids, float(INITIAL))
    log = []
    for mid, a, b, score, choices in games:
        expected = 1 / (1 + 10 ** ((ratings[b] - ratings[a]) / 400))
        delta = K * (score - expected)
        before = [round(ratings[x], 6) for x in (a, b)]
        ratings[a] += delta
        ratings[b] -= delta
        log.append(dict(match=mid, pair=[a, b], votes_for_first=choices, score=score,
                        before=before, after=[round(ratings[x], 6) for x in (a, b)]))
    table = sorted(ratings, key=lambda cid: (-round(ratings[cid], 6), cid))
    return {cid: round(ratings[cid], 6) for cid in table}, log


def rank(active, schedule, panels, ballots):
    require(ballots.keys() == panels.keys(), "Waiting for complete ballots")
    prior = {}
    for slot in panels:
        require(ballots[slot]["slot"] == slot, "Mismatched ballot slot")
        check_vote(ballots[slot], panels, active, prior)
        prior[slot] = ballots[slot]
    games, disagreements = [], []
    for mid, (a, b) in schedule.items():
        choices = {}
        for slot in panels:
            choice = ballots[slot]["votes"][mid]["pick"]
            left = {"left": 1, "right": 0, "tie": 0.5}[choice]
            choices[slot] = left if int(slot[1:]) % 2 else 1 - left
        if len(set(choices.values())) > 1:
            disagreements.append(mid)
        games.append((mid, a, b, sum(choices.values()) / len(choices), choices))
    scores, log = elo(active, games)
    reverse, _ = elo(active, reversed(games))

    def leaders(table):
        return sorted(k for k, v in table.items() if v == max(table.values()))

    return dict(initial=INITIAL, K=K, elo=scores, leaders=leaders(scores),
                reverse_elo=reverse, order_sensitive=leaders(scores) != leaders(reverse),
                disagreements=disagreements, matches=log)

