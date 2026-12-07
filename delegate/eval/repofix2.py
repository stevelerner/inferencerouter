#!/usr/bin/env python3
"""Repo-fix v2: a harder version of stress.py's `repo` test, built because v1 is near its ceiling (the best model solves 19/20).

    repofix2.py check              # gold passes, every broken unit fails, visible test shows one only (no model)
    repofix2.py run [-n 40]        # resumes; model by model, one seed at a time
    repofix2.py report

What is harder than v1 (stress.py test `repo`):
- 12 rule-bound modules instead of 8, 7 of them broken instead of 5; the visible test shows only one.
- Four units carry two or three separate bugs (a unit only counts once all of them are fixed).
- Fixes need real edge-case knowledge (Roman numerals, path normalisation, half-up rounding, camelCase splitting, ...).
- `report.py` is correct but depends on two units: a "fix" that changes a signature breaks it (it is always in the hidden test).
- 40 filler files instead of 25.
Besides solved / not solved, each run records how many of the broken units were fixed, so a model that gets 5 of 7
is not scored the same as one that gets 1 of 7.

Same settings as stress.py (env STRESS_MODELS "key=tag@effort", STRESS_TEMPERATURE, STRESS_MAX_OUTPUT, STRESS_TIMEOUT).
Model-written code runs UNSANDBOXED.
"""
import argparse, json, os, random, statistics, subprocess, sys, sysconfig, tempfile, time
from pathlib import Path

import stress

HERE = Path(__file__).resolve().parent
OUT = HERE / os.environ.get("REPOFIX2_OUT", "results-repofix2")
N_BROKEN = 7

