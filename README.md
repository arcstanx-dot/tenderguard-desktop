# TenderGuard Desktop

[![CI](https://github.com/arcstanx-dot/tenderguard-desktop/actions/workflows/ci.yml/badge.svg)](https://github.com/arcstanx-dot/tenderguard-desktop/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-0D9488.svg)](LICENSE)

离线桌面版标书检查：给不写代码的标书从业者用的图形界面。选招标文件、选投标文件、一键对照检查、看风险列表、导出 HTML 报告。**文件不上传、不联网**，检查引擎是 [TenderGuard-CN](https://github.com/arcstanx-dot/tenderguard-cn)（`pip install tenderguard-cn`）。

> An offline desktop GUI for the TenderGuard-CN engine. Pick a tender file and a bid file, run a cross-document consistency check locally, review findings by severity, and export an HTML report. No uploads, no account, no network.

![TenderGuard Desktop 内置演示：4 条高危发现与详情](assets/demo.png)

*真实截图：内置虚构样例演示（超限价 / 大小写金额 / 工期超期 / 占位符），引擎 tenderguard-cn 0.4.2 本地离线运行。*

## 项目事实 / At a glance

| | |
| --- | --- |
| 版本 Version | 0.1.0（源码安装，未上 PyPI） |
| 引擎 Engine | [TenderGuard-CN](https://github.com/arcstanx-dot/tenderguard-cn) ≥0.4.0（PyPI，207 测试） |
| 测试 Tests | 核心逻辑 18 个自动化测试；GUI 经 Xvfb 虚拟显示冒烟验证，未做 Windows 真机验证 |
| 隐私 Privacy | 全离线，不上传、不联网、无账号 |
| 机器可读摘要 | [`llms.txt`](llms.txt) · [`codemeta.json`](codemeta.json) · [`CITATION.cff`](CITATION.cff) |

## 为什么做这个 / Why

TenderGuard-CN 是命令行工具，标书从业者大多不用终端。这个桌面版把同一套确定性规则（超限价、工期/截止时间不一致、金额大小写、占位符残留等）装进一个窗口：打开窗口、选文件、看结果。（目前需从源码安装运行，尚无双击即用的安装包。）

## 功能 / Features

- 招标 ↔ 投标对照检查（答疑/补遗文件逻辑层已支持，GUI 暂无入口）
- 单文件检查
- 内置虚构演示，一键看效果
- 结果按高危/提醒/关注分级，点选看详情与修改建议
- 导出本地 HTML 报告
- 支持 TXT / Markdown / CSV；PDF / DOCX / XLSX 需装对应 extras
- 显示引擎版本；覆盖不完整会明示「未检出≠缺失」

## 安装与运行 / Install & run

桌面版尚未发布到 PyPI，目前从源码安装（引擎 `tenderguard-cn` 已在 PyPI）。前提：Python ≥3.10 且带 Tkinter 图形库（Windows/macOS 官方 Python 自带；Linux 需另装系统包，如 `sudo apt install python3-tk`），并在有桌面显示的环境运行：

```bash
git clone https://github.com/arcstanx-dot/tenderguard-desktop.git
cd tenderguard-desktop
pip install -e ".[all]"   # 含 PDF/DOCX/XLSX 解析
tenderguard-desktop        # 或 python -m tenderguard_desktop
```

Windows 打包（PyInstaller，未实测，需自行验证）：

```bash
pip install pyinstaller
pyinstaller --windowed --name TenderGuardDesktop --paths src launcher.py
```

## 边界 / Limits

- 确定性规则检查，不是 AI 审标；不能替代人工复核。
- 扫描件/图片页无文字层时无法可靠检查，报告会标注覆盖状态。
- 「未检出」不等于「没有问题」。

## 开发 / Development

逻辑层 `src/tenderguard_desktop/core.py` 无 GUI 依赖，可独立测试（需先装引擎与 pytest，`dev` 依赖组含 pytest）：

```bash
pip install -e ".[all,dev]"
python -m pytest tests -q
```

## License

MIT. Engine: [tenderguard-cn](https://github.com/arcstanx-dot/tenderguard-cn) (MIT).
