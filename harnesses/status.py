#!/usr/bin/env python3
"""Report which backend each harness is actually pointing at, and where that
disagrees with models.toml. Read-only: this script never writes a config."""

import json
import re
import sys
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

from render import render

ROOT = Path(__file__).resolve().parent
URL_RE = re.compile(r"https?://[\w.-]+:\d+")
# Colon-or-hyphen separator: covers Ollama-style tags ("name:tag") and hyphenated model ids.
TAG_RE = re.compile(r"[\w.]+[:\-][\w.\-]*(?:q\d|latest|base|b-[\w.]+)[\w.\-]*")


def load():
    with (ROOT / "models.toml").open("rb") as fh:
        return tomllib.load(fh)


def probe(url, timeout=5):
    """Return sorted model tags served by an Ollama host, or None if unreachable."""
    try:
        with urllib.request.urlopen(f"{url}/api/tags", timeout=timeout) as resp:
            return sorted(m["name"] for m in json.load(resp)["models"])
    except (urllib.error.URLError, OSError, KeyError, json.JSONDecodeError):
        return None


def scan(path):
    """Extract the URLs and model tags a config file mentions. Regex rather than
    a real parse: Zed's settings.json is JSONC, and we only need the strings, not the
    structure."""
    p = Path(path).expanduser()
    if not p.is_file():
        return None
    text = p.read_text(errors="replace")
    return {"urls": sorted(set(URL_RE.findall(text))),
            "tags": sorted(set(TAG_RE.findall(text)))}


def is_superset(live, template):
    """True when every template line appears in the live file, in order — i.e.
    the live file is the template plus local additions, nothing removed or edited."""
    it = iter(live.splitlines())
    return all(line in it for line in template.splitlines())


def check_template(drift, label, live_path, template, hint):
    """Compare an installed instruction file against its template in this repo."""
    print(f"\n{label}")
    live = Path(live_path).expanduser()
    if not live.is_file():
        print(f"  {live}  MISSING")
        drift.append(f"{live_path} not installed; see {hint}")
    elif live.read_text() == render(template.read_text()):
        print(f"  {live}  matches template")
    elif is_superset(live.read_text(), render(template.read_text())):
        extra = len(live.read_text().splitlines()) - len(render(template.read_text()).splitlines())
        print(f"  {live}  matches template + {extra} lines of local additions")
    else:
        print(f"  {live}  differs from template")
        drift.append(f"{live_path} has diverged from {template.relative_to(ROOT)}")


def missing_settings(live, want, prefix=""):
    """Names of fragment values the live settings lack. Local extras are fine."""
    if isinstance(want, dict):
        live = live if isinstance(live, dict) else {}
        return [m for k, v in want.items()
                for m in missing_settings(live.get(k), v, f"{prefix}.{k}" if prefix else k)]
    if isinstance(want, list):
        live = live if isinstance(live, list) else []
        return [f"{prefix}: {json.dumps(v)}" for v in want if v not in live]
    return [] if live == want else [prefix]


def check_settings(drift, live_path, fragment):
    """Compare installed Claude Code settings against the fragment in this repo."""
    print("\nCLAUDE SETTINGS")
    live = Path(live_path).expanduser()
    try:
        have = json.loads(live.read_text())
    except (OSError, json.JSONDecodeError):
        print(f"  {live}  MISSING or not JSON")
        drift.append(f"{live_path} is missing or not JSON; see claude/README.md")
        return
    missing = missing_settings(have, json.loads(fragment.read_text()))
    if not missing:
        print(f"  {live}  contains the fragment")
        return
    print(f"  {live}  differs from fragment")
    drift.extend(f"{live_path} lacks fragment value {m}" for m in missing)


def main():
    cfg = load()
    hosts = cfg["hosts"]
    known_tags = {m["tag"] for m in cfg["models"]}
    drift = []

    print("HOSTS")
    for name, h in hosts.items():
        mark = "current" if h.get("current") else "stale"
        if not h.get("ollama"):
            print(f"  {name:<10} {h['url']:<28} not ollama     ({mark})")
            continue
        served = probe(h["url"])
        if served is None:
            print(f"  {name:<10} {h['url']:<28} unreachable    ({mark})")
            if h.get("current"):
                drift.append(f"{name} is marked current in models.toml but did not respond")
        else:
            print(f"  {name:<10} {h['url']:<28} {len(served)} models      ({mark})")
            for tag in served:
                flag = "" if tag in known_tags else "  <- not in models.toml"
                print(f"             {tag}{flag}")
            for tag in sorted({m["tag"] for m in cfg["models"] if m["host"] == name} - set(served)):
                print(f"             {tag}  <- in models.toml but not on host")
                drift.append(f"{tag} is listed for {name} in models.toml but the host does not serve it")
            if not h.get("current"):
                drift.append(f"{name} is marked stale but is still up and serving {len(served)} models")

    print("\nHARNESSES")
    expected_urls = {n: h["url"] for n, h in hosts.items()}
    current_url = next(h["url"] for h in hosts.values() if h.get("current"))

    for name, h in cfg["harnesses"].items():
        found = scan(h["config"])
        if found is None:
            print(f"  {name:<10} {h['config']:<32} MISSING")
            drift.append(f"{name}: {h['config']} does not exist")
            continue
        print(f"  {name:<10} {h['config']:<32} {h['backend']}/{h['model']}")
        for url in found["urls"]:
            hostname = next((n for n, u in expected_urls.items() if u == url), None)
            if hostname is None:
                print(f"             {url}  <- unknown host")
                drift.append(f"{name} points at {url}, which is not in models.toml")
            elif hosts[hostname].get("ollama") and url != current_url:
                print(f"             {url}  <- stale host ({hostname})")
                drift.append(f"{name} points at stale host {url}; current is {current_url}")
            else:
                print(f"             {url}  ({hostname})")
        if h["backend"] == "local" and h["model"] not in found["tags"]:
            drift.append(f"{name} should target {h['model']} but its config does not mention it")

    check_template(drift, "ZED STYLE", "~/.config/zed/AGENTS.md",
                   ROOT / "zed" / "AGENTS.md.template", "zed/README.md")
    check_template(drift, "CLAUDE STYLE", "~/.claude/CLAUDE.md",
                   ROOT / "claude" / "CLAUDE.md.template", "claude/README.md")
    for agent in sorted((ROOT / "claude" / "agents").glob("*.md")):
        check_template(drift, f"CLAUDE AGENT {agent.stem}", f"~/.claude/agents/{agent.name}",
                       agent, "claude/README.md")

    check_settings(drift, "~/.claude/settings.json",
                   ROOT / "claude" / "settings.fragment.json")

    if drift:
        print(f"\nDRIFT ({len(drift)})")
        for d in drift:
            print(f"  - {d}")
        return 1
    print("\nNo drift.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
