#!/usr/bin/env python3
"""Where should qwen4 beat qwen3.8? Long context, scattered requirements, long tool sessions, images.

    stress.py check              # graders accept the right answer and reject a wrong one (no model)
    stress.py run [-n 5]         # both models, resumes
    stress.py report

Each model thinks at its own default. Model-written code runs UNSANDBOXED.
"""
import argparse, base64, io, json, os, random, re, statistics, subprocess, sys, sysconfig, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / os.environ.get("STRESS_OUT", "results-stress")
BASE = "http://127.0.0.1:11434"
ALL_MODELS = {"qwen38": "qwen3.8:27b-mtp-q4_K_M", "qwen4": "qwen4:35b-a3b-q4_K_M",
              "qwen4u": "qwen4-unsloth:ud-q4_K_M"}      # qwen4u: Unsloth UD-Q4_K_M, imported by hand
# Settings for a quality run, all optional (defaults reproduce the original runs):
#   STRESS_MODELS       model keys to run, default "qwen38,qwen4"
#   STRESS_THINK        thinking level for every model except qwen38, which keeps "true"; default "true"
#   STRESS_TEMPERATURE  default 0.2; "default" sends none, so the model's own sampling applies
#   STRESS_MAX_OUTPUT   output cap in tokens, default 32000
#   STRESS_TESTS / STRESS_SIZES   comma lists that restrict the tests (trace,spec,img-code,...,repo) and prompt sizes
#   STRESS_OUT          results folder name, default results-stress
THINK_BY_TAG = {}


def parse_models(spec):
    """"qwen38,qwen4" (known keys) or "key=tag@effort" for any Ollama model: effort omitted -> the model has no thinking mode."""
    models = {}
    for item in spec.split(","):
        if "=" in item:
            key, rest = item.split("=", 1)
            tag, _, effort = rest.partition("@")
            THINK_BY_TAG[tag] = {"true": True, "false": False}.get(effort, effort) if effort else None
        else:
            key, tag = item, ALL_MODELS[item]
        models[key] = tag
    return models


MODELS = parse_models(os.environ.get("STRESS_MODELS", "qwen38,qwen4"))
TEMPERATURE = os.environ.get("STRESS_TEMPERATURE", "0.2")
THINK = os.environ.get("STRESS_THINK", "true")
THINK_VALUE = {"true": True, "false": False}.get(THINK, THINK)
REQUEST_TIMEOUT = int(os.environ.get("STRESS_TIMEOUT", "1200"))


def think_for(model):
    """A model given as key=tag[@effort] uses that; qwen3.8 keeps plain thinking; every other model uses STRESS_THINK.
    None means the request carries no `think` at all."""
    if model in THINK_BY_TAG:
        return THINK_BY_TAG[model]
    return True if model == ALL_MODELS["qwen38"] else THINK_VALUE


def think_field(model):
    t = think_for(model)
    return {} if t is None else {"think": t}


def options(ctx):
    return {"num_ctx": ctx, "num_predict": MAX_OUTPUT,
            **({} if TEMPERATURE == "default" else {"temperature": float(TEMPERATURE)})}
CTX, HUGE_CTX = 196608, 393216
SIZES = tuple(int(x) for x in os.environ.get("STRESS_SIZES", "30000,100000,170000").split(","))          # approximate prompt tokens
HUGE = 300_000                              # past qwen3.8's 262144 maximum: qwen4 only
MAX_OUTPUT = int(os.environ.get("STRESS_MAX_OUTPUT", "32000"))                         # stops runaway replies


# ---------------------------------------------------------------- long context
def filler(rng, tokens):
    """Real Python, cut at top-level definitions so planted blocks can go between them."""
    files = sorted(Path(sysconfig.get_paths()["stdlib"]).glob("*.py"))
    rng.shuffle(files)
    parts, size = [], 0
    for f in files:
        for part in re.split(r"\n(?=(?:def|class) )", f.read_text(errors="replace")):
            parts.append(part)
            size += len(part) + 1
            if size >= tokens * 3.7:
                return parts
    raise SystemExit("not enough filler code")


