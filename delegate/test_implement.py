"""Tests for implement.py: reply parsing, allow-list, atomic edits, task parsing, and a full run against a fake Ollama.
Run: python3 -m unittest -v test_implement"""
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import implement

HERE = Path(__file__).parent


def git_repo(files):
    d = Path(tempfile.mkdtemp())
    for name, body in files.items():
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(body)
    for cmd in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"]):
        subprocess.run(["git", *cmd], cwd=d, check=True, capture_output=True)
    return d


class ApplyReply(unittest.TestCase):
    def test_file_block_creates_and_marks_scripts_executable(self):
        d = Path(tempfile.mkdtemp())
        changed, errors = implement.apply_reply("=== FILE: run.sh ===\n#!/bin/bash\necho hi\n=== END ===", d, ["run.sh"])
        self.assertEqual((changed, errors), (["run.sh"], []))
        self.assertTrue(os.access(d / "run.sh", os.X_OK))

    def test_edit_block_needs_exactly_one_match(self):
        d = git_repo({"a.py": "x = 1\nx = 1\n"})
        reply = "=== EDIT: a.py ===\n<<<<<<< SEARCH\nx = 1\n=======\nx = 2\n>>>>>>> REPLACE\n=== END ==="
        changed, errors = implement.apply_reply(reply, d, ["a.py"])
        self.assertEqual(changed, [])
        self.assertIn("matched 2 times", errors[0])
        self.assertEqual((d / "a.py").read_text(), "x = 1\nx = 1\n")          # untouched

    def test_edit_block_applies_all_or_nothing_per_file(self):
        d = git_repo({"a.py": "one\ntwo\n"})
        reply = ("=== EDIT: a.py ===\n<<<<<<< SEARCH\none\n=======\n1\n>>>>>>> REPLACE\n"
                 "<<<<<<< SEARCH\nmissing\n=======\n3\n>>>>>>> REPLACE\n=== END ===")
        changed, errors = implement.apply_reply(reply, d, ["a.py"])
        self.assertEqual(changed, [])
        self.assertEqual((d / "a.py").read_text(), "one\ntwo\n")

    def test_path_outside_allow_list_rejects_the_whole_reply(self):
        d = Path(tempfile.mkdtemp())
        reply = "=== FILE: ok.py ===\nx\n=== END ===\n=== FILE: evil.py ===\ny\n=== END ==="
        changed, errors = implement.apply_reply(reply, d, ["ok.py"])
        self.assertEqual(changed, [])
        self.assertIn("path not allowed: evil.py", errors)
        self.assertFalse((d / "ok.py").exists())

    def test_path_traversal_is_rejected(self):
        d = Path(tempfile.mkdtemp())
        changed, errors = implement.apply_reply("=== FILE: ../x.py ===\ny\n=== END ===", d, ["../x.py"])
        self.assertEqual(changed, [])
        self.assertTrue(errors)

    def test_reply_without_blocks_is_an_error(self):
        _, errors = implement.apply_reply("I think you should...", Path(tempfile.mkdtemp()), ["a.py"])
        self.assertIn("no === FILE/EDIT === blocks", errors[0])


class ParseTask(unittest.TestCase):
    def _task(self, text):
        p = Path(tempfile.mkdtemp()) / "My Task.md"
        p.write_text(text)
        return implement.parse_task(p)

    def test_sections_and_shape_line(self):
        t = self._task("# Task\n## Goal\nDo it.\n## Read\na.py\n## May change\nb.py\n## Constraints\n- small\n"
                       "## Shape\nuse a list\n## Done when\ntrue\n")
        self.assertEqual((t["name"], t["read"], t["may"], t["done"]), ("my-task", ["a.py"], ["b.py"], "true"))
        self.assertIn("- small", t["constraints"])
        self.assertIn("- Shape: use a list", t["constraints"])

    def test_unfilled_template_shape_is_ignored(self):
        t = self._task("## Goal\ng\n## May change\nb.py\n## Shape\n<one line>\n## Done when\ntrue\n")
        self.assertNotIn("Shape", t["constraints"])

    def test_missing_required_section_exits(self):
        with self.assertRaises(SystemExit):
            self._task("## Goal\ng\n## Done when\ntrue\n")


