#!/usr/bin/env python3
"""Generate an implementation guide and impact plan for a proposed change."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable


EXCLUDED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".idea",
    ".vscode",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".next",
    ".nuxt",
    ".turbo",
    ".cache",
    "node_modules",
    "bower_components",
    "dist",
    "build",
    "coverage",
    "target",
    "out",
    "bin",
    "obj",
    "vendor",
}

TEXT_EXTENSIONS = {
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".py",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".kts",
    ".cs",
    ".rb",
    ".php",
    ".sh",
    ".bash",
    ".ps1",
    ".sql",
    ".yml",
    ".yaml",
    ".json",
    ".toml",
    ".ini",
    ".cfg",
    ".properties",
    ".xml",
    ".md",
    ".txt",
    ".gradle",
}

TEST_HINTS = (
    "test",
    "tests",
    "__tests__",
    "spec",
    "specs",
    "e2e",
    "integration",
)

RISK_TERMS = {
    "auth/security": re.compile(r"\b(auth|permission|rbac|jwt|oauth|session|csrf|secret|token|crypto)\b", re.IGNORECASE),
    "data/schema": re.compile(r"\b(schema|migration|transaction|rollback|commit|query|database|sql|cache)\b", re.IGNORECASE),
    "async/background": re.compile(r"\b(worker|queue|cron|schedule|listener|subscribe|async|thread|goroutine)\b", re.IGNORECASE),
    "compatibility": re.compile(r"\b(compat|breaking|deprecated|legacy|migration|version)\b", re.IGNORECASE),
    "destructive": re.compile(r"\b(delete|remove|drop|truncate|purge|destroy)\b", re.IGNORECASE),
    "external IO": re.compile(r"\b(fetch|axios|requests|http|grpc|kafka|redis|s3|pubsub|webhook)\b", re.IGNORECASE),
}


@dataclass
class FileInfo:
    path: Path
    rel: str
    suffix: str


def run(cmd: list[str], cwd: Path, timeout: int = 25) -> str:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return proc.stdout.strip()


def find_git_root(path: Path) -> Path:
    output = run(["git", "rev-parse", "--show-toplevel"], path)
    return Path(output).resolve() if output else path.resolve()


def iter_files(root: Path, max_files: int) -> list[FileInfo]:
    files: list[FileInfo] = []
    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        dirnames[:] = [name for name in dirnames if name not in EXCLUDED_DIRS]
        for filename in filenames:
            path = current / filename
            if path.suffix.lower() not in TEXT_EXTENSIONS:
                continue
            try:
                if path.stat().st_size > 700_000:
                    continue
            except OSError:
                continue
            files.append(FileInfo(path=path, rel=path.relative_to(root).as_posix(), suffix=path.suffix.lower()))
            if len(files) >= max_files:
                return files
    return files


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def git_diff_targets(root: Path) -> list[str]:
    names = []
    for cmd in (
        ["git", "diff", "--name-only"],
        ["git", "diff", "--name-only", "--cached"],
    ):
        output = run(cmd, root)
        names.extend(line.strip() for line in output.splitlines() if line.strip())
    return list(dict.fromkeys(names))


def normalize_targets(root: Path, raw_targets: list[str]) -> list[str]:
    normalized = []
    for raw in raw_targets:
        if not raw:
            continue
        if ":" in raw and not Path(raw).exists():
            file_part, symbol = raw.rsplit(":", 1)
            path = root / file_part
            if path.exists():
                normalized.append(path.relative_to(root).as_posix() + f":{symbol}")
                continue
        path = Path(raw)
        candidate = path if path.is_absolute() else root / raw
        if candidate.exists():
            try:
                normalized.append(candidate.resolve().relative_to(root).as_posix())
            except ValueError:
                normalized.append(raw)
        else:
            normalized.append(raw)
    return list(dict.fromkeys(normalized))


def terms_from_change(change: str) -> list[str]:
    words = re.findall(r"[A-Za-z_][A-Za-z0-9_-]{2,}", change)
    stop = {
        "the",
        "and",
        "for",
        "with",
        "from",
        "this",
        "that",
        "change",
        "update",
        "fix",
        "add",
        "remove",
        "feature",
    }
    return [word for word in dict.fromkeys(words) if word.lower() not in stop][:20]


def infer_targets_from_terms(files: list[FileInfo], terms: list[str], limit: int) -> list[str]:
    if not terms:
        return []
    scores: Counter[str] = Counter()
    lowered_terms = [term.lower() for term in terms]
    for info in files:
        haystack = info.rel.lower()
        text = read_text(info.path)[:60_000].lower()
        for term in lowered_terms:
            if term in haystack:
                scores[info.rel] += 5
            if term in text:
                scores[info.rel] += 1
    return [path for path, _ in scores.most_common(limit)]


def path_tokens(target: str) -> list[str]:
    clean = target.split(":", 1)[0]
    path = Path(clean)
    tokens = [path.as_posix(), path.stem, path.name]
    tokens.extend(part for part in path.parts if len(part) > 2)
    return [token for token in dict.fromkeys(tokens) if token and token != "."]


def find_consumers(files: list[FileInfo], targets: list[str], limit: int) -> list[tuple[str, str, str, str, str]]:
    tokens = []
    for target in targets:
        tokens.extend(path_tokens(target))
    tokens = [token for token in dict.fromkeys(tokens) if len(token) >= 3][:80]

    rows = []
    for info in files:
        if any(info.rel == target.split(":", 1)[0] for target in targets):
            continue
        text = read_text(info.path)
        if not text:
            continue
        for token in tokens:
            if token in text:
                rows.append((info.rel, "reference/import", f"references `{token}`", "Medium", "Inspect whether behavior or API shape changes affect this file"))
                break
        if len(rows) >= limit:
            break
    return rows


def find_tests(files: list[FileInfo], targets: list[str], terms: list[str], limit: int) -> list[tuple[str, str, str, str]]:
    target_terms = set(terms)
    for target in targets:
        target_terms.update(path_tokens(target))
    target_terms = {term.lower() for term in target_terms if len(term) >= 3}

    rows = []
    for info in files:
        lowered = info.rel.lower()
        if not any(hint in lowered for hint in TEST_HINTS):
            continue
        score = 0
        for term in target_terms:
            if term in lowered:
                score += 3
        text = read_text(info.path)[:80_000].lower()
        for term in list(target_terms)[:40]:
            if term in text:
                score += 1
        if score:
            rows.append((info.rel, infer_test_kind(info.rel), f"score {score}", "Run or update if target behavior changes"))
        if len(rows) >= limit:
            break
    return sorted(rows, key=lambda row: row[2], reverse=True)


def infer_test_kind(rel: str) -> str:
    lowered = rel.lower()
    if "e2e" in lowered:
        return "e2e"
    if "integration" in lowered:
        return "integration"
    if "fixture" in lowered:
        return "fixture"
    if "spec" in lowered:
        return "spec"
    return "test"


def docs_rows(root: Path, targets: list[str], terms: list[str], limit: int) -> list[tuple[str, str, str]]:
    doc_paths = [
        root / "docs" / "REPO-MAP.md",
        root / "docs" / "HISTORY-CONTEXT.md",
        root / "docs" / "DECISION-LOG.md",
        root / "docs" / "RISK-CHECKLIST.md",
    ]
    modules = root / "docs" / "modules"
    callflows = root / "docs" / "callflows"
    if modules.exists():
        doc_paths.extend(sorted(modules.glob("*.md"))[:80])
    if callflows.exists():
        doc_paths.extend(sorted(callflows.glob("*.md"))[:80])

    needles = set(terms)
    for target in targets:
        needles.update(path_tokens(target))
    needles = {needle.lower() for needle in needles if len(needle) >= 3}

    rows = []
    for path in doc_paths:
        if not path.exists():
            continue
        rel = path.relative_to(root).as_posix()
        text = read_text(path).lower()
        hits = [needle for needle in list(needles)[:80] if needle in text or needle in rel.lower()]
        if hits or rel in {"docs/REPO-MAP.md", "docs/RISK-CHECKLIST.md"}:
            rows.append((rel, ", ".join(hits[:8]) or "general project context", "Review before implementation"))
        if len(rows) >= limit:
            break
    return rows


def risk_rows(files: list[FileInfo], targets: list[str], terms: list[str], limit: int) -> list[tuple[str, str, str, str]]:
    rows = []
    target_set = {target.split(":", 1)[0] for target in targets}
    related_terms = {term.lower() for term in terms}
    for info in files:
        is_direct = info.rel in target_set
        if info.suffix.lower() in {".md", ".mdx", ".rst", ".txt"} and not is_direct:
            continue
        if not is_direct and not any(term in info.rel.lower() for term in related_terms):
            continue
        text = read_text(info.path)[:120_000]
        for category, pattern in RISK_TERMS.items():
            match = pattern.search(text)
            if match:
                severity = "High" if category in {"auth/security", "data/schema", "destructive"} else "Medium"
                rows.append((category, severity, f"{info.rel}:{line_number(text, match.start())}", guardrail_for(category)))
        if len(rows) >= limit:
            break
    return dedupe(rows)


def line_number(text: str, index: int) -> int:
    return text[:index].count("\n") + 1


def guardrail_for(category: str) -> str:
    return {
        "auth/security": "Run auth/permission tests and inspect trust boundaries.",
        "data/schema": "Check migrations, transaction behavior, and data compatibility.",
        "async/background": "Verify ordering, retry, idempotency, and shutdown behavior.",
        "compatibility": "Check older callers, release notes, and migration windows.",
        "destructive": "Confirm dry-run, rollback, and permission safeguards.",
        "external IO": "Mock slow/failing dependencies and check timeout/retry paths.",
    }.get(category, "Inspect surrounding code before changing.")


def package_scripts(root: Path) -> list[tuple[str, str, str, str]]:
    rows = []
    package_json = root / "package.json"
    if package_json.exists():
        try:
            import json

            data = json.loads(read_text(package_json))
            scripts = data.get("scripts") or {}
            for name, command in scripts.items():
                if any(key in name.lower() for key in ("test", "lint", "type", "check", "e2e")):
                    rows.append((f"npm run {name}", "package.json", f"`{command}`", "Likely verification command"))
        except Exception:
            rows.append(("inspect package.json", "package.json", "JSON parse failed", "Find scripts manually"))
    for filename, command in (
        ("pyproject.toml", "inspect project test/lint tools"),
        ("go.mod", "go test ./..."),
        ("Cargo.toml", "cargo test"),
        ("pom.xml", "mvn test"),
        ("build.gradle", "gradle test"),
        ("Makefile", "make test / make check"),
    ):
        if (root / filename).exists():
            rows.append((command, filename, "manifest present", "Confirm exact command in repo docs/CI"))
    workflows = root / ".github" / "workflows"
    if workflows.exists():
        for path in sorted(workflows.glob("*.yml"))[:10] + sorted(workflows.glob("*.yaml"))[:10]:
            rows.append(("inspect CI workflow", path.relative_to(root).as_posix(), "CI workflow present", "Mirror relevant CI checks locally"))
    return rows


def target_rows(targets: list[str], inferred: bool) -> list[tuple[str, str, str, str]]:
    rows = []
    for target in targets:
        reason = "explicit target or git diff" if not inferred else "inferred from change terms"
        action = "Inspect and likely edit" if not target.endswith(".md") else "Review for context/update if behavior docs change"
        rows.append((target, "Potential direct change target", reason, action))
    return rows


def implementation_steps(targets: list[str], tests: list[tuple[str, str, str, str]], risks: list[tuple[str, str, str, str]]) -> list[tuple[int, str, str, str]]:
    target_text = ", ".join(targets[:8]) if targets else "target files to be confirmed"
    rows = [
        (1, "Confirm intended behavior and scope against existing docs/contracts", target_text, "No code edit yet; unknowns resolved or accepted"),
        (2, "Make the smallest behavior change behind existing module boundaries", target_text, "Focused diff; no unrelated refactor"),
        (3, "Update or add tests nearest to changed behavior", ", ".join(row[0] for row in tests[:6]) or "nearest tests to discover", "Relevant unit/integration tests pass"),
    ]
    if risks:
        rows.append((4, "Run guardrail checks for recorded risks/invariants", ", ".join(row[2] for row in risks[:5]), "Risk-specific verification completed"))
    rows.append((len(rows) + 1, "Update generated docs if contracts/callflows/risks changed", "docs/", "Docs remain consistent with implementation"))
    return rows


def slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "-", value.strip().lower())
    return slug.strip("-")[:80] or "planned-change"


def markdown_table(headers: list[str], rows: Iterable[tuple], empty: str = "_None detected in first pass._") -> str:
    rows = list(rows)
    if not rows:
        return empty
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        cells = [str(cell).replace("\n", " ").replace("|", "\\|") for cell in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def dedupe(rows: Iterable[tuple]) -> list[tuple]:
    seen = set()
    result = []
    for row in rows:
        if row not in seen:
            seen.add(row)
            result.append(row)
    return result


def update_managed_block(existing: str, generated: str, title: str, intro: str) -> str:
    start = "<!-- change-impact-planner:start -->"
    end = "<!-- change-impact-planner:end -->"
    block = f"{start}\n\n{generated.rstrip()}\n\n{end}"
    if start in existing and end in existing:
        pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.DOTALL)
        return pattern.sub(block, existing)
    if existing.strip():
        return existing.rstrip() + "\n\n" + block + "\n"
    return f"""# {title}

