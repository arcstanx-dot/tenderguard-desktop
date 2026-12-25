"""GUI-free logic layer: run checks, summarise findings, export reports.

Everything here is testable without a display. The Tkinter app in
``app.py`` is a thin shell over these functions. All processing is
local and offline via the ``tenderguard-cn`` engine.
"""
from __future__ import annotations

import os
import tempfile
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
    mode: str  # "compare" | "single" | "demo"
    summary_text: str
    rows: list[FindingRow] = field(default_factory=list)
    raw: dict = field(default_factory=dict)
    engine_version: str = tenderguard.__version__


def validate_file(path: str | Path, label: str) -> Path:
    text = str(path).strip()
    if not text:
        raise DesktopError(f"请先选择{label}文件。")
    try:
        p = Path(text).expanduser()
        is_dir = p.is_dir()
        is_file = p.is_file()
    except (OSError, RuntimeError) as exc:
        # e.g. "~不存在的用户名/x.md" makes expanduser raise RuntimeError;
        # an unreadable parent directory can make is_file raise OSError.
        # Neither must escape as a raw traceback in the GUI.
        raise DesktopError(f"{label}文件路径无法访问：{text}（{exc}）。请检查路径是否正确。") from exc
    if is_dir:
        raise DesktopError(f"{label}选择的是文件夹，请选择一个文件：{p}")
    if not is_file:
        raise DesktopError(f"{label}文件不存在：{p}")
    if p.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise DesktopError(
            f"{label}文件格式不支持（{p.suffix or '无扩展名'}），"
            f"支持：{'、'.join(SUPPORTED_SUFFIXES)}"
        )
    return p


def _text(value: object) -> str:
    return "" if value is None else str(value)


def _rows(result: dict) -> list[FindingRow]:
    rows = [
        FindingRow(
            severity=_text(f.get("severity")) or "notice",
            severity_label=SEVERITY_LABELS.get(
                _text(f.get("severity")), _text(f.get("severity")) or "关注"),
            rule_id=_text(f.get("rule_id") or f.get("rule")),
            title=_text(f.get("title")),
            detail=_text(f.get("detail")),
            suggestion=_text(f.get("suggestion")),
        )
        for f in result.get("findings") or []
    ]
    rows.sort(key=lambda r: SEVERITY_ORDER.get(r.severity, 3))
    return rows


def _parse_notes(result: dict, mode: str) -> list[str]:
    """Engine parse/coverage caveats that must stay visible in the GUI.

    The generic partial-coverage flag alone does not tell the user which
    file failed to parse or why; the engine already produces those
    messages, so surface them instead of dropping them.
    """
    notes: list[str] = []
    if mode == "single":
        parse = result.get("parse_status") or {}
        if parse.get("message"):
            notes.append(f"⚠ {parse['message']}")
        skipped = result.get("skipped_rules") or []
        if skipped:
            labels = "、".join(_text(s.get("label") or s.get("rule")) for s in skipped)
            notes.append(f"未执行规则：{labels}（不计为通过）")
    else:
        for side, label in (("tender", "招标文件"), ("bid", "投标文件")):
            info = result.get(side) or {}
            parse = info.get("parse_status") or {}
            if parse.get("message"):
                notes.append(f"⚠ {label}：{parse['message']}")
        for info in result.get("amendments") or []:
            parse = info.get("parse_status") or {}
            if parse.get("message"):
                notes.append(f"⚠ 答疑/补遗 {info.get('source', '')}：{parse['message']}")
    for warning in result.get("warnings") or []:
        notes.append(f"⚠ {warning}")
    return notes


def _summary_text(result: dict, mode: str) -> str:
    s = result.get("summary") or {}
    parts = [
        f"高危 {s.get('high', 0)}",
        f"提醒 {s.get('warning', 0)}",
        f"关注 {s.get('notice', 0)}",
    ]
    if mode != "single":
        parts += [
            f"一致 {s.get('consistent', 0)}",
            f"不一致 {s.get('inconsistent', 0)}",
            f"未检出 {s.get('not_extracted', 0)}",
            f"未检查 {s.get('not_checked', 0)}",
        ]
    if s.get("rejection_clauses"):
        parts.append(f"废标/否决条款 {s['rejection_clauses']} 条")
    if mode == "single":
        role = (result.get("role") or {}).get("label")
        if role:
            parts.append(f"文档角色：{role}")
    coverage = s.get("coverage_status") or result.get("coverage_status")
    if coverage and coverage != "complete":
        parts.append("覆盖不完整（partial，未检出≠缺失，请人工复核）")
    parts += _parse_notes(result, mode)
    return " · ".join(parts)


