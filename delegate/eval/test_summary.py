import unittest

from summary import summarize, table


def row(arm, score, seconds=10, tokens=100, diff=5, task="t1"):
    return {"arm": arm, "task": task, "score": score, "seconds": seconds, "tokens": tokens, "diff_lines": diff}


class T(unittest.TestCase):
    def test_counts_and_medians(self):
        rows = [row("base", 2, 10, 100, 4), row("base", 1, 30, 300, 8), row("base", 0, 20, 200, 6),
                row("think", 2, 50, 500, 2)]
        got = summarize(rows)
        self.assertEqual(list(got), ["base", "think"])
        self.assertEqual(got["base"], {"runs": 3, "solid": 1, "false_pass": 1, "fail": 1,
                                       "seconds": 20, "tokens": 200, "diff_lines": 6})
        self.assertEqual(got["think"]["solid"], 1)
        self.assertEqual(got["think"]["seconds"], 50)

    def test_empty(self):
        self.assertEqual(summarize([]), {})

    def test_table(self):
        text = table(summarize([row("base", 2), row("base", 0)]))
        lines = text.splitlines()
        self.assertEqual(lines[0], "| arm | runs | solid | false pass | fail | med s | med tokens | med diff lines |")
        self.assertEqual(lines[1], "|---|---|---|---|---|---|---|---|")
        self.assertEqual(lines[2], "| base | 2 | 1 | 0 | 1 | 10 | 100 | 5 |")
        self.assertEqual(len(lines), 3)
