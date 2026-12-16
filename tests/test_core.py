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
    