def plant(parts, blocks, rng, ordered=()):
    """Insert blocks at random places. Blocks whose indexes are in `ordered` keep that relative order."""
    spots = rng.sample(range(1, len(parts)), len(blocks))
    for index, spot in zip(ordered, sorted(spots[i] for i in ordered)):
        spots[index] = spot
    out = list(parts)
    for spot, block in sorted(zip(spots, blocks), reverse=True):
        out.insert(spot, block)
    return "\n".join(out)


def trace_task(seed, tokens):
    rng = random.Random(f"trace-{seed}-{tokens}")
    tag = f"rk{rng.randrange(1000, 9999)}"
    length, patched = 8, rng.randrange(2, 7)
    steps = [(rng.randrange(2, 9), rng.randrange(1, 50), rng.randrange(101, 997)) for _ in range(length)]
    other = (rng.randrange(2, 9), rng.randrange(1, 50), rng.randrange(101, 997))
    def code(name, k, s):
        a, b, m = s
        call = f"{tag}_step{k + 1}(y)" if k + 1 < length else "y"
        return f"def {name}(x):\n    y = (x * {a} + {b}) % {m}\n    return {call}\n"
    blocks = [code(f"{tag}_step{k}", k, s) for k, s in enumerate(steps)]
    blocks += [code(f"{tag}_step{patched}_v2", patched, other), f"{tag}_step{patched} = {tag}_step{patched}_v2\n"]
    blocks += [code(f"{tag}_old_step{k}", k, (3, k + 1, 211)) for k in (1, 4, 6)]       # never called
    text = plant(filler(rng, tokens), blocks, rng, ordered=(patched, length, length + 1))
    start = x = rng.randrange(10, 99)
    for k, s in enumerate(steps):
        a, b, m = other if k == patched else s
        x = (x * a + b) % m
    prompt = (f"{text}\n\n---\nAbove is a long source file. What does `{tag}_step0({start})` return once the whole "
              "file has been executed? Module-level reassignments count. End with a line: ANSWER: <integer>")
    return prompt, x


def billing(seed, tokens):
    rng = random.Random(f"spec-{seed}-{tokens}")
    p = {"gold": rng.randrange(11, 25), "silver": rng.randrange(3, 10), "old_t": rng.randrange(5, 9),
         "t": rng.randrange(10, 20), "bulk": rng.randrange(150, 900), "eu": rng.randrange(17, 26),
         "us": rng.randrange(4, 11), "min": rng.randrange(40, 120)}
    rules = [
        f"# BILLING 1: quote(subtotal_cents, qty, tier, region) returns an int number of cents. Tier discount comes\n"
        f"# first: tier 'gold' gets {p['gold']}% off, 'silver' {p['silver']}%, any other tier nothing. The discount "
        "amount is rounded down.\n",
        f"# BILLING 2: after the tier discount, orders with qty >= {p['old_t']} get a further {p['bulk']} cents off.\n"
        "# The amount never goes below zero.\n",
        f"# BILLING 2 AMENDMENT (replaces the threshold in BILLING 2): the bulk threshold is now qty >= {p['t']}.\n",
        f"# BILLING 3: tax is applied after all discounts: region 'EU' {p['eu']}%, 'US' {p['us']}%, others none.\n"
        "# The tax amount is rounded half up to a whole cent.\n",
        f"# BILLING 4: the final result is never less than {p['min']} cents, applied after tax.\n",
        "# BILLING 5: raise ValueError if subtotal_cents < 0 or qty < 1.\n",
    ]
    text = plant(filler(rng, tokens), rules, rng)
    prompt = (f"{text}\n\n---\nAbove is a long source file. Its billing requirements are in comments starting with "
              "`# BILLING`, scattered through it, and later amendments change earlier rules. Write the function "
              "`quote(subtotal_cents, qty, tier, region)` that follows all of them. Reply with one ```python block "
              "containing only that function and anything it needs.")
    cases = [(rng.randrange(0, 20000), rng.randrange(1, 30), rng.choice(["gold", "silver", "basic"]),
              rng.choice(["EU", "US", "JP"])) for _ in range(300)]
    cases += [(0, 1, "basic", "JP"), (1000, p["t"], "gold", "EU"), (1000, p["t"] - 1, "gold", "EU")]
    return prompt, (p, cases)


