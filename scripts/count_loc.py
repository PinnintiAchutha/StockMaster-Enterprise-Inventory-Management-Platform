"""LOC verification script for StockMaster.

Counts meaningful lines of code (non-blank, non-comment lines) separately
for application code and test code.
"""

from __future__ import annotations

import ast
import os
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
APP_DIRS = ["stockmaster", "scripts", "alembic"]
TEST_DIRS = ["tests"]
EXTENSIONS = {".py", ".css", ".html", ".js"}
SKIP_DIRS = {"__pycache__", ".git", ".venv", "venv", ".mypy_cache", ".ruff_cache", ".pytest_cache"}


@dataclass
class FileStats:
    """Line statistics for a single source file."""

    path: str
    total_lines: int
    blank_lines: int
    comment_lines: int
    meaningful_lines: int


def count_python_meaningful_lines(content: str) -> tuple[int, int, int, int]:
    """Count total, blank, comment/docstring, and meaningful lines in Python code."""
    lines = content.splitlines()
    total = len(lines)
    blank = sum(1 for line in lines if not line.strip())

    docstring_lines: set[int] = set()
    try:
        tree = ast.parse(content)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if (
                    node.body
                    and isinstance(node.body[0], ast.Expr)
                    and isinstance(node.body[0].value, ast.Constant)
                    and isinstance(node.body[0].value.value, str)
                ):
                    doc_node = node.body[0]
                    if hasattr(doc_node, "lineno") and hasattr(doc_node, "end_lineno"):
                        for ln in range(doc_node.lineno, (doc_node.end_lineno or doc_node.lineno) + 1):
                            docstring_lines.add(ln)
    except SyntaxError:
        pass

    comment_or_doc = 0
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#") or idx in docstring_lines:
            comment_or_doc += 1

    meaningful = max(0, total - blank - comment_or_doc)
    return total, blank, comment_or_doc, meaningful


def count_generic_meaningful_lines(content: str) -> tuple[int, int, int, int]:
    """Count lines for non-Python text files."""
    lines = content.splitlines()
    total = len(lines)
    blank = sum(1 for line in lines if not line.strip())
    comments = sum(1 for line in lines if line.strip().startswith(("//", "/*", "*", "<!--")))
    meaningful = max(0, total - blank - comments)
    return total, blank, comments, meaningful


def scan_directories(directories: list[str]) -> list[FileStats]:
    """Scan directories and collect file line statistics."""
    results: list[FileStats] = []
    for rel_dir in directories:
        target = ROOT_DIR / rel_dir
        if not target.exists():
            continue
        for root, dirs, files in os.walk(target):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for fname in sorted(files):
                fpath = Path(root) / fname
                if fpath.suffix not in EXTENSIONS:
                    continue
                content = fpath.read_text(encoding="utf-8", errors="ignore")
                if fpath.suffix == ".py":
                    total, blank, comments, meaningful = count_python_meaningful_lines(content)
                else:
                    total, blank, comments, meaningful = count_generic_meaningful_lines(content)
                results.append(
                    FileStats(
                        path=str(fpath.relative_to(ROOT_DIR)),
                        total_lines=total,
                        blank_lines=blank,
                        comment_lines=comments,
                        meaningful_lines=meaningful,
                    )
                )
    return results


def main() -> None:
    """Print LOC breakdown for application and test code."""
    app_stats = scan_directories(APP_DIRS)
    test_stats = scan_directories(TEST_DIRS)

    app_meaningful = sum(s.meaningful_lines for s in app_stats)
    app_total = sum(s.total_lines for s in app_stats)
    test_meaningful = sum(s.meaningful_lines for s in test_stats)
    test_total = sum(s.total_lines for s in test_stats)

    print("=== StockMaster LOC Report ===")
    print(f"Application files : {len(app_stats)}")
    print(f"Application total : {app_total:,} lines")
    print(f"Application LOC   : {app_meaningful:,} meaningful lines")
    print(f"Test files        : {len(test_stats)}")
    print(f"Test total        : {test_total:,} lines")
    print(f"Test LOC          : {test_meaningful:,} meaningful lines")
    print(f"Combined LOC      : {app_meaningful + test_meaningful:,} meaningful lines")


if __name__ == "__main__":
    main()