# module: (rule, correct body, buggy body, test expression only the correct body satisfies)
UNITS = {
    "wrap": (
        "`wrap(text, width)` splits text on whitespace and packs the words into lines of at most `width` characters, "
        "joined by single spaces; a word longer than `width` gets a line of its own; empty text gives `[]`.",
        "def wrap(text, width):\n    lines, cur = [], ''\n    for w in text.split():\n        if not cur:\n            cur = w\n"
        "        elif len(cur) + 1 + len(w) <= width:\n            cur += ' ' + w\n        else:\n            lines.append(cur)\n"
        "            cur = w\n    if cur:\n        lines.append(cur)\n    return lines\n",
        "def wrap(text, width):\n    lines, cur = [], ''\n    for w in text.split():\n        if not cur:\n            cur = w\n"
        "        elif len(cur) + 1 + len(w) < width:\n            cur += ' ' + w\n        else:\n            lines.append(cur)\n"
        "            cur = w\n    if cur:\n        lines.append(cur)\n    return lines\n",
        "m.wrap('aa bb cc', 5) == ['aa bb', 'cc']"),
    "roman": (
        "`to_roman(n)` converts an integer from 1 to 3999 into an upper-case Roman numeral; any other value raises `ValueError`.",
        "def to_roman(n):\n    if not isinstance(n, int) or not 1 <= n <= 3999:\n        raise ValueError(n)\n    out = ''\n"
        "    for value, sym in ((1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'), (100, 'C'), (90, 'XC'), (50, 'L'),\n"
        "                       (40, 'XL'), (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')):\n"
        "        while n >= value:\n            out += sym\n            n -= value\n    return out\n",
        "def to_roman(n):\n    if not isinstance(n, int) or not 1 <= n < 3999:\n        raise ValueError(n)\n    out = ''\n"
        "    for value, sym in ((1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'), (100, 'C'), (90, 'XC'), (50, 'L'),\n"
        "                       (40, 'XL'), (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IIII'), (1, 'I')):\n"
        "        while n >= value:\n            out += sym\n            n -= value\n    return out\n",
        "m.to_roman(1994) == 'MCMXCIV' and m.to_roman(3999) == 'MMMCMXCIX'"),
    "median": (
        "`median(values)` returns the median (the mean of the two middle values for an even count); an empty list raises "
        "`ValueError`; the argument list is not modified.",
        "def median(values):\n    if not values:\n        raise ValueError('empty')\n    s = sorted(values)\n    mid = len(s) // 2\n"
        "    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2\n",
        "def median(values):\n    if not values:\n        raise ValueError('empty')\n    values.sort()\n    mid = len(values) // 2\n"
        "    return values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2\n",
        "(lambda v: m.median(v) == 2 and v == [3, 1, 2])([3, 1, 2])"),
    "kv": (
        "`parse_kv(text)` parses `'a=1;b=2'` into a dict of strings; whitespace around keys and values is stripped, segments "
        "that are empty or only whitespace are ignored, a value may itself contain `=`, and a segment with no `=` raises "
        "`ValueError`.",
        "def parse_kv(text):\n    out = {}\n    for seg in text.split(';'):\n        if not seg.strip():\n            continue\n"
        "        key, sep, value = seg.partition('=')\n        if not sep:\n            raise ValueError(seg)\n"
        "        out[key.strip()] = value.strip()\n    return out\n",
        "def parse_kv(text):\n    out = {}\n    for seg in text.split(';'):\n        if not seg:\n            continue\n"
        "        key, value = seg.split('=')\n        out[key] = value\n    return out\n",
        "m.parse_kv('a=b=c; d = 1; ;') == {'a': 'b=c', 'd': '1'} and raises(lambda: m.parse_kv('x'))"),
    "ranges": (
        "`merge_ranges(ranges)` merges inclusive integer `(start, end)` ranges that overlap or touch (3 and 4 touch) and "
        "returns them sorted; the input may be in any order.",
        "def merge_ranges(ranges):\n    out = []\n    for a, b in sorted(ranges):\n        if out and a <= out[-1][1] + 1:\n"
        "            out[-1] = (out[-1][0], max(out[-1][1], b))\n        else:\n            out.append((a, b))\n    return out\n",
        "def merge_ranges(ranges):\n    out = []\n    for a, b in ranges:\n        if out and a <= out[-1][1]:\n"
        "            out[-1] = (out[-1][0], b)\n        else:\n            out.append((a, b))\n    return out\n",
        "m.merge_ranges([(5, 7), (1, 3), (4, 4), (6, 6)]) == [(1, 7)]"),
    "money": (
        "`parse_money(text)` turns `'$1,234.50'` or `'-$5'` into integer cents exactly, with no floating-point rounding.",
        "from decimal import Decimal\n\n\ndef parse_money(text):\n    s = text.strip()\n    neg = s.startswith('-')\n"
        "    s = s.lstrip('-').lstrip('$').replace(',', '')\n    cents = int((Decimal(s) * 100).to_integral_value())\n"
        "    return -cents if neg else cents\n",
        "def parse_money(text):\n    s = text.strip()\n    neg = s.startswith('-')\n    s = s.lstrip('-').lstrip('$').replace(',', '')\n"
        "    cents = int(float(s) * 100)\n    return -cents if neg else cents\n",
        "m.parse_money('$19.99') == 1999 and m.parse_money('-$5') == -500"),
    "bizday": (
        "`next_business_day(d)` returns the first weekday (Monday to Friday) strictly after the `datetime.date` `d`.",
        "import datetime\n\n\ndef next_business_day(d):\n    d += datetime.timedelta(days=1)\n    while d.weekday() >= 5:\n"
        "        d += datetime.timedelta(days=1)\n    return d\n",
        "import datetime\n\n\ndef next_business_day(d):\n    d += datetime.timedelta(days=1)\n    while d.weekday() == 6:\n"
        "        d += datetime.timedelta(days=1)\n    return d\n",
        "m.next_business_day(datetime.date(2026, 12, 4)) == datetime.date(2026, 12, 7)"),
    "camel": (
        "`camel_to_snake(name)` turns `'HTTPServerError'` into `'http_server_error'` and `'userID2'` into `'user_id2'`.",
        "import re\n\n\ndef camel_to_snake(name):\n    s = re.sub(r'(.)([A-Z][a-z]+)', r'\\1_\\2', name)\n"
        "    return re.sub(r'([a-z0-9])([A-Z])', r'\\1_\\2', s).lower()\n",
        "import re\n\n\ndef camel_to_snake(name):\n    return re.sub(r'([a-z0-9])([A-Z])', r'\\1_\\2', name).lower()\n",
        "m.camel_to_snake('HTTPServerError') == 'http_server_error' and m.camel_to_snake('userID2') == 'user_id2'"),
    "topn": (
        "`top_n(items, n)` returns the `n` most frequent items, most frequent first, ties in order of first appearance; "
        "`n <= 0` gives `[]`.",
        "def top_n(items, n):\n    counts, first = {}, {}\n    for i, x in enumerate(items):\n        counts[x] = counts.get(x, 0) + 1\n"
        "        first.setdefault(x, i)\n    order = sorted(counts, key=lambda x: (-counts[x], first[x]))\n    return order[:max(n, 0)]\n",
        "def top_n(items, n):\n    counts = {}\n    for x in items:\n        counts[x] = counts.get(x, 0) + 1\n"
        "    order = sorted(counts, key=lambda x: (-counts[x], x))\n    return order[:max(n, 0)]\n",
        "m.top_n(['b', 'a', 'b', 'a', 'c'], 2) == ['b', 'a']"),
    "retry": (
        "`retry_delays(attempts, base, cap)` returns `base, 2*base, 4*base, ...` for `attempts` entries, none above `cap`; "
        "`attempts <= 0` gives `[]`.",
        "def retry_delays(attempts, base, cap):\n    return [min(cap, base * 2 ** i) for i in range(max(attempts, 0))]\n",
        "def retry_delays(attempts, base, cap):\n    return [base * 2 ** i for i in range(max(attempts, 0))]\n",
        "m.retry_delays(5, 1, 6) == [1, 2, 4, 6, 6]"),
    "paths": (
        "`normalize_path(p)` removes `.`, empty parts and `x/..` pairs without touching the filesystem; `..` at the start of a "
        "relative path stays, `..` at the root of an absolute path is dropped; an empty result is `'.'`.",
        "def normalize_path(p):\n    absolute = p.startswith('/')\n    out = []\n    for part in p.split('/'):\n"
        "        if part in ('', '.'):\n            continue\n        if part == '..':\n            if out and out[-1] != '..':\n"
        "                out.pop()\n            elif not absolute:\n                out.append('..')\n        else:\n"
        "            out.append(part)\n    s = '/'.join(out)\n    return '/' + s if absolute else (s or '.')\n",
        "def normalize_path(p):\n    absolute = p.startswith('/')\n    out = []\n    for part in p.split('/'):\n"
        "        if part in ('', '.'):\n            continue\n        if part == '..':\n            if out:\n                out.pop()\n"
        "        else:\n            out.append(part)\n    s = '/'.join(out)\n    return '/' + s if absolute else s\n",
        "m.normalize_path('../a/./b//c/..') == '../a/b' and m.normalize_path('a/..') == '.'"),
    "percent": (
        "`percent(part, whole)` returns `part / whole` as a percentage string with one decimal, halves rounded up "
        "(`'0.3%'` for 1 of 400), and `'0.0%'` when `whole` is 0.",
        "from decimal import Decimal, ROUND_HALF_UP\n\n\ndef percent(part, whole):\n    if whole == 0:\n        return '0.0%'\n"
        "    v = (Decimal(part) * 100 / Decimal(whole)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)\n    return f'{v}%'\n",
        "def percent(part, whole):\n    if whole == 0:\n        return '0.0%'\n    return f'{round(part * 100 / whole, 1)}%'\n",
        "m.percent(1, 400) == '0.3%' and m.percent(1, 0) == '0.0%'"),
}
REPORT = ("`report_line(name, part, whole)` in `app/report.py` returns `'<snake_case name>: <percent>'` using `camel_to_snake` "
          "and `percent` from the other modules; its own code is correct.",
          "from app.camel import camel_to_snake\nfrom app.percent import percent\n\n\ndef report_line(name, part, whole):\n"
          "    return f'{camel_to_snake(name)}: {percent(part, whole)}'\n",
          "m.report_line('HTTPErrors', 1, 400) == 'http_errors: 0.3%'")