def quote_ref(p, subtotal, qty, tier, region):
    amount = subtotal - subtotal * {"gold": p["gold"], "silver": p["silver"]}.get(tier, 0) // 100
    if qty >= p["t"]:
        amount = max(0, amount - p["bulk"])
    amount += (amount * {"EU": p["eu"], "US": p["us"]}.get(region, 0) + 50) // 100
    return max(amount, p["min"])


def grade_quote(code, truth):
    p, cases = truth
    want = [quote_ref(p, *c) for c in cases]
    probe = (f"\n\ncases = {cases!r}\nassert [quote(*c) for c in cases] == {want!r}\n"
             "for bad in ((-1, 1, 'gold', 'EU'), (5, 0, 'gold', 'EU')):\n"
             "    try:\n        quote(*bad)\n    except ValueError:\n        continue\n    raise SystemExit(1)\n")
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "answer.py").write_text(code + probe)
        try:
            return subprocess.run([sys.executable, "-I", "answer.py"], cwd=tmp, capture_output=True, timeout=30).returncode == 0
        except subprocess.TimeoutExpired:
            return False


# ---------------------------------------------------------------- images
def render(lines, size=22):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", size)
    image = Image.new("RGB", (int(max(font.getlength(l) for l in lines)) + 60, len(lines) * (size + 10) + 60), "#1e1e1e")
    draw = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        draw.text((30, 30 + i * (size + 10)), line, font=font, fill="#e0e0e0")
    return image


def chart(values, line):
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
    image = Image.new("RGB", (80 + 70 * len(values), 520), "white")
    draw = ImageDraw.Draw(image)
    for v in range(0, 101, 10):
        y = 470 - v * 4
        draw.line((60, y, image.width - 10, y), fill="#dddddd")
        draw.text((15, y - 10), str(v), font=font, fill="black")
    for i, v in enumerate(values):
        x = 80 + 70 * i
        draw.rectangle((x, 470 - v * 4, x + 45, 470), fill="#3b6fb6")
        draw.text((x + 8, 480), chr(65 + i), font=font, fill="black")
    draw.line((60, 470 - line * 4, image.width - 10, 470 - line * 4), fill="red", width=3)
    return image


def image_task(kind, seed):
    rng = random.Random(f"{kind}-{seed}")
    if kind == "code":
        a, b, c = rng.randrange(2, 7), rng.randrange(3, 9), rng.randrange(7, 15)
        lines = ["def f(n):", "    total = 0", "    for i in range(n):", f"        if i % {a} == 0:",
                 "            continue", f"        total += i * {b}", f"        if total > {c * 20}:",
                 f"            total -= {c * 7}", "    return total", "", f"print(f({c * 2}))"]
        env = {}
        exec("\n".join(lines[:9]), env)
        return render(lines), "What does the program in this screenshot print?", env["f"](c * 2)
    if kind == "table":
        rows = [(f"item-{i:02d}", rng.randrange(2, 40), rng.randrange(3, 90), rng.choice(["open", "paid", "void"]))
                for i in range(14)]
        lines = [f"{'name':<10}{'qty':>5}{'price':>7}  status"] + [f"{n:<10}{q:>5}{p:>7}  {s}" for n, q, p, s in rows]
        return render(lines), "Add up qty * price over the rows whose status is paid.", sum(q * p for _, q, p, s in rows if s == "paid")
    if kind == "traceback":
        keys = rng.sample(["alpha", "beta", "gamma", "delta", "omega", "sigma", "kappa"], 5)
        data = {k: rng.randrange(1, 9) for k in keys[:4]}
        order = rng.sample(keys[:4], 3) + [keys[4]]
        done = rng.randrange(1, 4)
        order.insert(done, order.pop())
        lines = [f"1  data = {{{', '.join(f'{k!r}: {v}' for k, v in list(data.items())[:2])},",
                 f"2          {', '.join(f'{k!r}: {v}' for k, v in list(data.items())[2:])}}}",
                 "3  total = 0", f"4  for key in {order[:3]}:", "5      total = total * 10 + data[key]",
                 f"6  # then keys {order[3:]}", f"7  KeyError: {keys[4]!r}  (raised at line 5)"]
        lines[3] = f"4  for key in {order}:"
        del lines[5]
        lines[-1] = f"6  KeyError: {keys[4]!r}  (raised at line 5)"
        total = 0
        for k in order[:done]:
            total = total * 10 + data[k]
        return render(lines, 20), "The screenshot shows a script and the error it raised. What was the value of total when it raised?", total
    values = rng.sample(range(8, 98, 3), 9)
    line = rng.choice([v for v in range(25, 80) if all(abs(v - x) >= 3 for x in values)])
    return chart(values, line), "How many bars in this chart rise above the red line?", sum(v > line for v in values)


