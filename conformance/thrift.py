"""Inventory the pinned parquet.thrift syntax, rejecting unparsed declarations."""
import re

BLOCK = re.compile(r"(enum|union|struct)\s+(\w+)\s*\{([^{}]*)\}")
ENUM = re.compile(r"(\w+)\s*=\s*(\d+)")
FIELD = re.compile(r"(\d+)\s*:\s*(?:(?:required|optional)\s+)?[\w<>]+\s+(\w+)(?:\s*=\s*\w+)?")


def inventory(text):
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)
    text = re.sub(r"^namespace\s+\w+\s+[\w.]+$", "", text, flags=re.M)
    if BLOCK.sub("", text).strip():
        raise ValueError("unrecognized Thrift declaration")
    groups = {}
    for kind, group, body in BLOCK.findall(text):
        if group in groups:
            raise ValueError(f"duplicate Thrift declaration {group}")
        names, ids = [], set()
        for raw in body.splitlines():
            line = raw.strip().rstrip(";,")
            if not line:
                continue
            match = (ENUM if kind == "enum" else FIELD).fullmatch(line)
            if not match:
                raise ValueError(f"unparsed member in {group}: {line}")
            name, number = match.groups() if kind == "enum" else match.groups()[::-1]
            if name in names or int(number) in ids:
                raise ValueError(f"duplicate member in {group}: {line}")
            ids.add(int(number))
            names.append(name)
        groups[group] = kind, names
    return groups