def block(path, body):
    return f"=== FILE: {path} ===\n{body}\n=== END ==="


def edit(path, old, new):
    return f"=== EDIT: {path} ===\n<<<<<<< SEARCH\n{old}\n=======\n{new}\n>>>>>>> REPLACE\n=== END ==="


class AtomicReply(unittest.TestCase):
    def test_one_failed_edit_applies_none_of_the_reply(self):
        d = git_repo({"a.py": "a\n", "b.py": "b\n"})
        reply = "\n".join([block("new.py", "n"), edit("a.py", "a", "A"), edit("b.py", "missing", "B")])
        changed, errors = implement.apply_reply(reply, d, ["*.py"])
        self.assertEqual(changed, [])
        self.assertTrue(errors)
        self.assertEqual((d / "a.py").read_text(), "a\n")
        self.assertFalse((d / "new.py").exists())

    def test_unterminated_block_applies_none_of_the_reply(self):
        d = Path(tempfile.mkdtemp())
        changed, errors = implement.apply_reply(block("a.py", "x") + "\n=== FILE: b.py ===\ncut off", d, ["*.py"])
        self.assertEqual(changed, [])
        self.assertTrue(errors)
        self.assertFalse((d / "a.py").exists())

    def test_two_edit_blocks_on_one_file_both_apply(self):
        d = git_repo({"a.py": "one\ntwo\n"})
        changed, errors = implement.apply_reply(edit("a.py", "one", "1") + "\n" + edit("a.py", "two", "2"), d, ["a.py"])
        self.assertEqual((changed, errors), (["a.py"], []))
        self.assertEqual((d / "a.py").read_text(), "1\n2\n")


class UnparseableEdit(unittest.TestCase):
    def test_edit_without_search_replace_is_an_error(self):
        d = git_repo({"a.py": "x\n"})
        changed, errors = implement.apply_reply("=== EDIT: a.py ===\nx = 2\n=== END ===", d, ["a.py"])
        self.assertEqual(changed, [])
        self.assertTrue(errors)

    def test_one_malformed_pair_among_good_ones_is_an_error(self):
        d = git_repo({"a.py": "one\ntwo\n"})
        reply = ("=== EDIT: a.py ===\n<<<<<<< SEARCH\none\n=======\n1\n>>>>>>> REPLACE\n"
                 "<<<<<<< SEARCH\ntwo\n2\n=== END ===")
        changed, errors = implement.apply_reply(reply, d, ["a.py"])
        self.assertEqual(changed, [])
        self.assertTrue(errors)
        self.assertEqual((d / "a.py").read_text(), "one\ntwo\n")


class ProtectedCheckFiles(unittest.TestCase):
    FILES = {"a.py": "a\n", "test_a.py": "t\n", "tests/helper.py": "h\n", "verify.sh": "exit 0\n",
             "sub/spec_check.py": "s\n"}

    def refused(self, path, done, may=("*",)):
        d = git_repo(self.FILES)
        protected = implement.check_files(done, d)
        changed, errors = implement.apply_reply(block(path, "hacked"), d, list(may), protected)
        return not changed and bool(errors)

    def test_broad_allow_list_cannot_touch_check_files(self):
        for path, done in [("test_a.py", "python3 -m unittest test_a"), ("./test_a.py", "true"),
                           ("x/../test_a.py", "true"), ("tests/helper.py", "pytest"), ("tests/new.py", "pytest"),
                           ("conftest.py", "pytest"), ("verify.sh", "./verify.sh"),
                           ("sub/spec_check.py", "cd sub && python3 spec_check.py"),
                           ("sub/spec_check.py", "python3 -m unittest sub.spec_check.Case"),
                           (".git/hooks/pre-commit", "true")]:
            with self.subTest(path=path, done=done):
                self.assertTrue(self.refused(path, done))

    def test_case_variant_of_a_check_file_is_refused(self):
        self.assertTrue(self.refused("VERIFY.sh", "./verify.sh"))

    def test_source_file_stays_editable(self):
        self.assertFalse(self.refused("a.py", "python3 -m unittest test_a"))

    def test_file_named_exactly_in_may_change_is_editable(self):
        self.assertFalse(self.refused("a.py", "grep -q hacked a.py", may=["a.py"]))
        self.assertFalse(self.refused("test_a.py", "python3 -m unittest test_a", may=["test_a.py"]))