HELPER = ("import importlib, datetime\n\ndef raises(f):\n    try:\n        f()\n    except ValueError:\n        return True\n"
          "    return False\n\n")


def check_line(name):
    expr = REPORT[2] if name == "report" else UNITS[name][3]
    return f"        m = importlib.import_module('app.{name}')\n        self.assertTrue({expr})\n"


def broken_of(seed):
    return random.Random(f"repo2-{seed}").sample(list(UNITS), N_BROKEN)


def make_repo(seed, root, gold=False):
    rng = random.Random(f"repo2-{seed}")
    broken = broken_of(seed)
    (root / "app").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "app/__init__.py").write_text("")
    for name, (_, good, bad, _) in UNITS.items():
        (root / f"app/{name}.py").write_text(good if gold or name not in broken else bad)
    (root / "app/report.py").write_text(REPORT[1])
    stdlib = sorted(Path(sysconfig.get_paths()["stdlib"]).glob("*.py"))
    for i, source in enumerate(rng.sample(stdlib, 40)):
        (root / f"app/vendor_{i:02d}.py").write_text(source.read_text(errors="replace"))
    rules = [f"- `app/{n}.py`: {u[0]}\n" for n, u in UNITS.items()] + [f"- `app/report.py`: {REPORT[0]}\n"]
    rng.shuffle(rules)
    (root / "docs/RULES.md").write_text("# Rules\n\nEvery module under `app/` follows its rule exactly.\n\n" + "".join(rules))
    head = HELPER + "import unittest\n\nclass Check(unittest.TestCase):\n    def test_rules(self):\n"
    (root / "test_visible.py").write_text(head + check_line(broken[0]))
    hidden = head.replace("    def test_rules(self):\n", "") + "".join(
        f"    def test_{n}(self):\n{check_line(n)}" for n in [*UNITS, "report"])
    task = {"name": f"repo2-{seed}", "goal": "Several modules under app/ do not follow docs/RULES.md. Find and fix every "
            "violation without changing any function's name or signature. The visible test covers only part of the rules.",
            "read": ["docs/RULES.md", "test_visible.py"], "may": ["app/*.py"], "constraints": "",
            "done": "python3 -m unittest test_visible -q"}
    return task, hidden


