#!/usr/bin/env python3
"""Speed and placement of one Ollama model on this box: bench_speed.py MODEL NUM_CTX"""
import json, random, subprocess, sys, sysconfig, time, urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:11434"


def corpus():
    # Varied real code. Repeated lines flatter speculative decoding, and they touch only a few rows of qwen4's
    # per-layer embedding table, which stays in system memory.
    files = sorted(Path(sysconfig.get_paths()["stdlib"]).glob("*.py"))
    return "".join(f.read_text(errors="replace") for f in files)


def generate(model, ctx, text):
    # The leading timestamp keeps the prompt cache from inflating prefill.
    prompt = f"{time.time()}\n{text}\n\nExplain what the code above does in about 200 words."
    body = {"model": model, "prompt": prompt, "stream": False, "think": False,
            "options": {"num_ctx": ctx, "num_predict": 300, "seed": 42}}
    with urllib.request.urlopen(f"{BASE}/api/generate", json.dumps(body).encode(), timeout=1800) as r:
        return json.load(r)


def out(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout.strip()


def main():
    model, ctx = sys.argv[1], int(sys.argv[2])
    source, pick = corpus(), random.Random(1)         # same slices for every model
    print(f"== {model} num_ctx={ctx}")
    print(f"load {generate(model, ctx, 'x = 1')['load_duration'] / 1e9:.1f}s (cold only if the model was not loaded)")
    for tokens in (2000, 16000, 50000, 150000):
        if tokens * 1.3 > ctx:                        # would risk truncation
            continue
        for _ in range(3):
            size = int(tokens * 3.7)
            start = pick.randrange(len(source) - size)
            d = generate(model, ctx, source[start:start + size])
            print(f"prompt {d['prompt_eval_count']} tok: "
                  f"prefill {d['prompt_eval_count'] / d['prompt_eval_duration'] * 1e9:.0f} tok/s, "
                  f"decode {d['eval_count'] / d['eval_duration'] * 1e9:.0f} tok/s, "
                  f"total {d['total_duration'] / 1e9:.1f}s", flush=True)
    print(out("ollama", "ps"))
    print(out("nvidia-smi", "--query-gpu=memory.used,power.draw", "--format=csv"))
    print(out("free", "-h"))


if __name__ == "__main__":
    main()
