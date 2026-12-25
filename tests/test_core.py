"""Logic-layer tests (no display needed)."""
import pytest

from tenderguard_desktop.core import (
    DesktopError,
    export_html,
    run_compare,
    run_demo,
    run_single,
    validate_file,
)

TENDER = """# 招标文件（虚构）
最高限价：120万元
工期要求：90天
投标截止时间：2027年1月10日09时30分
"""
BID_OVER = """# 投标文件（虚构）
投标总价：1250000元
工期：90天
"""


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_validate_missing_and_bad_suffix(tmp_path):
    with pytest.raises(DesktopError):
        validate_file("", "招标")
    with pytest.raises(DesktopError):
        validate_file(tmp_path / "nope.md", "招标")
    bad = _write(tmp_path, "x.exe", "hi")
    with pytest.raises(DesktopError):
        validate_file(bad, "招标")


def test_compare_flags_over_cap(tmp_path):
    outcome = run_compare(_write(tmp_path, "t.md", TENDER),
                          _write(tmp_path, "b.md", BID_OVER))
    assert outcome.mode == "compare"
    assert any(r.severity == "high" for r in outcome.rows)
    assert "高危" in outcome.summary_text
    # rows sorted high-first
    assert outcome.rows[0].severity == "high"


def test_single_and_demo(tmp_path):
    single = run_single(_write(tmp_path, "b.md", BID_OVER))
    assert single.mode == "single"
    demo = run_demo()
    assert demo.mode == "demo"
    assert demo.rows  # seeded problems must surface
    assert demo.engine_version


def test_export_html(tmp_path):
    outcome = run_demo()
    dest = export_html(outcome, tmp_path / "report")
    assert dest.suffix == ".html"
    html = dest.read_text(encoding="utf-8")
    assert "<html" in html.lower()
    with pytest.raises(DesktopError):
        from tenderguard_desktop.core import CheckOutcome
        export_html(CheckOutcome("demo", ""), tmp_path / "x.html")


def test_export_html_rejects_directory(tmp_path):
    with pytest.raises(DesktopError):
        export_html(run_demo(), tmp_path)


def test_main_headless_returns_2_not_traceback(monkeypatch, capsys):
    import tkinter as tk

    from tenderguard_desktop import app

    def boom():
        raise tk.TclError("no display name and no $DISPLAY environment variable")

    monkeypatch.setattr(app, "App", boom)
    assert app.main() == 2
    assert "无法打开图形界面" in capsys.readouterr().err


def test_validate_strips_whitespace_and_rejects_directory(tmp_path):
    p = _write(tmp_path, "b.md", BID_OVER)
    assert validate_file(f"  {p}  ", "投标") == p
    with pytest.raises(DesktopError, match="文件夹"):
        validate_file(tmp_path, "投标")


def test_validate_unknown_home_user_is_desktop_error():
    # expanduser("~nosuchuser/...") raises RuntimeError; it must not
    # escape as a raw traceback in the GUI.
    with pytest.raises(DesktopError):
        validate_file("~nosuchuser99999/bid.md", "投标")


def test_compare_rejects_same_file_both_sides(tmp_path):
    p = _write(tmp_path, "same.md", BID_OVER)
    with pytest.raises(DesktopError, match="同一个文件"):
        run_compare(p, p)


def test_compare_with_amendment(tmp_path):
    amend = _write(tmp_path, "a.md", "答疑：最高限价调整为130万元。\n")
    outcome = run_compare(_write(tmp_path, "t.md", TENDER),
                          _write(tmp_path, "b.md", BID_OVER),
                          amendments=[amend])
    assert outcome.mode == "compare"


def test_export_rejects_non_html_suffix_without_clobbering(tmp_path):
    # The save dialog confirms overwrite for the typed path only;
    # rewriting report.txt -> report.html could silently destroy an
    # existing report.html the user never agreed to replace.
    victim = tmp_path / "report.html"
    victim.write_text("IMPORTANT", encoding="utf-8")
    with pytest.raises(DesktopError, match="HTML"):
        export_html(run_demo(), tmp_path / "report.txt")
    assert victim.read_text(encoding="utf-8") == "IMPORTANT"


def test_export_io_failure_is_desktop_error(tmp_path):
    blocker = _write(tmp_path, "blocker.md", "x")
    with pytest.raises(DesktopError, match="导出失败"):
        export_html(run_demo(), blocker / "report.html")