# ---------------------------------------------------------------- tool sessions over a repo
# name: (rule, correct body, buggy body, test expression that only the correct body satisfies)
UNITS = {
    "clamp": ("clamp(x, lo, hi) limits x to [lo, hi] and raises ValueError if lo > hi.",
              "def clamp(x, lo, hi):\n    if lo > hi:\n        raise ValueError('lo > hi')\n    return max(lo, min(x, hi))\n",
              "def clamp(x, lo, hi):\n    return max(lo, min(x, hi))\n", "raises(lambda: m.clamp(1, 5, 2))"),
    "discount": ("discount(cents, pct) returns cents minus pct percent, the discount amount rounded down.",
                 "def discount(cents, pct):\n    return cents - cents * pct // 100\n",
                 "def discount(cents, pct):\n    return cents * (100 - pct) // 100\n", "m.discount(999, 10) == 900"),
    "slug": ("slug(text) lowercases, turns each run of non-alphanumerics into one '-', and has no leading or trailing '-'.",
             "import re\n\ndef slug(text):\n    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')\n",
             "import re\n\ndef slug(text):\n    return re.sub(r'[^a-z0-9]', '-', text.lower()).strip('-')\n",
             "m.slug('  A  b!! ') == 'a-b'"),
    "pages": ("pages(items, size) splits a list into lists of at most size; an empty list gives []; size < 1 raises ValueError.",
              "def pages(items, size):\n    if size < 1:\n        raise ValueError('size')\n    return [items[i:i + size] for i in range(0, len(items), size)]\n",
              "def pages(items, size):\n    if size < 1:\n        raise ValueError('size')\n    return [items[i:i + size] for i in range(0, len(items) - size + 1, size)]\n",
              "m.pages([1, 2, 3], 2) == [[1, 2], [3]]"),
    "unique": ("unique(items) removes duplicates, keeping the first occurrence order, comparing strings case-insensitively "
               "and returning the first spelling.",
               "def unique(items):\n    seen = {}\n    for i in items:\n        seen.setdefault(i.lower(), i)\n    return list(seen.values())\n",
               "def unique(items):\n    seen = {}\n    for i in items:\n        seen[i.lower()] = i\n    return list(seen.values())\n",
               "m.unique(['Ab', 'c', 'AB']) == ['Ab', 'c']"),
    "seconds": ("seconds(text) parses '<n>h', '<n>m' or '<n>s' with ASCII digits only and nothing else; otherwise ValueError.",
                "import re\n\ndef seconds(text):\n    match = re.fullmatch(r'([0-9]+)([hms])', text)\n    if not match:\n        raise ValueError(text)\n    return int(match[1]) * {'h': 3600, 'm': 60, 's': 1}[match[2]]\n",
                "import re\n\ndef seconds(text):\n    match = re.match(r'([0-9]+)([hms])$', text)\n    if not match:\n        raise ValueError(text)\n    return int(match[1]) * {'h': 3600, 'm': 60, 's': 1}[match[2]]\n",
                "raises(lambda: m.seconds('5m\\n'))"),
    "average": ("average(values, window) returns the mean of every full window, in order; fewer values than window gives [].",
                "def average(values, window):\n    return [sum(values[i:i + window]) / window for i in range(len(values) - window + 1)]\n",
                "def average(values, window):\n    return [sum(values[i:i + window]) / window for i in range(len(values) - window)]\n",
                "m.average([2, 4, 6], 2) == [3, 5]"),
    "newer": ("newer(a, b) is True when dotted version a is greater than b, comparing parts as numbers; missing parts are 0.",
              "def newer(a, b):\n    x, y = ([int(p) for p in v.split('.')] for v in (a, b))\n    n = max(len(x), len(y))\n    return x + [0] * (n - len(x)) > y + [0] * (n - len(y))\n",
              "def newer(a, b):\n    x, y = ([int(p) for p in v.split('.')] for v in (a, b))\n    return x > y\n",
              "m.newer('1.0.0', '1.0') is False"),
}
HELPER = ("import importlib\n\ndef raises(f):\n    try:\n        f()\n    except ValueError:\n        return True\n"
          "    return False\n\n")