{intro}

## Human Notes

<!-- Keep durable maintainer notes here. change-impact-planner refreshes only the managed block below. -->

{block}
"""


def build_report(root: Path, change: str, targets: list[str], inferred_targets: bool, files: list[FileInfo], args: argparse.Namespace) -> str:
    terms = terms_from_change(change)
    consumers = find_consumers(files, targets, args.consumer_limit)
    tests = find_tests(files, targets, terms, args.test_limit)
    docs = docs_rows(root, targets, terms, args.doc_limit)
    risks = risk_rows(files, targets, terms, args.risk_limit)
    checks = package_scripts(root)
    implementation = implementation_steps(targets, tests, risks)
    now = datetime.now().strftime("%Y-%m-%d")
    confidence = "Medium" if targets else "Low"
    out_of_scope = "Large refactors, dependency upgrades, and unrelated cleanup unless required by the target change."
    unknowns = [
        ("Exact product acceptance criteria", "The planner only knows the supplied change description", "Confirm expected behavior and non-goals with the user or issue"),
        ("Out-of-repo consumers", "Local references may miss external API/package users", "Check published APIs, clients, telemetry, or owner docs"),
        ("Runtime path coverage", "Static search cannot prove execution order", "Generate a focused callflow or run/debug the target path"),
    ]

    return f"""## Change Summary

