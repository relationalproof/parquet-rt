"""Audit the curated Parquet rule ledger against pinned sources and successful tests."""
from collections import Counter
from pathlib import Path
import re
import tomllib

LEDGER = Path(__file__).with_suffix(".toml")
THRIFT = "src/main/thrift/parquet.thrift"
MODAL = re.compile(r"\b(must|shall|should)\b", re.I)
NEGATION = re.compile(r"[\s*_]*not\b", re.I)
DIRECTIONS = {"read": ("read",), "write": ("write",), "both": ("read", "write"), "context": ()}
STATES = ("tested", "partial", "open", "context")
EVIDENCE = ("read", "write", "negative")


def chapters(spec):
    files = {p.name for p in spec.glob("*.md")} - {"CHANGES.md", "CONTRIBUTING.md"}
    return {name: (spec / name).read_text().splitlines() for name in files | {THRIFT}}


def markers(lines):
    """Count even examples, embedded IDL, emphasized words and repeated modals."""
    found = {}
    for number, line in enumerate(lines, 1):
        for nth, match in enumerate(MODAL.finditer(line), 1):
            tail = line[match.end():] + " " + (lines[number] if number < len(lines) else "")
            found[number, nth] = match[0].upper() + (" NOT" if NEGATION.match(tail) else "")
    return found


def validate(item, passed):
    keys = {"at", "level", "role", "rule", "status"}
    if not isinstance(item, dict) or not keys <= item.keys() or item.keys() - keys - {
        "nth", "note", *EVIDENCE
    }:
        raise ValueError("invalid requirement fields")
    if any(not isinstance(item[k], str) or not item[k].strip() or "|" in item[k] or "\n" in item[k]
           for k in item.keys() - {"at", "nth", *EVIDENCE}):
        raise ValueError("expected nonempty single-line text")
    role, status = item["role"], item["status"]
    if role not in DIRECTIONS or status not in STATES or (role == "context") != (status == "context"):
        raise ValueError("invalid role or status")
    if status in ("partial", "context") and "note" not in item:
        raise ValueError("missing scope or reason")
    for kind in EVIDENCE:
        if kind not in item:
            continue
        names = item[kind]
        if not isinstance(names, list) or not names or any(
            not isinstance(name, str) or name not in passed for name in names
        ) or len(set(names)) != len(names):
            raise ValueError(f"missing, repeated or unsuccessful {kind} test: {names}")
        if kind != "negative" and kind not in DIRECTIONS[role]:
            raise ValueError("evidence contradicts role")
    if any(k in item for k in EVIDENCE) != (status in ("tested", "partial")):
        raise ValueError("status contradicts evidence")
    if status == "tested" and not all(k in item for k in DIRECTIONS[role]):
        raise ValueError("tested needs evidence for each direction")


def audit(sources, revision, ledger, passed):
    if ledger.keys() != {"revision", "chapter"} or ledger["revision"] != revision:
        raise ValueError("review requirements for the pinned format revision")
    if ledger["chapter"].keys() != sources.keys():
        raise ValueError("review requirement chapters")
    ids = set()
    for chapter, entries in ledger["chapter"].items():
        lines = sources[chapter]
        remaining = markers(lines)
        seen = set()
        for key, item in entries.items():
            if not re.fullmatch(r"[A-Z]+-[0-9]{3}", key) or key in ids:
                raise ValueError(f"invalid or duplicate requirement ID: {key}")
            ids.add(key)
            try:
                validate(item, passed)
                at, nth = item["at"], item.get("nth", 1)
                if type(at) is not int or not 1 <= at <= len(lines) or type(nth) is not int or nth < 1:
                    raise ValueError("invalid source location")
                if item["level"] == "OTHER":
                    if "nth" in item or at in seen or not lines[at - 1].strip():
                        raise ValueError("invalid supplemental rule location")
                    seen.add(at)
                elif remaining.pop((at, nth), None) != item["level"]:
                    raise ValueError("wrong or duplicate source marker")
            except ValueError as error:
                raise ValueError(f"{chapter} {key}: {error}") from error
        if remaining:
            raise ValueError(f"unreviewed markers in {chapter}: {remaining}")


def requirements(spec, revision, passed):
    ledger = tomllib.loads(LEDGER.read_text())
    audit(chapters(spec), revision, ledger, passed)
    groups = ledger["chapter"]
    items = [item for entries in groups.values() for item in entries.values()]
    extra = sum(item["level"] == "OTHER" for item in items)
    out = [
        "# Parquet requirement inventory", "",
        f"[Apache source](https://github.com/apache/parquet-format/tree/{revision}) · "
        "[Ledger](../conformance/requirements.toml) · [Maintenance](../conformance/requirements.md)", "",
        f"{len(items) - extra} explicit MUST, SHALL and SHOULD occurrences across {len(groups) - 1} "
        f"format chapters and the Thrift file, plus {extra} selected additional rules.",
        "Each occurrence has a disposition, including repeated statements and examples. "
        "Levels reflect source wording. Read the rule for scope and negation.",
        "Tested means targeted examples passed in each listed direction. Partial marks limited evidence. "
        "Open means no linked evidence. Context explains exclusions.",
        "These counts measure traceability. They do not measure overall compliance.", "",
        "| Source | Tested | Partial | Open | Context | Total |", "|---|---:|---:|---:|---:|---:|",
    ]
    for chapter, entries in [*((name, list(group.values())) for name, group in groups.items()), ("Total", items)]:
        counts = Counter(item["status"] for item in entries)
        out.append("| " + " | ".join([chapter, *(str(counts[s]) for s in STATES), str(len(entries))]) + " |")
    for chapter, entries in groups.items():
        out += ["", f"## {chapter}", "", "| ID and source | Level | Role | Rule | Status | Evidence and limits |",
                "|---|---|---|---|---|---|"]
        for key, item in entries.items():
            url = f"https://github.com/apache/parquet-format/blob/{revision}/{chapter}#L{item['at']}"
            links = [f"{kind} [{name}](../{passed[name]})" for kind in EVIDENCE for name in item.get(kind, [])]
            if "note" in item:
                links.append(item["note"])
            out.append(f"| [{key}]({url}) | {item['level']} | {item['role']} | {item['rule']} "
                       f"| {item['status']} | {' · '.join(links)} |")
    return "\n".join(out) + "\n"