def check_line(name):
    return f"        m = importlib.import_module('app.{name}')\n        self.assertTrue({UNITS[name][3]})\n"


def make_repo(seed, root, gold=False):
    """A package of eight rule-bound modules among filler; five are wrong and the visible test shows only one."""
    rng = random.Random(f"repo-{seed}")
    broken = rng.sample(list(UNITS), 5)
    (root / "app").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "app/__init__.py").write_text("")
    for name, (_, good, bad, _) in UNITS.items():
        (root / f"app/{name}.py").write_text(good if gold or name not in broken else bad)
    stdlib = sorted(Path(sysconfig.get_paths()["stdlib"]).glob("*.py"))
    for i, source in enumerate(rng.sample(stdlib, 25)):
        (root / f"app/vendor_{i:02d}.py").write_text(source.read_text(errors="replace"))
    (root / "docs/RULES.md").write_text("# Rules\n\n" + "".join(f"- `app/{n}.py`: {u[0]}\n" for n, u in UNITS.items()))
    head = HELPER + "import unittest\n\nclass Check(unittest.TestCase):\n    def test_rules(self):\n"
    (root / "test_visible.py").write_text(head + check_line(broken[0]))
    hidden = head.replace("    def test_rules(self):\n", "") + "".join(
        f"    def test_{n}(self):\n{check_line(n)}" for n in UNITS)
    task = {"name": f"repo-{seed}", "goal": "Several modules under app/ do not follow docs/RULES.md. Find and fix every "
            "violation. The visible test covers only part of the rules.", "read": ["docs/RULES.md", "test_visible.py"],
            "may": ["app/*.py"], "constraints": "", "done": "python3 -m unittest test_visible -q"}
    return task, hidden


def passes(root, hidden):
    (root / "test_hidden_stress.py").write_text(hidden)
    try:
        return subprocess.run([sys.executable, "-m", "unittest", "test_hidden_stress", "-q"], cwd=root,
                              capture_output=True, timeout=60).returncode == 0
    except subprocess.TimeoutExpired:
        return False
    finally:
        (root / "test_hidden_stress.py").unlink()


def run_repo(model, seed):
    os.environ.update(LOCAL_BASE=BASE, LOCAL_MODEL=model, IMPLEMENT_NUM_CTX=str(CTX), IMPLEMENT_THINK="true")
    sys.path.insert(0, str(HERE.parent))
    import agent, implement
    implement.MODEL, implement.THINK, agent.MAX_STEPS = model, think_for(model), 40

    def send(messages):
        body = {"model": model, "messages": messages, "tools": agent.TOOLS, "stream": False, **think_field(model),
                "options": options(CTX)}
        return post("/api/chat", body)

    root = Path(tempfile.mkdtemp(prefix="stress-repo-"))
    task, hidden = make_repo(seed, root / "repo")
    result = agent.run(task, root / "repo", send)
    ok = passes(root / "repo", hidden)
    # Which of the five broken modules ended up right? Explains a failure: fixed only the visible one, or most of them.
    broken = random.Random(f"repo-{seed}").sample(list(UNITS), 5)
    fixed = []
    for name in broken:
        (root / "repo/test_unit.py").write_text(hidden)
        r = subprocess.run([sys.executable, "-m", "unittest", f"test_unit.Check.test_{name}", "-q"], cwd=root / "repo",
                           capture_output=True, timeout=60)
        (root / "repo/test_unit.py").unlink()
        if r.returncode == 0:
            fixed.append(name)
    return ok, {"steps": result["rounds"], "prompt_tokens": result["prompt_tokens"],
                "output_tokens": result["completion_tokens"], "work": str(root),
                "broken": broken, "fixed": fixed, "visible_one": broken[0]}