- User goal: {change}
- Current understanding: plan impact around {", ".join(targets[:8]) if targets else "targets not yet confirmed"}.
- Proposed scope: targeted source, tests, and docs needed for the requested behavior.
- Out of scope: {out_of_scope}
- Confidence: {confidence}; target discovery is {'inferred' if inferred_targets else 'explicit/diff-based'}.

## Target Files And Modules

{markdown_table(["Target", "Why it matters", "Evidence", "Planned action"], target_rows(targets, inferred_targets))}

## Impact Analysis

{markdown_table(["Affected area", "Impact type", "Evidence", "Risk", "Follow-up"], consumers)}

## Relevant Existing Knowledge

{markdown_table(["Source", "Relevant section/path", "Why it matters"], docs)}

## Implementation Plan

{markdown_table(["Step", "Change", "Files", "Validation"], implementation)}

## Tests And Verification

{markdown_table(["Test/check", "Evidence", "Why", "Command/status"], tests + checks)}

## Risks And Guardrails

{markdown_table(["Risk/invariant", "Severity", "Evidence", "Guardrail"], risks)}

## Rollback / Compatibility Notes

- Rollback: keep the change small enough to revert in one commit when possible; avoid mixing behavior changes with broad refactors.
- Compatibility: check callers and documented module contracts before changing public signatures, config keys, data shape, or serialized responses.
- Migration/data concerns: if data/schema/cache/queue risks appear above, plan deploy order and rollback behavior before coding.

