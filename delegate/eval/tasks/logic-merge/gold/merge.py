def merge_windows(windows, gap=0):
    windows = list(windows)
    if gap < 0 or any(end < start for _, start, end in windows):
        raise ValueError("bad window or gap")
    out = []
    for host, start, end in sorted(w for w in windows if w[1] != w[2]):
        if out and out[-1][0] == host and start - out[-1][2] <= gap:
            out[-1] = (host, out[-1][1], max(out[-1][2], end))
        else:
            out.append((host, start, end))
    return out
