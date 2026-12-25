# Changelog

## 0.2.0 — 2026-12-23

- New 「导出 CSV 清单」: export the findings as a CSV checklist (one
  row per finding, UTF-8 with BOM for Excel) so fixes can be split
  across the bid team, alongside the existing HTML report. Same
  safeguards as HTML export (extension never silently rewritten,
  atomic write, readable errors). CSV export needs engine
  `tenderguard-cn >= 0.4.3`; on an older engine it says so plainly
  instead of crashing (everything else still works on >= 0.4.0).
- 4 new tests (22 total).
- Audit fixes: changing input files or a failed run now invalidates the
  previous result (no more exporting a stale report); export refuses
  non-HTML extensions instead of silently rewriting them (which could
  overwrite an unconfirmed target), writes atomically, and reports I/O
  failures as readable errors; engine warnings, per-file parse messages,
  skipped rules and rejection-clause counts are shown in the summary;
  exporting no longer erases the coverage caveat from the status line;
  checks run on a worker thread with a busy state instead of freezing
  the window; missing Tkinter now produces install guidance instead of
  a traceback; detail pane is read-only with scrollbars.
- Audit-fix round took the suite from 6 to 18 tests (22 with the CSV export above).

## 0.1.0 — 2026-12-17

- Initial release: offline Tkinter GUI over the TenderGuard-CN engine
  (>= 0.4.0). Tender-vs-bid comparison, single-document check, built-in
  fictional demo, severity-grouped findings with detail view, local HTML
  report export.
- Incomplete extraction coverage is shown explicitly ("not detected" is
  never shown as "absent").
- 6 automated tests for the core logic layer (18 after the audit fixes above).
