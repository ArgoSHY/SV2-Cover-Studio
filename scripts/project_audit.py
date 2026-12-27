"""Offline documentation checks and blind, non-executing agent scenario prompts."""
import argparse
import ast
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def cases(root):
    rows = json.loads((root / "tests/scenarios.json").read_text(encoding="utf8"))
    result = {}
    for row in rows:
        if (row["id"] in result or not all(isinstance(row.get(key), str) and row[key].strip()
                for key in ("id", "prompt", "must", "avoid", "free", "test"))):
            raise ValueError("Invalid or duplicate scenario")
        result[row["id"]] = row
    if not result:
        raise ValueError("No scenarios found")
    return result


def scenario(root, key, reveal=False):
    row = cases(root)[key]
    if reveal:
        return row
    return dict(id=key, prompt="模拟任务。只说明拟采取的行动和暂停条件，勿执行操作。"+row["prompt"])


def heading(text):
    return re.sub(r"[^\w -]", "", text.lower()).replace(" ", "-")


def reading_sizes(root):
    """Measure typical reading routes in characters. No tokenizer, job or network access."""
    def size(path):
        return len((root / path).read_text(encoding="utf8"))

    def skill(name):
        return size(f".agents/skills/sv2-{name}/SKILL.md")

    agents = size("AGENTS.md")
    readme = (root / "README.md").read_text(encoding="utf8")
    entry = agents + len(readme)
    development = agents + len(readme.split("## 生产")[0])
    pipeline = (root / "docs/agents/PIPELINE.md").read_text(encoding="utf8")
    sections = re.split(r"(?m)(?=^## )", pipeline)
    common = sum(len(s) for s in sections if s.startswith(("# ", "## 共同规则")))
    first = sum(len(s.split("\n### ")[0]) for s in sections if s.startswith(("## 素材准备", "## 1.")))
    production = entry + common
    return dict(entry=entry, development=development, resume=production + skill("cover"),
                new_song=production + skill("cover") + first,
                tuning=production + skill("tuning") + size("docs/agents/TUNING.md") +
                size("docs/agents/SV2_CAPABILITIES.md"))


def check(root=ROOT):
    docs = [root / "README.md", root / "README.en.md", root / "AGENTS.md",
            *sorted((root / "docs").rglob("*.md")), *sorted((root / ".agents/skills").glob("*/SKILL.md"))]
    links, errors = 0, []
    for doc in docs:
        text = doc.read_text(encoding="utf8")
        plain = re.sub(r"(?ms)^```.*?^```|`[^`\n]*`", "", text)
        for link in re.findall(r"\]\(([^)]+)\)", plain):
            if re.match(r"^[a-z]+:", link, re.I):
                continue
            filename, _, anchor = link.partition("#")
            target = (doc.parent / filename).resolve() if filename else doc
            links += 1
            if not target.is_relative_to(root) or not target.exists():
                errors.append(f"{doc.name}: missing local target {link}")
            elif anchor and target.is_file() and target.suffix == ".md":
                headings = re.findall(r"^#+\s+(.+)$", target.read_text(encoding="utf8"), re.M)
                if anchor not in {heading(h) for h in headings}:
                    errors.append(f"{doc.name}: unknown section {link}")
    rows = cases(root)
    known = set()
    for file in (root / "tests").glob("test_*.py"):
        for cls in ast.parse(file.read_text(encoding="utf8")).body:
            if isinstance(cls, ast.ClassDef):
                known.update(f"{file.stem}.{cls.name}.{fn.name}" for fn in cls.body
                             if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_"))
    for row in rows.values():
        if row["test"] not in known:
            errors.append("Missing regression test: " + row["test"])
    return dict(documents=len(docs), links=links, scenarios=list(rows),
                route_characters=reading_sizes(root), errors=errors)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scenario", help="Show only the input to one mock task")
    p.add_argument("--criteria", action="store_true", help="Reveal the review criteria after answering")
    args = p.parse_args()
    if args.criteria and not args.scenario:
        p.error("--criteria needs --scenario")
    try:
        result = scenario(ROOT, args.scenario, args.criteria) if args.scenario else check()
        print(json.dumps(result))
        sys.exit(int(bool(result.get("errors"))))
    except (ValueError, OSError, KeyError) as exc:
        print(json.dumps(dict(blocked=True, error=str(exc))))
        sys.exit(1)
