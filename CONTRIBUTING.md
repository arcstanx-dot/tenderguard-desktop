# Contributing

Thanks for helping improve TenderGuard Desktop.

## Ground rules

- **Never attach real tender/bid documents** to issues or PRs. Use
  synthetic or fully desensitized samples only — these files are
  commercially sensitive.
- The GUI is a thin shell over the
  [TenderGuard-CN](https://github.com/arcstanx-dot/tenderguard-cn)
  engine. Checking-rule bugs belong in the engine repo; window, layout
  and workflow issues belong here.
- Keep the honesty rule: incomplete coverage must stay visible in the
  UI; never present "not detected" as "absent" or "passed".

## Development

```bash
git clone https://github.com/arcstanx-dot/tenderguard-desktop.git
cd tenderguard-desktop
pip install -e ".[all,dev]"  # dev extra provides pytest; GUI also needs Tkinter (Linux: sudo apt install python3-tk)
python -m pytest tests -q
tenderguard-desktop
```

Please include a regression test for logic changes and a screenshot for
UI changes.
