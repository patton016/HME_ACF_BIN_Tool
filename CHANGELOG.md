# Changelog

All notable changes to the HME ACF/BIN Tool will be documented in this file.

## [V1.3] - 2026-07-11

### Fixed
- ACF 文件头预览区现在正确保留输入 ACF 文件中的原始 GENERATOR 信息，不再被模板值覆盖（包括用户更改 DEVICE_NAME 的场景）
- 仅输出 ACF 时，自动保存合并后的 BIN 文件到输出目录（日志标记为"保存合并后 BIN"）

### Changed
- GENERATOR 模板从 `"HME ACF/BIN Tool, {date}"`（含日期）改为固定值 `"HME ACF/BIN Tool V1.3"`（仅输入均为 BIN 时使用）
- 运行日志中所有文件路径统一使用 `/` 分隔符

## [V1.2] - 2026-07-11

### Added
- 新增 BIN（PS）输出格式，勾选后额外生成 `输出文件名_ps.bin`
- 原 "BIN" 复选框更名为 "BIN（AS）"
- 新增 H1D03 器件特殊格式识别（无 AS 同步头，直接以 0x5A 打头）
- ACF 输入文件通过 DEVICE_NAME 自动判断 H1D03 上下文
- BIN 输入文件在 ACF 输出 + H1D03 器件确认后切换为 H1D03 识别策略
- 标准格式识别末尾增加 0x5A 打头兜底检测，独立 BIN 文件也能自动识别 H1D03 格式
- 格式信息（AS/PS、Flash 传输模式、压缩模式、文件大小）根据 H1D03 上下文动态刷新

### Changed
- 输出格式顺序调整为 ACF → BIN（AS）→ BIN（PS）
- PS 同步头后 word0 提取完整 fm/cm 信息
- H1D03 器件 BIN(PS) 输出为插入 PS 同步头（非替换）
- 输出位置路径默认跟随输入文件，用户手动指定后锁定
- `使用说明.txt` 更名为 `README.md`，`设计说明.md` 更名为 `设计报告.md`
- 合并 `设计总结_v4.1.md` 到 `任务总结.md`