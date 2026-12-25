"""Tkinter GUI shell over core.py. Offline; files never leave the machine."""
from __future__ import annotations

import queue
import sys
import threading
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError as _tk_import_error:  # no system Tk (common on Linux)
    tk = None  # type: ignore[assignment]
    filedialog = messagebox = ttk = None  # type: ignore[assignment]
else:
    _tk_import_error = None

from .core import (
    SUPPORTED_SUFFIXES,
    CheckOutcome,
    DesktopError,
    export_csv,
    export_html,
    run_compare,
    run_demo,
    run_single,
)

FILE_TYPES = [("招投标文件", " ".join(f"*{s}" for s in SUPPORTED_SUFFIXES)), ("所有文件", "*.*")]


if tk is not None:

    class App(tk.Tk):
        def __init__(self) -> None:
            super().__init__()
            self.title("TenderGuard Desktop — 离线标书检查")
            self.geometry("920x620")
            self.minsize(760, 480)
            self.outcome: CheckOutcome | None = None
            self._result_status = ""
            self._generation = 0  # bumped when inputs change / new run starts
            self._busy = False
            self._queue: queue.Queue = queue.Queue()
            self.tender_var = tk.StringVar()
            self.bid_var = tk.StringVar()
            self.status_var = tk.StringVar(
                value="选择招标与投标文件后点「开始对照检查」，或先点「内置演示」。")
            self._file_row(0, "招标文件", self.tender_var)
            self._file_row(1, "投标文件", self.bid_var)
            # Any input change invalidates the previous result: exporting
            # must never silently write a report for different files
            # than the ones now shown in the window.
            self.tender_var.trace_add("write", self._on_input_changed)
            self.bid_var.trace_add("write", self._on_input_changed)
            bar = ttk.Frame(self)
            bar.grid(row=2, column=0, columnspan=4, sticky="ew", padx=10, pady=8)
            self._buttons = []
            for text, cmd in [("开始对照检查", self._compare),
                              ("单文件检查", self._single),
                              ("内置演示", self._demo),
                              ("导出 HTML 报告", lambda: self._export("html")),
                              ("导出 CSV 清单", lambda: self._export("csv"))]:
                btn = ttk.Button(bar, text=text, command=cmd)
                btn.pack(side="left", padx=4)
                self._buttons.append(btn)
            self._export_btns = self._buttons[-2:]
            for btn in self._export_btns:
                btn.state(["disabled"])
            ttk.Label(self, textvariable=self.status_var, wraplength=880).grid(
                row=3, column=0, columnspan=4, sticky="w", padx=10)
            cols = ("severity", "rule", "title", "detail")
            self.tree = ttk.Treeview(self, columns=cols, show="headings")
            for col, text, width in [("severity", "级别", 70), ("rule", "规则", 90),
                                     ("title", "问题", 240), ("detail", "详情", 480)]:
                self.tree.heading(col, text=text)
                self.tree.column(col, width=width, anchor="w")
            self.tree.grid(row=4, column=0, columnspan=3, sticky="nsew", padx=(10, 0), pady=8)
            tree_scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
            tree_scroll.grid(row=4, column=3, sticky="ns", pady=8, padx=(0, 10))
            self.tree.configure(yscrollcommand=tree_scroll.set)
            self.rowconfigure(4, weight=1)
            self.columnconfigure(1, weight=1)
            self.tree.bind("<<TreeviewSelect>>", self._show_detail)
            self.detail = tk.Text(self, height=5, wrap="word", state="disabled")
            self.detail.grid(row=5, column=0, columnspan=3, sticky="ew",
                             padx=(10, 0), pady=(0, 10))
            detail_scroll = ttk.Scrollbar(self, orient="vertical", command=self.detail.yview)
            detail_scroll.grid(row=5, column=3, sticky="ns", pady=(0, 10), padx=(0, 10))
            self.detail.configure(yscrollcommand=detail_scroll.set)
            self.after(100, self._poll_queue)

        def _file_row(self, row: int, label: str, var: tk.StringVar) -> None:
            ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=10, pady=6)
            ttk.Entry(self, textvariable=var).grid(row=row, column=1, sticky="ew", pady=6)
            ttk.Button(self, text="选择…", command=lambda: self._pick(var)).grid(
                row=row, column=2, padx=10, pady=6)

        def _pick(self, var: tk.StringVar) -> None:
            path = filedialog.askopenfilename(filetypes=FILE_TYPES)
            if path:
                var.set(path)

        def _set_detail(self, text: str) -> None:
            # Read-only display: selectable/copyable, but typing must not
            # make the screen disagree with the exported report.
            self.detail.configure(state="normal")
            self.detail.delete("1.0", "end")
            self.detail.insert("end", text)
            self.detail.configure(state="disabled")

        def _clear_result(self) -> None:
            self.outcome = None
            self._result_status = ""
            self.tree.delete(*self.tree.get_children())
            self._set_detail("")
            for btn in self._export_btns:
                btn.state(["disabled"])

        def _on_input_changed(self, *_args) -> None:
            self._generation += 1
            if self.outcome is not None:
                self._clear_result()
                self.status_var.set("文件已变更，上次结果已失效，请重新检查。")

        def _set_busy(self, busy: bool) -> None:
            self._busy = busy
            for btn in self._buttons:
                if busy:
                    btn.state(["disabled"])
                else:
                    btn.state(["!disabled"])
            if not busy and self.outcome is None:
                for btn in self._export_btns:
                    btn.state(["disabled"])

        def _run_async(self, fn, on_success, busy_text: str) -> None:
            # Run fn() off the Tk main thread; deliver the result via a
            # queue polled with after(). Parsing a large PDF/DOCX
            # synchronously froze the window with no feedback. A
            # generation counter discards results whose inputs changed
            # while the worker was running.
            if self._busy:
                return
            self._generation += 1
            generation = self._generation
            self._set_busy(True)
            self.status_var.set(busy_text)

            def worker() -> None:
                try:
                    self._queue.put((generation, on_success, fn(), None))
                except Exception as exc:  # DesktopError or unexpected
                    self._queue.put((generation, on_success, None, exc))

            threading.Thread(target=worker, daemon=True).start()

        def _poll_queue(self) -> None:
            try:
                while True:
                    generation, on_success, result, exc = self._queue.get_nowait()
                    self._set_busy(False)
                    if generation != self._generation:
                        # Inputs changed mid-run; result is stale, drop it.
                        self.status_var.set("文件已变更，上次结果已失效，请重新检查。")
                        continue
                    if exc is not None:
                        self._clear_result()
                        message = (str(exc) if isinstance(exc, DesktopError)
                                   else f"检查失败：{exc}")
                        self.status_var.set(message)
                        messagebox.showwarning("TenderGuard", message)
                        continue
                    on_success(result)
            except queue.Empty:
                pass
            self.after(100, self._poll_queue)

        def _show_outcome(self, outcome: CheckOutcome, label: str) -> None:
            self.outcome = outcome
            self._result_status = (
                f"{label}：{outcome.summary_text}"
                f"（引擎 tenderguard-cn {outcome.engine_version}，本地离线）")
            self.status_var.set(self._result_status)
            self.tree.delete(*self.tree.get_children())
            for r in outcome.rows:
                self.tree.insert("", "end",
                                 values=(r.severity_label, r.rule_id, r.title, r.detail))
            for btn in self._export_btns:
                btn.state(["!disabled"])
            if outcome.rows:
                first = self.tree.get_children()[0]
                self.tree.selection_set(first)
                self._show_detail()
            else:
                self._set_detail(
                    "未检出问题。注意：未检出≠没有问题，扫描件/图片页请人工复核。")

        def _compare(self) -> None:
            tender, bid = self.tender_var.get(), self.bid_var.get()
            label = f"对照检查 {Path(tender.strip()).name} ↔ {Path(bid.strip()).name}"
            self._run_async(lambda: run_compare(tender, bid),
                            lambda o: self._show_outcome(o, label),
                            "正在对照检查，请稍候…")

        def _single(self) -> None:
            # Prefer the bid row; fall back to the tender row only when
            # the bid row is empty, and always say which file was checked.
            path = self.bid_var.get().strip() or self.tender_var.get().strip()
            label = f"单文件检查 {Path(path).name}" if path else "单文件检查"
            self._run_async(lambda: run_single(path),
                            lambda o: self._show_outcome(o, label),
                            "正在检查，请稍候…")

        def _demo(self) -> None:
            self._run_async(run_demo,
                            lambda o: self._show_outcome(o, "内置演示（虚构样例）"),
                            "正在运行演示，请稍候…")

        def _export(self, kind: str) -> None:
            if self.outcome is None:
                messagebox.showwarning("TenderGuard", "先运行一次检查。")
                return
            if kind == "csv":
                dest = filedialog.asksaveasfilename(
                    defaultextension=".csv",
                    filetypes=[("CSV 问题清单", "*.csv")])
            else:
                dest = filedialog.asksaveasfilename(
                    defaultextension=".html",
                    filetypes=[("HTML 报告", "*.html")])
            if not dest:
                return
            outcome = self.outcome

            def done(path) -> None:
                # Keep the check summary (incl. coverage caveats) visible;
                # append instead of replacing the status line.
                self.status_var.set(f"{self._result_status}｜报告已导出：{path}")

            exporter = export_csv if kind == "csv" else export_html
            self._run_async(lambda: exporter(outcome, dest), done,
                            "正在导出报告，请稍候…")

        def _show_detail(self, _event=None) -> None:
            sel = self.tree.selection()
            if not sel or self.outcome is None:
                return
            row = self.outcome.rows[self.tree.index(sel[0])]
            self._set_detail(
                f"【{row.severity_label}】{row.title}\n{row.detail}\n建议：{row.suggestion}")

else:

    class App:  # type: ignore[no-redef]
        # Placeholder when Tkinter is unavailable; main() explains.
        def __init__(self) -> None:
            raise RuntimeError("tkinter unavailable")


def main() -> int:
    if tk is None:
        print("无法打开图形界面：当前 Python 没有 Tkinter 图形库"
              f"（{_tk_import_error}）。Linux 请安装系统包（如 "
              "sudo apt install python3-tk）后重试；Windows/macOS 请使用"
              "带 Tcl/Tk 的官方 Python。无图形环境可用 tenderguard 命令行版。",
              file=sys.stderr)
        return 2
    try:
        App().mainloop()
    except tk.TclError as exc:
        # Headless / no-display environment: say so plainly instead of
        # dumping a Tk traceback on the user.
        print(f"无法打开图形界面（{exc}）。请在有桌面显示的环境运行；"
              "无显示环境可用 tenderguard 命令行版。", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
