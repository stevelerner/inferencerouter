import contextlib, io, os, shutil, tempfile, unittest
from pathlib import Path
from unittest import mock

import agent
import run

ALL = sorted(p.name for p in run.TASKS.iterdir() if p.is_dir())


class Tasks(unittest.TestCase):
    def test_base_fails_gold_passes_held_out_tests(self):
        for tid in ALL:
            with self.subTest(tid), tempfile.TemporaryDirectory() as tmp:
                task, repo = run.load(tid), Path(tmp) / "repo"
                run.make_repo(task, repo)
                self.assertEqual(run.grade(task, repo), 0)
                shutil.copytree(task["dir"] / "gold", repo, dirs_exist_ok=True)
                self.assertEqual(run.grade(task, repo), 2)

    def test_full_test_fails_on_base_and_passes_gold(self):
        for tid in [t for t in ALL if not run.load(t).get("easy")]:
            with self.subTest(tid), tempfile.TemporaryDirectory() as tmp:
                task, repo = run.load(tid), Path(tmp) / "repo"
                run.make_repo(task, repo, full=True)
                name = run.visible_test(task) + ".py"
                self.assertEqual((repo / name).read_text(), (task["dir"] / "full_test.py").read_text())
                self.assertEqual(run.grade(task, repo), 0)
                shutil.copytree(task["dir"] / "gold", repo, dirs_exist_ok=True)
                self.assertEqual(run.grade(task, repo), 2)

    def test_false_pass_and_out_of_scope(self):
        task = run.load("logic-merge")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            run.make_repo(task, repo)
            gold = (task["dir"] / "gold" / "merge.py").read_text()
            (repo / "merge.py").write_text(gold.replace("<= gap", "<= 0"))
            self.assertEqual(run.grade(task, repo), 1)
            (repo / "merge.py").write_text(gold)
            (repo / "schedule.py").write_text("")
            self.assertEqual(run.grade(task, repo), 0)

    def test_each_arm_changes_one_thing(self):
        task = run.load("new-duration")
        base = run.task_file(task, "baseline")
        self.assertNotIn("## Shape", base)
        self.assertNotIn(task["pattern"], base)
        self.assertEqual(run.task_file(task, "agent"), base)
        self.assertEqual(run.task_file(task, "think"), base)
        self.assertIn("## Shape", run.task_file(task, "shape"))
        self.assertNotIn(task["pattern"], run.task_file(task, "shape"))
        self.assertIn(task["pattern"], run.task_file(task, "pattern"))
        self.assertNotIn("## Shape", run.task_file(task, "pattern"))
        for arm in ("agent-think", "best-of-3", "full-test"):
            self.assertEqual(run.task_file(task, arm), base)
        self.assertEqual(run.ARMS["agent-think"], {**run.ARMS["agent"], **run.ARMS["think"]})
        self.assertEqual(run.task_file(task, "think-full"), base)
        self.assertEqual(run.ARMS["think-full"], {**run.ARMS["think"], **run.ARMS["full-test"]})


class BestOf(unittest.TestCase):
    def attempts(self, scores):
        script = iter({"score": s, "seconds": 2, "tokens": 10, "rounds": 1} for s in scores)
        return run.best_of(3, lambda i: next(script))

    def test_stops_at_first_visible_pass_and_adds_up_cost(self):
        row = self.attempts([0, 1, 2])      # 1 passes the visible check; held-out results must not steer the choice
        self.assertEqual((row["score"], row["attempts"], row["seconds"], row["tokens"]), (1, 2, 4, 20))

    def test_all_fail(self):
        row = self.attempts([0, 0, 0])
        self.assertEqual((row["score"], row["attempts"], row["seconds"], row["tokens"]), (0, 3, 6, 30))


class RunOnce(unittest.TestCase):
    def test_records_and_prints_a_row(self):
        result = {"score": 2, "seconds": 3.5, "tokens": 7, "rounds": 1, "diff_lines": 4}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(run, "attempt_once", return_value=result), \
                mock.patch.dict(os.environ, {"LOCAL_MODEL": "m"}), contextlib.redirect_stdout(io.StringIO()) as out:
            results = Path(tmp) / "r.jsonl"
            run.run_once(run.load("money"), "best-of-3", 1, results)
            row = run.read_rows(results)[0]
        self.assertEqual((row["task"], row["arm"], row["score"], row["attempts"]), ("money", "best-of-3", 2, 1))
        self.assertIn("score=2 3.5s tokens=7", out.getvalue())


def reply(name=None, **arguments):
    calls = [{"function": {"name": name, "arguments": arguments}}] if name else []
    return {"message": {"role": "assistant", "content": "", "tool_calls": calls}, "eval_count": 1}


class Agent(unittest.TestCase):
    def test_writes_allowed_files_only_then_passes(self):
        task = run.load("logic-merge")
        with tempfile.TemporaryDirectory() as tmp:
            repo, spec = Path(tmp) / "repo", Path(tmp) / "t.md"
            run.make_repo(task, repo)
            spec.write_text(run.task_file(task, "agent"))
            gold = (task["dir"] / "gold" / "merge.py").read_text()
            script = iter([reply("write_file", path="test_merge.py", content=""),
                           reply("write_file", path="../out.py", content=""),
                           reply(),
                           reply("write_file", path="merge.py", content=gold),
                           reply()])
            seen = []

            def send(messages):
                seen[:] = messages
                return next(script)

            result = agent.run(agent.imp.parse_task(spec), repo, send)
            self.assertTrue(result["passed"])
            self.assertEqual(result["rounds"], 5)
            self.assertEqual(sum(m.get("content", "").startswith("error:") for m in seen), 2)
            self.assertFalse((Path(tmp) / "out.py").exists())
            self.assertEqual(run.grade(task, repo), 2)


if __name__ == "__main__":
    unittest.main()
