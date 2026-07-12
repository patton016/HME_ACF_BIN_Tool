# Contributing to HME ACF/BIN Tool

感谢你对本项目的关注。以下是参与贡献的指南。

## 行为准则

- 保持友好、尊重的交流态度
- 接受建设性的代码审查和反馈
- 关注问题本身，不对人

## 如何贡献

### 报告 Bug

在 GitHub Issues 中提交，请包含以下信息：

1. **环境信息**：操作系统及版本、Python 版本（如从源码运行）、或说明使用的是 EXE
2. **复现步骤**：详细描述操作步骤
3. **预期行为**：期望的正确结果
4. **实际行为**：观察到的错误结果
5. **截图或日志**：如有可能，附上软件运行日志（点击"清空日志"旁的复制按钮）或界面截图
6. **样例文件**：如涉及特定器件或文件格式问题，请说明器件型号，必要时提供脱敏后的样例文件

### 提交功能建议

在 GitHub Issues 中提交，请描述：

1. **使用场景**：当前缺少什么功能，为什么需要
2. **期望行为**：建议的实现方式和交互逻辑
3. **器件信息**：如涉及新器件支持，请提供器件型号和 ACF/BIN 码流格式说明

### 提交代码修改（Pull Request）

1. **Fork** 本仓库并创建特性分支（`git checkout -b feature/your-feature`）
2. **编码规范**：
   - Python 源码使用 UTF-8 编码
   - 遵循现有代码风格（4 空格缩进、中文注释）
   - GUI 文本使用中文
3. **测试**：
   - 修改后运行 `python -c "import py_compile; py_compile.compile('bin/acfmerge_gui.py', doraise=True)"` 确保语法正确
   - 使用 `samples/` 目录下的样例文件进行功能验证
   - 如修改涉及 H1D03 器件，使用 `samples/H1D03N0C144/` 下的文件额外验证
4. **文档**：
   - 如修改了用户可见行为，同步更新 `README.md`
   - 版本号变更需同步更新 `README.md`、`设计报告.md`、`任务总结.md`、`CHANGELOG.md`
   - `CHANGELOG.md` 遵循 [Keep a Changelog](https://keepachangelog.com/) 格式
5. **提交信息**：使用清晰、简洁的提交信息，格式参考 `git log`
6. **打包**：如需更新 EXE，运行 `python -m PyInstaller --onefile --windowed --name HME_ACF_BIN_Tool bin/acfmerge_gui.py`

## 项目结构

```
HME_ACF_BIN_Tool/
├── HME_ACF_BIN_Tool.exe   # Windows 可执行文件
├── README.md               # 用户操作手册
├── CHANGELOG.md            # 版本变更日志
├── CONTRIBUTING.md         # 本文件
├── 设计报告.md              # 软件设计文档
├── 任务总结.md              # AI 编程规范与经验教训
├── config/                 # 配置文件目录
├── bin/                    # 源码和命令行脚本
│   ├── acfmerge_gui.py     # GUI 源码（主程序）
│   ├── acfmerge.py         # ACF 合并为 ACF
│   ├── acfmerge_to_bin.py  # ACF 合并为 BIN
│   └── binmerge.py         # BIN 合并为 BIN
└── samples/                # 各器件样例文件
    ├── H1C02N3Q32/
    ├── H1D03N0C144/
    ├── H7P20N0V213/
    └── P2P50N0V324/
```

## 版本号规则

遵循 [语义化版本](https://semver.org/lang/zh-CN/)：

- **主版本号**：不兼容的 API 或文件格式变更
- **次版本号**：向后兼容的功能新增
- **修订号**：向后兼容的问题修复

## 许可

本软件为个人非盈利性开源作品。详见 `README.md` 中的免责声明。