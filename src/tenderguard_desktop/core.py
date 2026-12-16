"""GUI-free logic layer: run checks, summarise findings, export HTML.

Everything here is testable without a display. The Tkinter app in
``app.py`` is a thin shell over these functions. All processing is
local and offline via the ``tenderguard-cn`` engine.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import tenderguard
from tenderguard import TenderGuardError, check_file, compare_files
from tenderguard.html_report import render_html

SUPPORTED_SUFFIXES = (".txt", ".md", ".markdown", ".csv", ".pdf", ".docx", ".xlsx")
SEVERITY_LABELS = {"high": "高危", "warning": "提醒", "notice": "关注"}
SEVERITY_ORDER = {"high": 0, "warning": 1, "notice": 2}


class DesktopError(Exception):
    """User-facing error (missing file, unsupported type, engine error)."""


@dataclass
class FindingRow:
    severity: str
    severity_label: str
    rule_id: str
    title: str
    detail: str
    suggestion: str


@dataclass
class CheckOutcome:
    mode: str
    summary_text: str
    rows: list[FindingRow] = field(default_factory=list)
    raw: dict = field(default_factory=dict)
    engine_version: str = tenderguard.__version__


def validate_file(path: str | Path, label: str) -> Path:
    p = Path(path).expanduser()
    if not str(path).strip():
        raise DesktopError(f"请先选择{label}文件。")
    if not p.is_file():
        raise DesktopError(f"{label}文件不存在：{p}")
    if p.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise DesktopError(
            f"{label}文件格式不支持（{p.suffix or '无扩展名'}），"
            f"支持：{'、'.join(SUPPORTED_SUFFIXES)}"
        )
    return p


def _rows(result: dict) -> list[FindingRow]:
    rows = [
        FindingRow(
            severity=f.get("severity", "notice"),
            severity_label=SEVERITY_LABELS.get(f.get("severity", ""), f.get("severity", "")),
            rule_id=f.get("rule_id") or f.get("rule") or "",
            title=f.get("title", ""),
            detail=f.get("detail", ""),
            suggestion=f.get("suggestion", ""),
        )
        for f in result.get("findings", [])
    ]
    rows.sort(key=lambda r: SEVERITY_ORDER.get(r.severity, 3))
    return rows


def _summary_text(result: dict, mode: str) -> str:
        s = result.get("summary", {})
        parts = [
        f"高危 {s.get('high', 0)}",
        f"提醒 {s.get('warning', 0)}",
        f"关注 {s.get('notice', 0)}",
    ]
        if mode == "compare":
            parts += [
            f"一致 {s.get('consistent', 0)}",
            f"不一致 {s.get('inconsistent', 0)}",
            f"未检出 {s.get('not_extracted', 0)}",
            f"未检查 {s.get('not_checked', 0)}",
            ]
        coverage = s.get("coverage_status") or result.get("coverage_status")
        if coverage and coverage != "complete":
            parts.append(f"覆盖状态：{coverage}（未检出≠缺失，请人工复核）")
        return " · ".join(parts)


def run_compare(tender_path: str | Path, bid_path: str | Path,
                amendments: list[str | Path] | None = None) -> CheckOutcome:
    tender = validate_file(tender_path, "招标")
    bid = validate_file(bid_path, "投标")
    amend = [validate_file(a, "答疑/补遗") for a in (amendments or [])]
    try:
        result = compare_files(tender, bid, amendments=amend or None)
    except TenderGuardError as exc:
        raise DesktopError(f"检查失败：{exc}") from exc
    return CheckOutcome("compare", _summary_text(result, "compare"), _rows(result), result)


def run_single(path: str | Path) -> CheckOutcome:
    p = validate_file(path, "待检")
    try:
        result = check_file(p)
    except TenderGuardError as exc:
        raise DesktopError(f"检查失败：{exc}") from exc
    return CheckOutcome("single", _summary_text(result, "single"), _rows(result), result)


def run_demo() -> CheckOutcome:
    """Built-in fictional tender/bid pair with seeded problems."""
    from tenderguard.cli import run_demo as engine_demo

    result = engine_demo()
    return CheckOutcome("demo", _summary_text(result, "compare"), _rows(result), result)


def export_html(outcome: CheckOutcome, dest: str | Path) -> Path:
    if not outcome.raw:
        raise DesktopError("还没有检查结果，先运行一次检查。")
    p = Path(dest).expanduser()
    if p.is_dir():
        raise DesktopError(f"导出目标是文件夹，请选择一个 HTML 文件路径：{p}")
    if p.suffix.lower() not in (".html", ".htm"):
        p = p.with_suffix(".html")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_html(outcome.raw), encoding="utf-8")
    return p
            