def test_export_overwrite_leaves_no_temp_files(tmp_path):
    dest = tmp_path / "report.html"
    dest.write_text("old", encoding="utf-8")
    export_html(run_demo(), dest)
    assert "old" != dest.read_text(encoding="utf-8")
    assert list(tmp_path.glob("*.tmp")) == []


def test_export_html_for_compare_and_single(tmp_path):
    compare = run_compare(_write(tmp_path, "t.md", TENDER),
                          _write(tmp_path, "b.md", BID_OVER))
    assert "<html" in export_html(
        compare, tmp_path / "c.html").read_text(encoding="utf-8").lower()
    single = run_single(_write(tmp_path, "b2.md", BID_OVER))
    assert "<html" in export_html(
        single, tmp_path / "s.html").read_text(encoding="utf-8").lower()


def test_summary_surfaces_warnings_parse_and_rejection():
    from tenderguard_desktop.core import _summary_text

    result = {
        "summary": {"high": 0, "warning": 0, "notice": 0, "consistent": 1,
                    "inconsistent": 0, "not_extracted": 2, "not_checked": 0,
                    "rejection_clauses": 3, "coverage_status": "partial"},
        "coverage_status": "partial",
        "warnings": ["疑似两个文件传反了"],
        "tender": {"parse_status": {"status": "ok", "message": None}},
        "bid": {"parse_status": {"status": "partial",
                                 "message": "疑似扫描件，未检查完整"}},
        "amendments": [],
    }
    text = _summary_text(result, "compare")
    assert "废标/否决条款 3 条" in text
    assert "疑似两个文件传反了" in text
    assert "投标文件：疑似扫描件" in text
    assert "覆盖不完整" in text


def test_single_summary_shows_role_and_skipped_rules(tmp_path):
    outcome = run_single(_write(tmp_path, "t.md", TENDER))
    assert "文档角色" in outcome.summary_text


def test_rows_coerce_none_fields():
    from tenderguard_desktop.core import _rows

    rows = _rows({"findings": [{"severity": None, "title": None,
                                "detail": None, "suggestion": None}]})
    assert rows[0].severity == "notice"
    assert rows[0].title == "" and rows[0].detail == ""


def test_main_without_tkinter_returns_2(monkeypatch, capsys):
    from tenderguard_desktop import app

    monkeypatch.setattr(app, "tk", None)
    assert app.main() == 2
    assert "Tkinter" in capsys.readouterr().err


def test_export_csv_demo_checklist(tmp_path):
    import csv
    import io

    from tenderguard_desktop.core import export_csv

    dest = export_csv(run_demo(), tmp_path / "清单")
    assert dest.suffix == ".csv"
    raw = dest.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # BOM: Excel reads Chinese
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    assert len(rows) == 4
    assert {r["rule_id"] for r in rows} >= {"TG-A002", "TG-A001"}
    assert all(r["evidence"] for r in rows)


def test_export_csv_rejects_non_csv_without_clobbering(tmp_path):
    from tenderguard_desktop.core import export_csv

    victim = tmp_path / "report.csv"
    victim.write_text("IMPORTANT", encoding="utf-8")
    with pytest.raises(DesktopError, match="CSV"):
        export_csv(run_demo(), tmp_path / "report.txt")
    assert victim.read_text(encoding="utf-8") == "IMPORTANT"
    with pytest.raises(DesktopError):
        from tenderguard_desktop.core import CheckOutcome
        export_csv(CheckOutcome("demo", ""), tmp_path / "x.csv")


def test_export_csv_old_engine_is_readable_error(tmp_path, monkeypatch):
    # Engines before 0.4.3 have no csv_report module; the GUI must say
    # so plainly instead of crashing with ImportError.
    import sys

    from tenderguard_desktop.core import export_csv

    monkeypatch.setitem(sys.modules, "tenderguard.csv_report", None)
    with pytest.raises(DesktopError, match="0.4.3"):
        export_csv(run_demo(), tmp_path / "x.csv")


def test_export_csv_single_and_compare(tmp_path):
    from tenderguard_desktop.core import export_csv

    compare = run_compare(_write(tmp_path, "t.md", TENDER),
                          _write(tmp_path, "b.md", BID_OVER))
    assert "TG-A002" in export_csv(
        compare, tmp_path / "c.csv").read_text(encoding="utf-8-sig")
    single = run_single(_write(tmp_path, "b2.md", BID_OVER))
    assert export_csv(single, tmp_path / "s.csv").exists()
