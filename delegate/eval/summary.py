import statistics


def summarize(rows):
    groups = {}
    for r in rows:
        groups.setdefault(r["arm"], []).append(r)
    out = {}
    for arm, rs in groups.items():
        out[arm] = {
            "runs": len(rs),
            "solid": sum(1 for r in rs if r["score"] == 2),
            "false_pass": sum(1 for r in rs if r["score"] == 1),
            "fail": sum(1 for r in rs if r["score"] == 0),
            "seconds": statistics.median(r["seconds"] for r in rs),
            "tokens": statistics.median(r["tokens"] for r in rs),
            "diff_lines": statistics.median(r["diff_lines"] for r in rs),
        }
    return out


def table(summary):
    lines = [
        "| arm | runs | solid | false pass | fail | med s | med tokens | med diff lines |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for arm, e in summary.items():
        lines.append(
            "| {} | {} | {} | {} | {} | {:g} | {:g} | {:g} |".format(
                arm, e["runs"], e["solid"], e["false_pass"], e["fail"],
                e["seconds"], e["tokens"], e["diff_lines"],
            )
        )
    return "\n".join(lines)
