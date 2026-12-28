"""Isolated synthetic fixtures. No model calls or scientific evidence."""
import tempfile
import unittest
from pathlib import Path

from arena import execute
from ledger import append, history, last_event, read
from tournament import candidates, elo, packets, rank


def proposal(cid, **extra):
    return dict(id=cid, author="author" + cid, family="test", claim="claim " + cid,
                prediction="prediction " + cid, falsifier="refutation " + cid, test="test " + cid, **extra)


def ballot(packet, pick):
    return dict(slot=packet["slot"], ticket=packet["ticket"], reviewer="judge" + packet["slot"],
                votes={mid: dict(pick=pick, reason="fixture") for mid in packet["matches"]})


class ArenaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.config = dict(question="question", brief="brief", team="parallel")
        self.pool = dict(synthesis="fixture", candidates=[proposal("A"), proposal("B")])
        self.output = dict(selected="A", decision="inconclusive", evidence="small",
                           limitations="test", next="revise", files=["code.py", "output.txt"])
        self.plan = dict(selected="A", rules="rules", reason="reason", mode="exploration",
                         source="test", unit="tree", split="dev", metric="MAE", comparator="mean",
                         files=["code.py"])
        for name in self.output["files"]:
            (self.root/name).write_text("fixture")

    def run_cli(self, action, value=None):
        return execute(self.root, action, value)

    def prepare(self):
        self.run_cli("begin", self.config)
        return [read(Path(p)) for p in self.run_cli("prepare", self.pool)["packets"]]

    def selection(self):
        a, b = self.prepare()
        self.run_cli("vote", ballot(b, "right"))
        self.run_cli("vote", ballot(a, "left"))
        self.run_cli("rank")
        self.run_cli("plan", self.plan)

    def test_mirror_and_reversed_arrival(self):
        a, b = self.prepare()
        self.assertEqual(a["matches"]["M1"]["left"], b["matches"]["M1"]["right"])
        self.assertNotIn("author", str(a))
        self.assertNotIn("family", str(a))
        self.run_cli("vote", ballot(b, "right"))
        self.assertEqual(self.run_cli("status")["missing"], ["J1"])
        self.run_cli("vote", ballot(a, "left"))
        result = self.run_cli("rank")
        self.assertEqual(sorted(result["elo"].values()), [1184, 1216])
        self.assertEqual(result["disagreements"], [])
        self.assertEqual(result, self.run_cli("rank"))

    def test_opposing_votes_are_one_draw(self):
        for packet in self.prepare():
            self.run_cli("vote", ballot(packet, "left"))
        result = self.run_cli("rank")
        self.assertEqual(result["elo"], {"A": 1200, "B": 1200})
        self.assertEqual(result["disagreements"], ["M1"])

    def test_elo_unequal_ratings(self):
        scores, _ = elo("AB", [("1","A","B",1,{}), ("2","A","B",0.5,{})])
        self.assertAlmostEqual(scores["A"], 1216 + 32*(0.5-1/(1+10**(-32/400))), places=5)
        self.assertAlmostEqual(sum(scores.values()), 2400)

    def test_round_robin_and_replay(self):
        for n in range(2, 9):
            active = {x: proposal(x) for x in "ABCDEFGH"[:n]}
            config = dict(self.config, round=1, base=None)
            schedule, panels = packets(config, active)
            self.assertEqual(len({frozenset(v) for v in schedule.values()}), n*(n-1)//2)
            self.assertEqual((schedule,panels), packets(config, dict(reversed(list(active.items())))))
            ballots = {k: ballot(p, "tie") for k,p in panels.items()}
            self.assertEqual(rank(active,schedule,panels,ballots)["leaders"], sorted(active))

    def test_bad_votes(self):
        a, b = self.prepare()
        v = ballot(a, "tie")
        for invalid in (dict(v, ticket="stale"), dict(v, reviewer="authorA"), dict(v, votes={}),
                        ballot(a, "maybe")):
            with self.assertRaises(ValueError):
                self.run_cli("vote", invalid)
        self.run_cli("vote", v)
        for action, value in (("vote",v), ("vote",dict(ballot(b,"right"), reviewer=v["reviewer"])),
                              ("rank",None), ("plan",self.plan)):
            with self.assertRaises(ValueError):
                self.run_cli(action, value)

    def test_solo_is_explicit(self):
        self.config["team"] = "solo"
        (p,) = self.prepare()
        self.run_cli("vote", ballot(p, "tie"))
        self.assertEqual(self.run_cli("rank")["leaders"], ["A","B"])
        self.assertEqual(self.run_cli("status")["team"], "solo")

    def test_recovery_and_lineage(self):
        self.selection()
        self.assertEqual(self.run_cli("status")["next"], "finish")
        self.assertEqual(self.run_cli("lineage")["A"]["tests"][0]["decision"], "pending")
        with self.assertRaises(ValueError):
            self.run_cli("begin",self.config)
        with self.assertRaises(ValueError):
            self.run_cli("finish",dict(self.output,selected="B"))
        self.run_cli("finish",self.output)
        c = proposal("C", parents=["A","B"], operator="combine", change="new contrast")
        d = proposal("D", parents=["A"], operator="repair", change="new control")
        new = self.run_cli("begin", self.config)
        self.assertEqual(new["tasks"]["common"]["feedback"]["evidence"], "small")
        paths = self.run_cli("prepare", dict(self.pool,candidates=[c,d],carry=["B"]))["packets"]
        for p in paths:
            self.run_cli("vote", ballot(read(Path(p)), "tie"))
        self.assertEqual(self.run_cli("rank")["elo"],dict.fromkeys("BCD",1200))
        self.run_cli("plan", dict(self.plan,selected="C"))
        self.run_cli("finish", dict(self.output,selected="C",decision="blocked",files=[]))
        self.assertEqual(self.run_cli("verify")["tournaments"], 2)
        tree = self.run_cli("lineage")
        self.assertEqual(tree["C"]["parents"],["A","B"])
        self.assertEqual(tree["C"]["tests"][0]["decision"],"blocked")
        self.assertEqual(tree["B"]["tests"], [])

    def test_invalid_evolution(self):
        old = {c:proposal(c) for c in "AB"}
        child = proposal("C", parents=["A"], operator="repair", change="new")
        for bad in (dict(child,id="a"), dict(child,parents=["X"]), dict(child,parents=["B"]),
                    dict(child,operator="combine"),dict(child,parents=["A","A"]),
                    dict(child,prediction=old["A"]["prediction"])):
            with self.assertRaises(ValueError):
                candidates(dict(self.pool,candidates=[bad,proposal("D")]),old,"A","parallel")

    def test_changed_file(self):
        self.selection()
        path = self.root/"arena"/"000001"/"J1-vote.json"
        path.write_bytes(path.read_bytes()+b" ")
        with self.assertRaisesRegex(ValueError,"Changed artifact"):
            self.run_cli("verify")

    def test_adaptive_team(self):
        self.config.update(directions=["d"+str(i) for i in range(12)],review_pairs=3)
        self.pool.update(candidates=[proposal("H"+str(i)) for i in range(10)])
        packets = self.prepare()
        self.assertEqual(len(packets),6)
        config = read(self.root/"arena"/"000001"/"round.json")
        self.assertEqual(len(config["tasks"]["prompts"]),12)
        for i,p in enumerate(packets):
            self.run_cli("vote",ballot(p,"left" if i%2==0 else "right"))
        outcome = self.run_cli("rank")
        self.assertEqual(len(outcome["matches"]),45)
        self.assertFalse(outcome["disagreements"])
        self.assertAlmostEqual(sum(outcome["elo"].values()),12000,places=4)

    def test_reasoned_pivot(self):
        self.selection()
        self.run_cli("finish",self.output)
        self.assertEqual(self.run_cli("status")["next"],"review")
        self.run_cli("begin",self.config)
        pool = dict(self.pool,candidates=[proposal("C")],carry=["B"])
        with self.assertRaises(ValueError):
            self.run_cli("prepare",pool)
        self.run_cli("prepare",dict(pool,pivot="new information"))
        self.assertEqual(self.run_cli("status")["next"],"vote")

    def test_holdout_isolation(self):
        self.selection()
        self.run_cli("finish",self.output)
        records, head = history(self.root)
        plan = dict(self.plan,mode="confirmation",hypothesis="h",prediction="p",falsifier="f",
                    question="Q",independence="new cohort",split=" DEV ")
        with self.assertRaisesRegex(ValueError,"Split already"):
            append(self.root,records,head,"plan",plan)
        append(self.root,records,head,"plan",dict(plan,split="unseen"))
        self.assertEqual(self.run_cli("status")["plan"]["stage"], "pending")
        append(self.root,*history(self.root),"finish",dict(self.output,evidence="private outcome"))
        for action in ("status", "verify"):
            self.assertNotIn("private outcome",str(self.run_cli(action)))
        self.assertTrue(last_event(history(self.root)[0])["redacted"])
        self.assertNotIn("private outcome",str(self.run_cli("begin",self.config)["tasks"]))
        self.assertNotIn("private outcome",str(self.run_cli("status")))

    def test_blocked_is_not_evidence_and_original_pool_can_be_retried(self):
        self.selection()
        self.run_cli("finish", dict(self.output, decision="blocked", files=[],
                                    evidence="No observations", limitations="Access missing"))
        self.assertEqual(self.run_cli("lineage")["A"]["empirical_rounds"], [])
        common = self.run_cli("begin", self.config)["tasks"]["common"]
        self.assertEqual(common["blocked"]["selected"], "A")
        self.assertNotIn("tested", common)
        self.assertNotIn("feedback", common)
        files = self.run_cli("prepare", dict(self.pool, candidates=[], carry=["A","B"]))["packets"]
        for path in files:
            self.run_cli("vote", ballot(read(Path(path)), "tie"))
        self.run_cli("rank")
        self.run_cli("plan", self.plan)
        self.run_cli("finish", self.output)
        self.assertEqual(self.run_cli("lineage")["A"]["empirical_rounds"], [2])
        self.assertEqual(self.run_cli("verify")["tournaments"], 2)

    def test_simulated_support_is_not_an_observed_result(self):
        self.plan["mode"] = "simulation"
        self.selection()
        self.run_cli("finish", dict(self.output, decision="supported"))
        self.assertEqual(self.run_cli("status")["last_result"]["mode"], "simulation")
        self.assertEqual(self.run_cli("lineage")["A"]["empirical_rounds"], [])
        self.assertNotIn("tested", self.run_cli("begin", self.config)["tasks"]["common"])

    def test_legacy(self):
        plan = dict(self.plan,hypothesis="h",prediction="p",falsifier="f",question="Q")
        append(self.root,[],None,"plan",plan)
        self.assertEqual(self.run_cli("status")["via"],"ledger.py")
        append(self.root,*history(self.root),"finish",self.output)
        self.selection()
        self.assertEqual(self.run_cli("verify")["tournaments"],1)


if __name__ == "__main__":
    unittest.main()

