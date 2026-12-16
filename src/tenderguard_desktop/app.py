"""Tkinter GUI shell over core.py. Offline; files never leave the machine."""
from __future__ import annotations

import sys

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .core import (
    SUPPORTED_SUFFIXES,
    CheckOutcome,
    DesktopError,
    export_html,
    run_compare,
    run_demo,
    run_single,
)

FILE_TYPES = [("招投标文件", " ".join(f"*{s}" for s in SUPPORTED_SUFFIXES)), ("所有文件", "*.*")]


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("TenderGuard Desktop — 离线标书检查")
        self.geometry("920x620")
        self.minsize(760, 480)
        self.outcome: CheckOutcome | None = None
        self.tender_var = tk.StringVar()
        self.bid_var = tk.StringVar()
        self.status_var = tk.StringVar(value="选择招标与投标文件后点「开始对照检查」，或先点「内置演示」。")
        self._file_row(0, "招标文件", self.tender_var)
        self._file_row(1, "投标文件", self.bid_var)
        bar = ttk.Frame(self)
        bar.grid(row=2, column=0, columnspan=3, sticky="ew", padx=10, pady=8)
        ttk.Button(bar, text="开始对照检查", command=self._compare).pack(side="left", padx=4)
        ttk.Button(bar, text="单文件检查（投标）", command=self._single).pack(side="left", padx=4)
        ttk.Button(bar, text="内置演示", command=self._demo).pack(side="left", padx=4)
        ttk.Button(bar, text="导出 HTML 报告", command=self._export).pack(side="left", padx=4)
        ttk.Label(self, textvariable=self.status_var, wraplength=880).grid(
            row=3, column=0, columnspan=3, sticky="w", padx=10)
            cols = ("severity", "rule", "title", "detail")
            self.tree = ttk.Treeview(self, columns=cols, show="headings")
                for col, text, width in [("severity", "级别", 70), ("rule", "规则", 90),
                                              ("title", "问题", 240), ("detail", "详情", 480)]:
                                          self.tree.heading(col, text=text)
                                              self.tree.column(col, width=width, anchor="w")
                                          self.tree.grid(row=4, column=0, columnspan=3, sticky="nsew", padx=10, pady=8)
                                          self.rowconfigure(4, weight=1)
                                          self.columnconfigure(1, weight=1)
                                          self.tree.bind("<<TreeviewSelect>>", self._show_detail)
                                          self.detail = tk.Text(self, height=5, wrap="word")
                                          self.detail.grid(row=5, column=0, columnspan=3, sticky="ew", padx=10, pady=(0, 10))

    def _file_row(self, row: int, label: str, var: tk.StringVar) -> None:
        ttk.Label(self, text=label).grid(row=row, column=0, sticky="w", padx=10, pady=6)
        ttk.Entry(self, textvariable=var).grid(row=row, column=1, sticky="ew", pady=6)
        ttk.Button(self, text="选择…", command=lambda: self._pick(var)).grid(
            row=row, column=2, padx=10, pady=6)

    def _pick(self, var: tk.StringVar) -> None:
        path = filedialog.askopenfilename(filetypes=FILE_TYPES)
        if path:
            var.set(path)

    def _run(self, fn) -> None:
        try:
            self.outcome = fn()
            except DesktopError as exc:
            messagebox.showwarning("TenderGuard", str(exc))
            return
        self.status_var.set(
            f"{self.outcome.summary_text}（引擎 tenderguard-cn {self.outcome.engine_version}，本地离线）")
        self.tree.delete(*self.tree.get_children())
        for r in self.outcome.rows:
            self.tree.insert("", "end", values=(r.severity_label, r.rule_id, r.title, r.detail))
        if not self.outcome.rows:
            self.detail.delete("1.0", "end")
            self.detail.insert("end", "未检出问题。注意：未检出≠没有问题，扫描件/图片页请人工复核。")

    def _compare(self) -> None:
        self._run(lambda: run_compare(self.tender_var.get(), self.bid_var.get()))

    def _single(self) -> None:
        self._run(lambda: run_single(self.bid_var.get() or self.tender_var.get()))

    def _demo(self) -> None:
        self._run(run_demo)

    def _export(self) -> None:
        if self.outcome is None:
            messagebox.showwarning("TenderGuard", "先运行一次检查。")
            return
        dest = filedialog.asksaveasfilename(defaultextension=".html",
                                            filetypes=[("HTML 报告", "*.html")])
        if not dest:
            return
        try:
            path = export_html(self.outcome, dest)
        except DesktopError as exc:
            messagebox.showwarning("TenderGuard", str(exc))
            return
        self.status_var.set(f"报告已导出：{path}")

    def _show_detail(self, _event=None) -> None:
        sel = self.tree.selection()
        if not sel or self.outcome is None:
            return
        row = self.outcome.rows[self.tree.index(sel[0])]
        self.detail.delete("1.0", "end")
        self.detail.insert("end", f"【{row.severity_label}】{row.title}\n{row.detail}\n建议：{row.suggestion}")


def main() -> int:
    try:
        App().mainloop()
    except tk.TclError as exc:
        print(f"无法打开图形界面（{exc}）。请在有桌面显示的环境运行；"
              "无显示环境可用 tenderguard 命令行版。", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
    