def run_compare(tender_path: str | Path, bid_path: str | Path,
                amendments: list[str | Path] | None = None) -> CheckOutcome:
    tender = validate_file(tender_path, "招标")
    bid = validate_file(bid_path, "投标")
    try:
        same = tender.resolve() == bid.resolve()
    except OSError:
        same = False
    if same:
        raise DesktopError("招标文件和投标文件是同一个文件，请分别选择两个不同的文件。")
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

    try:
        result = engine_demo()
    except TenderGuardError as exc:
        raise DesktopError(f"演示运行失败：{exc}") from exc
    return CheckOutcome("demo", _summary_text(result, "compare"), _rows(result), result)


def _export_report(outcome: CheckOutcome, dest: str | Path, *,
                   kind: str, suffixes: tuple[str, ...], default_suffix: str,
                   render) -> Path:
    """Shared export path: validate, render, atomically replace.

    The extension is never silently rewritten (the save dialog's
    overwrite confirmation covered the typed path, not a rewritten
    one); a missing extension gets ``default_suffix`` appended.
    """
    if not outcome.raw:
        raise DesktopError("还没有检查结果，先运行一次检查。")
    text = str(dest).strip()
    if not text:
        raise DesktopError(f"请先选择报告保存位置（一个 {default_suffix} 文件路径）。")
    try:
        p = Path(text).expanduser()
        is_dir = p.is_dir()
    except (OSError, RuntimeError) as exc:
        raise DesktopError(f"导出路径无法访问：{text}（{exc}）。请换一个保存位置。") from exc
    if is_dir:
        raise DesktopError(f"导出目标是文件夹，请选择一个 {kind} 文件路径：{p}")
    suffix = p.suffix.lower()
    if not suffix:
        p = p.with_name(p.name + default_suffix)
    elif suffix not in suffixes:
        raise DesktopError(
            f"报告只能保存为 {kind} 文件，请把扩展名改成 {default_suffix} 后重试：{p}")
    try:
        content = render(outcome.raw)
    except DesktopError:
        raise
    except TenderGuardError as exc:
        raise DesktopError(f"报告生成失败：{exc}") from exc
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temp file in the same directory, then atomically
        # replace: a failed write (disk full, permission) must not
        # truncate an existing report into an empty/half file.
        fd, tmp_name = tempfile.mkstemp(
            dir=str(p.parent), prefix=p.name + ".", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8-sig" if kind == "CSV" else "utf-8") as fh:
                fh.write(content)
            os.replace(tmp_name, p)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
    except OSError as exc:
        raise DesktopError(
            f"报告导出失败：无法写入 {p}（{exc}）。"
            "请确认该位置可写、文件未被其他程序占用，或换一个保存位置。") from exc
    return p


def export_html(outcome: CheckOutcome, dest: str | Path) -> Path:
    return _export_report(outcome, dest, kind="HTML",
                          suffixes=(".html", ".htm"), default_suffix=".html",
                          render=render_html)


def export_csv(outcome: CheckOutcome, dest: str | Path) -> Path:
    """Export the findings as a CSV checklist (one row per finding).

    For splitting fixes across the bid team in Excel. Written with a
    UTF-8 BOM so Chinese text opens correctly; the file contains
    evidence excerpts, so treat it like the document itself.
    """
    def render(raw: dict) -> str:
        try:
            from tenderguard.csv_report import render_findings_csv
        except ImportError as exc:
            raise DesktopError(
                "CSV 清单导出需要 tenderguard-cn >= 0.4.3，"
                f"当前引擎版本 {tenderguard.__version__}。请升级引擎后重试，"
                "或先导出 HTML 报告。") from exc
        return render_findings_csv(raw)

    return _export_report(outcome, dest, kind="CSV",
                          suffixes=(".csv",), default_suffix=".csv",
                          render=render)
