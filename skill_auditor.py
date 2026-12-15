#!/usr/bin/env python3
"""skill_auditor.py — lint a Claude/Anthropic SKILL.md for structure and quality.

Usage:
    python3 skill_auditor.py https://github.com/user/repo/raw/main/SKILL.md
    python3 skill_auditor.py ./SKILL.md
    python3 skill_auditor.py ./SKILL.md --json

Exit codes: 0 = no errors, 1 = one or more ERROR findings, 2 = could not load source.

Stdlib only — no third-party dependencies. PyYAML is used if present, otherwise a
small flat-mapping parser handles the simple frontmatter skills actually use.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
import urllib.error

# ---- findings ---------------------------------------------------------------

ERROR, WARN, INFO = "error", "warn", "info"
_RANK = {ERROR: 0, WARN: 1, INFO: 2}

# Recommended ceilings (soft unless noted).
NAME_MAX = 64
DESC_MIN = 20
DESC_MAX = 1024
BODY_MAX_LINES = 500
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
PLACEHOLDER_RE = re.compile(r"\b(TODO|FIXME|TBD|XXX|lorem ipsum|<[A-Z_]{3,}>)\b", re.I)


class Findings:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def add(self, level: str, code: str, msg: str) -> None:
        self.items.append({"level": level, "code": code, "message": msg})

    error = lambda self, c, m: self.add(ERROR, c, m)   # noqa: E731
    warn = lambda self, c, m: self.add(WARN, c, m)     # noqa: E731
    info = lambda self, c, m: self.add(INFO, c, m)     # noqa: E731

    def counts(self) -> dict:
        out = {ERROR: 0, WARN: 0, INFO: 0}
        for i in self.items:
            out[i["level"]] += 1
        return out

    def ok(self) -> bool:
        return self.counts()[ERROR] == 0


# ---- loading ----------------------------------------------------------------

def load_source(src: str) -> str:
    """Return the text of a local path or an http(s) URL."""
    if re.match(r"^https?://", src, re.I):
        req = urllib.request.Request(src, headers={"User-Agent": "skill-auditor"})
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 (http(s) only, validated above)
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.read().decode(charset, errors="replace")
    with open(src, "r", encoding="utf-8") as fh:
        return fh.read()


# ---- frontmatter ------------------------------------------------------------

def split_frontmatter(text: str):
    """Return (frontmatter_text, body_text) or (None, text) if no frontmatter."""
    if not text.startswith("---"):
        return None, text
    # First line must be exactly the opening fence.
    lines = text.splitlines(keepends=True)
    if lines[0].strip() != "---":
        return None, text
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            fm = "".join(lines[1:i])
            body = "".join(lines[i + 1:])
            return fm, body
    return None, text  # unterminated fence


def parse_frontmatter(fm: str) -> dict:
    """Parse frontmatter. Prefer PyYAML; fall back to a flat key: value parser."""
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(fm)
        return data if isinstance(data, dict) else {}
    except Exception:
        pass
    out: dict = {}
    for raw in fm.splitlines():
        line = raw.rstrip()
        if not line or line.lstrip().startswith("#") or line.startswith((" ", "\t")):
            continue  # skip comments and nested keys in the fallback parser
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        out[key] = val
    return out


# ---- checks -----------------------------------------------------------------

def audit(text: str, f: Findings) -> dict:
    meta: dict = {"has_frontmatter": False, "name": None, "body_lines": 0}

    if not text.strip():
        f.error("empty", "File is empty.")
        return meta

    fm, body = split_frontmatter(text)
    if fm is None:
        f.error("no-frontmatter", "No YAML frontmatter block (expected '---' fenced header at top).")
        front = {}
    else:
        meta["has_frontmatter"] = True
        front = parse_frontmatter(fm)
        if not front:
            f.error("bad-frontmatter", "Frontmatter block present but no key: value pairs could be parsed.")

    # name --------------------------------------------------------------
    name = front.get("name")
    meta["name"] = name
    if name is None:
        f.error("missing-name", "Required field 'name' is missing.")
    elif not str(name).strip():
        f.error("empty-name", "Field 'name' is empty.")
    else:
        name = str(name).strip()
        if len(name) > NAME_MAX:
            f.error("name-too-long", f"'name' is {len(name)} chars; max {NAME_MAX}.")
        if not NAME_RE.match(name):
            f.warn("name-format", "'name' should be kebab-case (lowercase letters, digits, single hyphens).")

    # description -------------------------------------------------------
    desc = front.get("description")
    if desc is None:
        f.error("missing-description", "Required field 'description' is missing.")
    elif not str(desc).strip():
        f.error("empty-description", "Field 'description' is empty.")
    else:
        desc = str(desc).strip()
        if len(desc) < DESC_MIN:
            f.warn("description-short", f"'description' is {len(desc)} chars; add what the skill does AND when to use it.")
        if len(desc) > DESC_MAX:
            f.warn("description-long", f"'description' is {len(desc)} chars; recommended max {DESC_MAX}.")
        if not re.search(r"\b(use (this|when)|when (the|you|a)|for )\b", desc, re.I):
            f.info("description-trigger", "'description' should state WHEN to use the skill (trigger conditions), not only what it does.")
        if re.match(r"^(i |you should|this skill will help you)", desc, re.I):
            f.info("description-voice", "Prefer third-person phrasing describing the skill, not first/second person.")

    # body --------------------------------------------------------------
    body_lines = body.count("\n") + (1 if body and not body.endswith("\n") else 0)
    meta["body_lines"] = body_lines
    if not body.strip():
        f.error("empty-body", "Skill has no body content after the frontmatter.")
    else:
        if body_lines > BODY_MAX_LINES:
            f.warn("body-long", f"Body is {body_lines} lines; keep SKILL.md lean and push detail into referenced files (max ~{BODY_MAX_LINES}).")
        if not re.search(r"^#{1,6}\s", body, re.M):
            f.info("no-headings", "Body has no Markdown headings; add structure so the skill is skimmable.")
        ph = sorted({m.group(0) for m in PLACEHOLDER_RE.finditer(body)})
        if ph:
            f.warn("placeholders", f"Placeholder/unfinished markers found: {', '.join(ph)}")

    # unknown extras are fine; note recognized optional fields for info
    known = {"name", "description", "license", "allowed-tools", "metadata", "version"}
    extra = [k for k in front if k not in known]
    if extra:
        f.info("extra-fields", f"Non-standard frontmatter fields: {', '.join(sorted(extra))}")

    return meta


# ---- output -----------------------------------------------------------------

_ICON = {ERROR: "[x]", WARN: "[!]", INFO: "[i]"}


def print_human(src: str, meta: dict, f: Findings) -> None:
    print(f"SKILL audit - {src}")
    if meta["name"]:
        print(f"  name: {meta['name']}  -  body: {meta['body_lines']} lines")
    print()
    if not f.items:
        print("  OK - no findings")
    for i in sorted(f.items, key=lambda x: _RANK[x["level"]]):
        print(f"  {_ICON[i['level']]} [{i['level'].upper()}] {i['code']}: {i['message']}")
    c = f.counts()
    print()
    print(f"  {c[ERROR]} error(s), {c[WARN]} warning(s), {c[INFO]} info")
    print("  RESULT: " + ("PASS" if f.ok() else "FAIL"))


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Audit a Claude SKILL.md for structure and quality.")
    ap.add_argument("source", help="Path or http(s) URL to a SKILL.md file.")
    ap.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    args = ap.parse_args(argv)

    try:
        text = load_source(args.source)
    except (OSError, urllib.error.URLError, ValueError) as e:
        if args.json:
            print(json.dumps({"source": args.source, "loaded": False, "error": str(e)}, indent=2))
        else:
            print(f"error: could not load {args.source}: {e}", file=sys.stderr)
        return 2

    f = Findings()
    meta = audit(text, f)

    if args.json:
        print(json.dumps({
            "source": args.source,
            "loaded": True,
            "name": meta["name"],
            "body_lines": meta["body_lines"],
            "counts": f.counts(),
            "pass": f.ok(),
            "findings": f.items,
        }, indent=2))
    else:
        print_human(args.source, meta, f)

    return 0 if f.ok() else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