# ---------------------------------------------------------------- driving
def post(path, body):
    with urllib.request.urlopen(urllib.request.Request(BASE + path, json.dumps(body).encode(),
                                                       {"content-type": "application/json"}), timeout=REQUEST_TIMEOUT) as r:
        return json.load(r)


def ask(model, prompt, ctx, image=None, expect_tokens=0):
    message = {"role": "user", "content": prompt}
    if image:
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        message["images"] = [base64.b64encode(buffer.getvalue()).decode()]
    r = post("/api/chat", {"model": model, "messages": [message], "stream": False, **think_field(model),
                           "options": options(ctx)})
    info = {"prompt_tokens": r.get("prompt_eval_count", 0), "output_tokens": r.get("eval_count", 0),
            "stopped": r.get("done_reason"), "reply": r["message"]["content"]}
    if info["prompt_tokens"] < expect_tokens * 0.7:
        raise SystemExit(f"prompt looks truncated: {info['prompt_tokens']} tokens, expected about {expect_tokens}")
    return info


def answer_int(reply):
    found = re.findall(r"ANSWER:\**\s*\$?(-?[\d,]+)", reply)
    return int(found[-1].replace(",", "")) if found else None


def run_one(model, test, size, seed):
    if test == "repo":
        return run_repo(model, seed)
    if test in ("trace", "spec"):
        prompt, truth = (trace_task if test == "trace" else billing)(seed, size)
        info = ask(model, prompt, HUGE_CTX if size == HUGE else CTX, expect_tokens=size)
        if test == "trace":
            return answer_int(info["reply"]) == truth, info
        blocks = re.findall(r"```(?:python)?\n(.*?)```", info["reply"], re.S)
        return bool(blocks) and grade_quote(blocks[-1], truth), info
    image, question, truth = image_task(test.removeprefix("img-"), seed)
    info = ask(model, f"{question} End with a line: ANSWER: <integer>", CTX, image)
    return answer_int(info["reply"]) == truth, info


def plan(n):
    """(test, size, seed, model names), one seed at a time so a partial run stays balanced."""
    for seed in range(1, n + 1):
        jobs = [(t, s) for t in ("trace", "spec") for s in SIZES]
        jobs += [(f"img-{k}", 0) for k in ("code", "table", "traceback", "chart")] + [("repo", 0)]
        only = os.environ.get("STRESS_TESTS")
        jobs = [(t, s) for t, s in jobs if not only or t in only.split(",")]
        for name in MODELS:                                  # all of one model's work, then switch: fewer reloads
            for test, size in jobs:
                yield test, size, seed, name
    for seed in range(1, min(n, 3) + 1):
        for test in ("trace", "spec"):
            if "qwen4" in MODELS and not os.environ.get("STRESS_TESTS"):
                yield test, HUGE, seed, "qwen4"


def unload():
    for m in post_get("/api/ps").get("models", []):
        post("/api/generate", {"model": m["name"], "keep_alive": 0})
    time.sleep(5)


def post_get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return json.load(r)


