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


def expand_evidence(catalog):
    """Expand groups of assertions into the same per-direction mapping as individual tests."""
    for item in catalog.get("evidence", []):
        directions = item.keys() - {"members"}
        if not directions or not directions <= {"read", "write"} or not item.get("members"):
            raise ValueError("invalid evidence block")
        for key in item["members"]:
            if key not in catalog["metadata"]:
                catalog["metadata"].append(key)
            for direction in directions:
                if key in catalog[direction] or not item[direction]:
                    raise ValueError(f"duplicate or empty {direction} test for {key}")
                catalog[direction][key] = item[direction]
    return catalog