def unit_passes(root, hidden, name):
    (root / "test_unit.py").write_text(hidden)
    try:
        return subprocess.run([sys.executable, "-m", "unittest", f"test_unit.Check.test_{name}", "-q"], cwd=root,
                              capture_output=True, timeout=60).returncode == 0
    except subprocess.TimeoutExpired:
        return False
    finally:
        (root / "test_unit.py").unlink()


def run_repo(model, seed):
    os.environ.update(LOCAL_BASE=stress.BASE, LOCAL_MODEL=model, IMPLEMENT_NUM_CTX=str(stress.CTX), IMPLEMENT_THINK="true")
    sys.path.insert(0, str(HERE.parent))
    import agent, implement
    implement.MODEL, implement.THINK, agent.MAX_STEPS = model, stress.think_for(model), 60

    def send(messages):
        body = {"model": model, "messages": messages, "tools": agent.TOOLS, "stream": False, **stress.think_field(model),
                "options": stress.options(stress.CTX)}
        return stress.post("/api/chat", body)

    root = Path(tempfile.mkdtemp(prefix="repofix2-"))
    task, hidden = make_repo(seed, root / "repo")
    result = agent.run(task, root / "repo", send)
    ok = stress.passes(root / "repo", hidden)
    broken = broken_of(seed)
    fixed = [n for n in broken if unit_passes(root / "repo", hidden, n)]
    intact = all(unit_passes(root / "repo", hidden, n) for n in set(UNITS) - set(broken))
    return ok, {"steps": result["rounds"], "prompt_tokens": result["prompt_tokens"],
                "output_tokens": result["completion_tokens"], "work": str(root), "broken": broken, "fixed": fixed,
                "n_fixed": len(fixed), "n_broken": len(broken), "good_units_intact": intact}