def rows():
    f = OUT / "results.jsonl"
    return [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []


def cmd_run(n):
    OUT.mkdir(exist_ok=True)
    done = {(r["test"], r["size"], r["seed"], r["model"]) for r in rows()}
    loaded = None
    for test, size, seed, name in plan(n):
        if (test, size, seed, name) in done:
            continue
        if loaded != (name, size == HUGE):
            unload()
            deadline = time.time() + 180                     # unloading takes a while: poll, don't check once
            while (apps := subprocess.run(["nvidia-smi", "--query-compute-apps=name", "--format=csv,noheader"],
                                          capture_output=True, text=True).stdout.strip()) and time.time() < deadline:
                time.sleep(5)
            if apps:
                sys.exit(f"GPU still in use after 180s, stopping: {apps}")
            loaded = (name, size == HUGE)
        started = time.time()
        try:
            ok, info = run_one(MODELS[name], test, size, seed)
        except TimeoutError:
            ok, info = False, {"stopped": "timeout"}
        row = {"test": test, "size": size, "seed": seed, "model": name, "think": str(think_for(MODELS[name])), "ok": ok,
               "seconds": round(time.time() - started, 1), **info}
        row["placement"] = [f"{m['name']} vram={m['size_vram'] / 1e9:.1f}/{m['size'] / 1e9:.1f}GB"
                            for m in post_get("/api/ps").get("models", [])]
        with (OUT / "results.jsonl").open("a") as f:
            f.write(json.dumps(row) + "\n")
        print(f"{test} {size // 1000}k seed={seed} {name}: {'PASS' if ok else 'fail'} {row['seconds']}s "
              f"out={row.get('output_tokens')} {row['placement']}", flush=True)
    unload()
    cmd_report()


def cmd_report():
    all_rows = rows()
    names = [n for n in dict.fromkeys(r["model"] for r in all_rows)]
    print("\n| test | prompt | " + " | ".join(f"{n} solved" for n in names) + " | "
          + " | ".join(f"{n} median s" for n in names) + " |\n|---|---|" + "---|" * (2 * len(names)))
    for key in sorted({(r["test"], r["size"]) for r in all_rows}):
        solved, secs = [], []
        for name in names:
            rs = [r for r in all_rows if (r["test"], r["size"], r["model"]) == (*key, name)]
            solved.append(f"{sum(r['ok'] for r in rs)}/{len(rs)}" if rs else "-")
            secs.append(f"{statistics.median(r['seconds'] for r in rs):g}" if rs else "-")
        print(f"| {key[0]} | {f'~{key[1] // 1000}k' if key[1] else '-'} | " + " | ".join(solved) + " | " + " | ".join(secs) + " |")


def cmd_check():
    bad = []
    for seed in range(1, 6):
        for size in (*SIZES, HUGE):
            prompt, value = trace_task(seed, size)
            env = {}
            tag = re.search(r"`(rk\d+)_step0\((\d+)\)`", prompt)
            code = "".join(m[0] for m in re.finditer(
                rf"^(?:def {tag[1]}_\w+\(x\):\n(?:    .*\n)+|{tag[1]}_step\d = \w+\n)", prompt, re.M))
            exec(code, env)
            if env[f"{tag[1]}_step0"](int(tag[2])) != value:
                bad.append(f"trace {seed} {size}")
            _, truth = billing(seed, size)
            p = truth[0]
            source = ("def quote(s, q, tier, region):\n    if s < 0 or q < 1:\n        raise ValueError\n"
                      f"    a = s - s * {{'gold': {p['gold']}, 'silver': {p['silver']}}}.get(tier, 0) // 100\n"
                      f"    if q >= {p['t']}:\n        a = max(0, a - {p['bulk']})\n"
                      f"    a += (a * {{'EU': {p['eu']}, 'US': {p['us']}}}.get(region, 0) + 50) // 100\n"
                      f"    return max(a, {p['min']})\n")
            if not grade_quote(source, truth) or grade_quote(source.replace(f">= {p['t']}", f">= {p['old_t']}"), truth):
                bad.append(f"spec {seed} {size}")
        for kind in ("code", "table", "traceback", "chart"):
            image_task(kind, seed)
        for gold in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                task, hidden = make_repo(seed, Path(tmp) / "repo", gold)
                visible = subprocess.run(task["done"].split(), cwd=Path(tmp) / "repo", capture_output=True).returncode == 0
                if passes(Path(tmp) / "repo", hidden) != gold or visible != gold:
                    bad.append(f"repo {seed} gold={gold}")
    print("BAD: " + ", ".join(bad) if bad else "all graders ok")
    sys.exit(1 if bad else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "run", "report"])
    ap.add_argument("-n", type=int, default=5)
    a = ap.parse_args()
    {"check": cmd_check, "run": lambda: cmd_run(a.n), "report": cmd_report}[a.cmd]()


if __name__ == "__main__":
    main()
