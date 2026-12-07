import re

LINE = re.compile(r"([A-Z_][A-Z0-9_]*)=(.*)", re.S)
QUOTED = re.compile(r'"((?:[^"\\]|\\["\\n])*)"')


def parse_env(text):
    result = {}
    for number, line in enumerate(text.split("\n"), 1):
        line = line.removesuffix("\r")
        stripped = line.lstrip(" \t")
        if not stripped or stripped.startswith("#"):
            continue
        match = LINE.fullmatch(line)
        if not match or match[1] in result:
            raise ValueError(f"line {number}: bad or repeated key")
        value = match[2]
        if value.startswith('"'):
            quoted = QUOTED.fullmatch(value)
            if not quoted:
                raise ValueError(f"line {number}: bad quoted value")
            value = re.sub(r"\\(.)", lambda m: "\n" if m[1] == "n" else m[1], quoted[1])
        elif any(c in value for c in ' \t"'):
            raise ValueError(f"line {number}: bad value")
        result[match[1]] = value
    return result