class FakeOllama(http.server.BaseHTTPRequestHandler):
    replies, calls = [], []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeOllama.calls.append(body)
        out = json.dumps({"message": {"content": FakeOllama.replies.pop(0)}, "prompt_eval_count": 500,
                          "eval_count": 50}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        FakeOllama.calls.clear()
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def run_cli(self, repo, replies, may="ans.py", done="grep -q 42 ans.py", flags=("--in-place",), base=None, env_extra=None):
        FakeOllama.replies[:] = replies
        task = self.tmp / "t.md"
        task.write_text(f"## Goal\nMake the answer 42.\n## Read\nans.py\n## May change\n{may}\n## Done when\n{done}\n")
        env = {**os.environ, "LOCAL_BASE": base or f"http://127.0.0.1:{self.srv.server_port}/v1", "LOCAL_MODEL": "m",
               "IMPLEMENT_LOG": str(self.tmp / "log.jsonl"), **(env_extra or {})}
        return subprocess.run([sys.executable, str(HERE / "implement.py"), str(task), "--repo", str(repo), *flags],
                              capture_output=True, text=True, env=env)

    def log_row(self):
        return json.loads((self.tmp / "log.jsonl").read_text().splitlines()[-1])

    def test_failed_in_place_run_restores_only_its_own_changes(self):
        repo = git_repo({"ans.py": "ANSWER = 0\n", "other.py": "o\n"})
        (repo / "ans.py").write_text("ANSWER = 0  # user edit\n")
        (repo / "other.py").write_text("user edit\n")
        bad = block("ans.py", "ANSWER = 41") + "\n" + block("pkg/extra.py", "x")
        r = self.run_cli(repo, [bad, bad], may="ans.py\npkg/*")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual((repo / "ans.py").read_text(), "ANSWER = 0  # user edit\n")
        self.assertEqual((repo / "other.py").read_text(), "user edit\n")
        self.assertFalse((repo / "pkg").exists())
        self.assertIn("restored: ans.py, pkg/extra.py", r.stdout)
        diff = Path(r.stdout.split("diff:")[1].split()[0]).read_text()
        self.assertIn("+ANSWER = 41", diff)                                      # the attempt stays reviewable
        status = subprocess.run(["git", "status", "--porcelain"], cwd=repo, capture_output=True, text=True).stdout
        self.assertEqual(sorted(status.splitlines()), [" M ans.py", " M other.py"])

    def test_file_changed_by_someone_else_during_the_run_is_left_and_listed(self):
        repo = git_repo({"ans.py": "ANSWER = 0\n"})
        r = self.run_cli(repo, [block("ans.py", "ANSWER = 1")], done="echo theirs >> ans.py; false", flags=("--in-place", "--rounds", "1"))
        self.assertIn("theirs", (repo / "ans.py").read_text())
        self.assertIn("NOT restored", r.stdout)

    def test_failed_worktree_run_lists_leftovers_and_leaves_the_repo_clean(self):
        repo = git_repo({"ans.py": "ANSWER = 0\n"})
        r = self.run_cli(repo, [block("ans.py", "ANSWER = 41")], flags=("--rounds", "1"))
        wt = Path(r.stdout.split("worktree:")[1].split()[0])
        self.addCleanup(subprocess.run, ["git", "worktree", "remove", "--force", str(wt)], cwd=repo, capture_output=True)
        self.assertEqual((repo / "ans.py").read_text(), "ANSWER = 0\n")
        self.assertIn("left in the worktree: ans.py", r.stdout)

    def test_new_module_reported_missing_is_not_an_environment_problem(self):
        check = ("test -f slug.py && exit 0\necho 'ImportError while importing test module'\n"
                 "echo \"E   ModuleNotFoundError: No module named 'slug'\"\nexit 2\n")
        for may in ("slug.py", "*.py"):
            with self.subTest(may=may):
                repo = git_repo({"ans.py": "", "check.sh": check})
                r = self.run_cli(repo, [block("slug.py", "x")], may=may, done="sh check.sh")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_missing_tool_still_aborts_preflight(self):
        repo = git_repo({"ans.py": ""})
        r = self.run_cli(repo, [], may="slug.py", done="no-such-tool-xyz test_slug.py")
        self.assertIn("preflight", r.stderr)

    def assert_clean_fail(self, r):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        self.assertIn("FAIL", r.stdout)
        self.assertIn("worktree:", r.stdout)
        self.assertFalse(self.log_row()["passed"])

    def test_unreachable_ollama_is_a_clean_fail(self):
        repo = git_repo({"ans.py": "ANSWER = 0\n"})
        r = self.run_cli(repo, [], base="http://127.0.0.1:1")
        self.assert_clean_fail(r)
        self.assertIn("Ollama", r.stdout)

    def test_ollama_dying_on_round_two_is_a_clean_fail_and_restores(self):
        repo = git_repo({"ans.py": "ANSWER = 0\n"})
        self.srv.handle_error = lambda *a: None                                  # the fake runs out of replies
        r = self.run_cli(repo, [block("ans.py", "ANSWER = 41")])
        self.assert_clean_fail(r)
        self.assertEqual((repo / "ans.py").read_text(), "ANSWER = 0\n")

    def test_check_timeout_is_a_clean_fail(self):
        repo = git_repo({"ans.py": "ANSWER = 0\n"})
        r = self.run_cli(repo, [block("ans.py", "ANSWER = 1")], done="grep -q 1 ans.py && sleep 5",
                         flags=("--in-place", "--rounds", "1"), env_extra={"IMPLEMENT_CHECK_TIMEOUT": "1"})
        self.assert_clean_fail(r)
        self.assertIn("timed out", r.stdout)

    def test_default_context_matches_the_server(self):
        env = {k: v for k, v in os.environ.items() if k != "IMPLEMENT_NUM_CTX"}
        r = subprocess.run([sys.executable, "-c", "import implement; print(implement.NUM_CTX)"], cwd=HERE,
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.stdout.strip(), "196608")

    def test_fails_then_succeeds_on_the_retry_round(self):
        repo = git_repo({"ans.py": "ANSWER = 0\n"})
        bad = "=== FILE: ans.py ===\nANSWER = 41\n=== END ==="
        good = "=== FILE: ans.py ===\nANSWER = 42\n=== END ==="
        r = self.run_cli(repo, [bad, good])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("rounds=2", r.stdout)
        self.assertEqual((repo / "ans.py").read_text(), "ANSWER = 42\n")
        self.assertIn("The check failed", FakeOllama.calls[1]["messages"][-1]["content"])
        self.assertEqual(FakeOllama.calls[0]["options"]["num_ctx"], implement.NUM_CTX)
        row = json.loads((self.tmp / "log.jsonl").read_text().splitlines()[-1])
        self.assertTrue(row["passed"])
        self.assertEqual((row["rounds"], row["prompt_tokens"], row["completion_tokens"]), (2, 1000, 100))

    def test_exits_nonzero_after_all_rounds_fail(self):
        repo = git_repo({"ans.py": "ANSWER = 0\n"})
        bad = "=== FILE: ans.py ===\nANSWER = 41\n=== END ==="
        r = self.run_cli(repo, [bad, bad, bad])
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL", r.stdout)

    def test_requires_local_model_settings(self):
        env = {k: v for k, v in os.environ.items() if k not in ("LOCAL_BASE", "LOCAL_MODEL")}
        r = subprocess.run([sys.executable, str(HERE / "implement.py"), "x.md"], capture_output=True, text=True, env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("LOCAL_BASE", r.stderr)


if __name__ == "__main__":
    unittest.main()