## Unknowns / Questions

{markdown_table(["Unknown", "Why it matters", "How to resolve"], unknowns)}

## Scanner Notes

- Last updated: {now}
- Repository root: `{root}`
- Files scanned: {len(files)} (limit {args.max_files})
- Terms from change request: {", ".join(terms) if terms else "none"}
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate an IMPLEMENT-GUIDE.md for a planned code change.")
    parser.add_argument("--repo", default=".", help="Repository root or path inside the repository.")
    parser.add_argument("--change", default="planned change", help="Short description of the desired change.")
    parser.add_argument("--target", action="append", default=[], help="Target file/symbol/module. Repeat for multiple targets.")
    parser.add_argument("--from-diff", action="store_true", help="Use current git diff paths as targets.")
    parser.add_argument("--output", default=None, help="Output markdown path. Defaults to docs/guides/change-<slug>-guide.md.")
    parser.add_argument("--max-files", type=int, default=25_000, help="Maximum files to scan.")
    parser.add_argument("--inferred-target-limit", type=int, default=12, help="Maximum inferred targets from change terms.")
    parser.add_argument("--consumer-limit", type=int, default=80, help="Maximum consumer rows.")
    parser.add_argument("--test-limit", type=int, default=40, help="Maximum test rows.")
    parser.add_argument("--doc-limit", type=int, default=60, help="Maximum related docs rows.")
    parser.add_argument("--risk-limit", type=int, default=60, help="Maximum risk rows.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = find_git_root(Path(args.repo).resolve())
    files = iter_files(root, args.max_files)

    raw_targets = list(args.target)
    if args.from_diff:
        raw_targets.extend(git_diff_targets(root))
    inferred = False
    targets = normalize_targets(root, raw_targets)
    if not targets:
        inferred = True
        targets = infer_targets_from_terms(files, terms_from_change(args.change), args.inferred_target_limit)

    output = Path(args.output).resolve() if args.output else root / "docs" / "guides" / f"change-{slugify(args.change)}-guide.md"
    report = build_report(root, args.change, targets, inferred, files, args)
    existing = read_text(output) if output.exists() else ""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(update_managed_block(existing, report, f"Implementation Guide: `{args.change}`", f"Change: `{args.change}`"), encoding="utf-8")
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