def rows():
    f = OUT / "results.jsonl"
    return [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []


def cmd_run(n):
    OUT.mkdir(exist_ok=True)
    done = {(r["seed"], r["model"]) for r in rows()}
    for name in stress.MODELS:                      # all of one model's seeds together: one load
        todo = [s for s in range(1, n + 1) if (s, name) not in done]
        if not todo:
            continue
        stress.unload()
        deadline = time.time() + 180
        while (apps := subprocess.run(["nvidia-smi", "--query-compute-apps=name", "--format=csv,noheader"],
                                      capture_output=True, text=True).stdout.strip()) and time.time() < deadline:
            time.sleep(5)
        if apps:
            sys.exit(f"GPU still in use after 180s, stopping: {apps}")
        for seed in todo:
            started = time.time()
            try:
                ok, info = run_repo(stress.MODELS[name], seed)
            except TimeoutError:
                ok, info = False, {"stopped": "timeout", "n_fixed": 0, "n_broken": N_BROKEN}
            row = {"test": "repo2", "seed": seed, "model": name, "think": str(stress.think_for(stress.MODELS[name])),
                   "ok": ok, "seconds": round(time.time() - started, 1), **info}
            with (OUT / "results.jsonl").open("a") as f:
                f.write(json.dumps(row) + "\n")
            print(f"repo2 seed={seed} {name}: {'PASS' if ok else 'fail'} fixed {row.get('n_fixed')}/{row.get('n_broken')} "
                  f"{row['seconds']}s", flush=True)
    stress.unload()
    cmd_report()


def cmd_report():
    data = rows()
    print("| model | seeds | solved all | mean units fixed | median s |\n|---|---|---|---|---|")
    for name in dict.fromkeys(r["model"] for r in data):
        rs = [r for r in data if r["model"] == name]
        mean = statistics.mean(r["n_fixed"] / r["n_broken"] for r in rs)
        print(f"| {name} | {len(rs)} | {sum(r['ok'] for r in rs)}/{len(rs)} | {100 * mean:.0f}% "
              f"| {statistics.median(r['seconds'] for r in rs):g} |")


def cmd_check():
    bad = []
    for seed in range(1, 11):
        with tempfile.TemporaryDirectory() as tmp:
            for gold in (True, False):
                root = Path(tmp) / ("gold" if gold else "base")
                task, hidden = make_repo(seed, root, gold)
                visible = subprocess.run(task["done"].split(), cwd=root, capture_output=True).returncode == 0
                if visible != gold or stress.passes(root, hidden) != gold:
                    bad.append(f"seed {seed} gold={gold}: visible={visible}")
                broken = broken_of(seed)
                for n in [*UNITS, "report"]:
                    expect = gold or (n not in broken if n != "report" else not {"camel", "percent"} & set(broken))
                    if unit_passes(root, hidden, n) != expect:
                        bad.append(f"seed {seed} gold={gold}: unit {n} should {'pass' if expect else 'fail'}")
    print(f"{len(UNITS)} units + report, {N_BROKEN} broken per seed, 10 seeds checked")
    sys.exit("BAD:\n" + "\n".join(bad) if bad else 0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "run", "report"])
    ap.add_argument("-n", type=int, default=40)
    a = ap.parse_args()
    {"check": cmd_check, "run": lambda: cmd_run(a.n), "report": cmd_report}[a.cmd]()
