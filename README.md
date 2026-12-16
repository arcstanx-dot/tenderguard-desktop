# TenderGuard Desktop

离线桌面版标书检查：给不写代码的标书从业者用的图形界面。选招标文件、选投标文件、一键对照检查、看风险列表、导出 HTML 报告。**文件不上传、不联网**，检查引擎是 [TenderGuard-CN](https://github.com/arcstanx-dot/tenderguard-cn)（`pip install tenderguard-cn`）。

> An offline desktop GUI for the TenderGuard-CN engine. Pick a tender file and a bid file, run a cross-document consistency check locally, review findings by severity, and export an HTML report. No uploads, no account, no network.

## 为什么做这个 / Why

TenderGuard-CN 是命令行工具，标书从业者大多不用终端。这个桌面版把同一套确定性规则（超限价、工期/截止时间不一致、金额大小写、占位符残留等）装进一个窗口：双击、选文件、看结果。

## 功能 / Features

- 招标 ↔ 投标对照检查（可选答疑/补遗文件，逻辑层已支持）
- 单文件检查
- 内置虚构演示，一键看效果
- 结果按高危/提醒/关注分级，点选看详情与修改建议
- 导出本地 HTML 报告
- 支持 TXT / Markdown / CSV；PDF / DOCX / XLSX 需装对应 extras
- 显示引擎版本；覆盖不完整会明示「未检出≠缺失」

## 安装与运行 / Install & run

桌面版尚未发布到 PyPI，目前从源码安装（引擎 `tenderguard-cn` 已在 PyPI）：

```bash
git clone https://github.com/arcstanx-dot/tenderguard-desktop.git
cd tenderguard-desktop
pip install -e ".[all]"
tenderguard-desktop
```

Windows 打包（PyInstaller）：

```bash
pip install pyinstaller
pyinstaller --windowed --name TenderGuardDesktop --paths src launcher.py
```

## 边界 / Limits

- 确定性规则检查，不是 AI 审标；不能替代人工复核。
- 扫描件/图片页无文字层时无法可靠检查，报告会标注覆盖状态。
- 「未检出」不等于「没有问题」。

## 开发 / Development

逻辑层 `src/tenderguard_desktop/core.py` 无 GUI 依赖，可独立测试：

```bash
PYTHONPATH=src pytest tests -q
```

## License

MIT. Engine: [tenderguard-cn](https://github.com/arcstanx-dot/tenderguard-cn) (MIT).
