HME ACF/BIN Tool V1.41 - 使用说明
=====================================

1. 功能概述
-----------
本工具用于 ACF 和 BIN 格式的京微齐力 FPGA 固件码流文件的合并与转换操作，
提供图形界面（GUI）和命令行两种使用方式。

GUI 模式（推荐）：
- 双击 HME_ACF_BIN_Tool.exe 启动图形界面
- 支持多个 ACF/BIN 文件按指定偏移地址合并
- 自动识别输入文件类型（ACF 会自动去除文件头）
- 支持输出为 BIN（AS）格式、BIN（PS）格式、ACF 格式，或任意组合
- 单文件输入时支持 ACF <-> BIN 互转
- ACF 文件头自动提取、实时预览与器件型号校验
- 动态计算输出文件实际大小，实时校验固定大小设定
- H1D03 器件特殊格式自动识别

命令行模式：
- 适用于自动化批处理场景
- 提供 ACF 合并、BIN 合并、ACF 转 BIN 三个独立脚本

2. 快速开始（GUI）
------------------
Windows:
  双击 HME_ACF_BIN_Tool.exe 即可运行，无需安装 Python。
  测试情况：已在Win10 x64环境下完成测试。
  
Linux(Centos/Ubuntu): 
  测试情况：已在 CentOS 7.9 和 Ubuntu 22.04.5 环境下完成测试。
  运行指令：
  1. 安装中文字体（GUI 显示中文必需）：
  CentOS: sudo yum install -y google-noto-sans-cjk-fonts
  Ubuntu: 
		sudo apt install fonts-noto-cjk
		fc-cache -fv
  2. 安装运行 Miniconda3：
	cd ~/Downloads
	wget https://repo.anaconda.com/miniconda/Miniconda3-py39_4.12.0-Linux-x86_64.sh
	chmod +x Miniconda3-py39_4.12.0-Linux-x86_64.sh
	./Miniconda3-py39_4.12.0-Linux-x86_64.sh
	交互式输入 yes，Enter 完成安装
	source ~/.bashrc
	conda --version
  3. 创建虚拟环境并安装 tkinter 和 Tcl/Tk：
	conda create --prefix ~/miniconda3/envs/hme_acfbin_gui_env python=3.6 -y
	conda activate hme_acfbin_gui_env
	conda install tk -y
  4. 运行：
     cd <工具目录>/bin
     python3 acfmerge_gui.py

如需从源码运行（Windows，需已安装 Python 3.x）：
  cd <工具目录>\bin
  python acfmerge_gui.py

3. 输入文件
-----------
- 点击"浏览"按钮选择 .acf 或 .bin 文件
- 如果选择了非 .acf/.bin 文件，在"+ 添加文件"右侧红字提示
- 每个文件的偏移地址以十六进制填写（无需输入 0x 前缀）
  （例如: 0, 200000, 400000）
- 第一个文件通常放在 0x0 地址
- 点击"+ 添加文件"可增加更多文件栏
- 点击"-"可删除多余文件栏（至少保留一个）
- 系统自动检测并显示每个输入文件的类型（ACF 或 BIN）
- 每个文件条目右侧实时显示格式信息：
  AS/PS 模式、Flash 传输模式（单线/双线/四线）、压缩模式（无/LZ/ZZ）、文件大小
- 输入文件路径框宽度随内容自动适应，新增空白框与已有框对齐

4. 输出格式
-----------
- BIN（AS）: 生成 AS 同步头的 BIN 文件（标准 BIN 格式）
- BIN（PS）: 生成 PS 同步头的 BIN 文件（文件名附加 _ps 后缀）
  - PS 同步头：15 个 32 位 FF FF 00 00 + 1 个 32 位 FF 00 FF 00
  - 输出文件名为：输出文件名_ps.bin
- ACF: 生成包含 ACF 文件头的合并文件
  - 勾选 ACF 后，右侧将实时显示 ACF 文件头预览区
  - 如果输入文件包含 ACF，文件头自动从输入 ACF 中提取
    DEVICE_NAME 下拉框变灰不可修改
  - 如果输入均为 BIN 文件，需要用户选择确认器件型号
    未选择时红字提示"请选择确认器件型号"，转换按钮变灰
  - 可通过下拉框修改 DEVICE_NAME（器件型号）
- 三种格式可任意组合勾选，至少需勾选一种
- 注意：
  - 单文件且偏移地址为 0 时，不支持同类型转换（如仅有 BIN(AS)→BIN(AS)），
    此时转换按钮会变灰不可点击。偏移地址不为 0 时允许同类型转换。
    但如果同时勾选了其他格式（如 BIN(AS) + BIN(PS)），则允许执行。
  - 多个 ACF 文件的器件型号不一致（基础型号不同）时，
    红字提示"输入文件的器件类型不一致"，转换按钮变灰。
    允许同一器件系列的等级差异（如末尾 C7/I7）。

5. H1D03 器件特殊处理
-----------------------
H1D03 系列器件（H1D03N0Q68、H1D03N0C144）的 BIN 码流格式与标准格式不同：
- 标准 BIN 文件以 64 字节 AS 同步头（33 5a a5 cc × 16）开头
- H1D03 BIN 文件没有同步头，ACF 头之后直接是以 0x5A 打头的数据
  其中 bit[23:22] 为 Flash 传输模式，bit[21:20] 为压缩模式

识别策略：
- ACF 输入文件：通过文件头中 DEVICE_NAME 自动判断（H1D03 开头）
- BIN 输入文件：默认按标准格式识别
  仅当勾选 ACF 输出且确认器件为 H1D03 后，才对 BIN 文件执行 H1D03 格式识别

格式信息显示会根据 H1D03 上下文自动刷新。

6. 生成文件大小
---------------
- 可变（自动）: 输出文件大小由输入文件实际大小决定
  - 右侧实时显示"当前 X.XX MB"，X 随输入文件变化自动更新
- 固定: 用户指定输出文件大小（单位 KB 或 MB，最大 128 MB）
  - 如果固定大小小于实际需要的自然大小，红字提示
    "请增大固定文件大小设定，最小 X.XX MB"，转换按钮变灰
  - 如果固定大小大于合并总大小，多余部分用填充值填充
  - 修改数值或切换单位时提示实时刷新

7. 码流空白区填充值
-------------------
- 用于文件之间空白区域和固定大小扩展区域的填充
- 默认值为 0xFF
- 请输入十六进制格式，如 FF、00 等

8. 输出文件名
-------------
- 默认不勾选"输出文件名"，系统自动根据输入文件名生成输出文件名
  - 自动生成的文件名以灰色文字显示在输入框内
  - 单文件: 保持原文件名，仅改扩展名
  - 2~3 个文件: 用 _and_ 连接各文件名
  - >3 个文件: 格式为 a_and_b_and_more_N（防止文件名过长）
- 勾选"输出文件名"后可自定义文件名（仅支持英文、数字、下划线）
  - 勾选时自动填入默认文件名，文字变黑可编辑
  - 输入非法字符时右侧红字提示"输出文件名格式错误，请修正！"
- BIN（PS）输出自动附加 _ps 后缀，不受自定义文件名影响

9. ACF 文件头
-------------
- 当勾选 ACF 输出格式时，右侧显示 ACF 文件头预览区
- 文件头包含以下信息:
  - FILE VERSION: 固定为 5.0
  - DEVICE_NAME: 器件型号，支持以下全部型号:
    H1C02N0Q68I7
    H1C02N0Q68C7
    H1D03N0Q68I7
    H1D03N0Q68C7
    H1D03N0C144I7
    H1D03N0C144C7
    H7P20N0Q68-M0H1I7
    H7P20N0Q68-M0H1C7
    H7P20N0V324-M0X1I7
    H7P20N0V324-M0X1C7
    H7P20N0L128-M3H1I7
    H7P20N0L128-M3H1C7
    H7P20N0L176-M0H1I7
    H7P20N0L176-M0H1C7
    HR03PN0Q32I7
    HR03PN0Q32C7
    H7P20N0V213-S1H1C7
    H7P20N0V213-S1H1I7
    P2P50N0V324-M4H1C7
    P2P50N0V324-M4H1I7（默认）
  - TYPE: 固定为 BINARY
  - ENCRYPTED: 固定为 NO
  - COMPRESSED_MODE: 自动确定
    - H1C、H1D、H7（全系列）、HR03 前缀器件: 强制为 NO（不支持码流压缩）
    - 其他器件: 从输入 ACF 文件头提取，或由用户在生成时指定
  - GENERATOR: 输入含 ACF 时保留原始值；输入均为 BIN 时固定为 "HME ACF/BIN Tool V1.41"
  - DATE & TIME: 转换时自动填入系统时间
- 当输入文件中有 ACF 时，DEVICE_NAME 自动同步为 ACF 中的值
- 输入文件变化时，ACF 文件头预览区自动刷新
- 预览区宽度自动适应内容长度

10. 输出位置
-----------
- 默认自动跟随第一个输入文件所在目录
- 点击"浏览..."按钮可选择其他输出文件夹
- 路径支持中文和空格
- 未选择输出位置时转换按钮变灰

11. 转换按钮状态
----------------
- 灰色: 输入条件不满足（无有效文件、未选输出位置、同类型转换等）
- 浅黄色: 输入条件就绪，等待用户点击转换
- 蓝色: 正在执行转换中（不可重复点击）
- 绿色: 转换完成

12. 运行日志
------------
- 底部日志区实时显示处理过程中的详细信息
- 包括文件大小、偏移地址、填充信息、ACF 头部来源等
- 处理 ACF 输入文件时，自动保存去除文件头后的 .bin 文件到输出目录
- BIN（PS）输出时日志显示 PS 同步头替换信息

13. GUI 使用示例
----------------
示例1: 合并 boot 和 app（两个 ACF 文件）
  文件1: boot_p2.acf, 偏移 0x0
  文件2: app_p2.acf,  偏移 0x400000
  输出格式: BIN（AS）+ ACF
  -> 生成 boot_p2_and_app_p2.bin 和 boot_p2_and_app_p2.acf
  -> 同时在输出目录保存 boot_p2.bin 和 app_p2.bin

示例2: 单个 ACF 转 BIN（同时生成 PS 版本）
  文件1: boot_p2.acf, 偏移 0x0
  输出格式: BIN（AS）+ BIN（PS）
  -> 生成 boot_p2.bin 和 boot_p2_ps.bin

示例3: 单个 ACF 转 BIN
  文件1: boot_p2.acf, 偏移 0x0
  输出格式: BIN（AS）
  -> 生成 boot_p2.bin

示例4: BIN 转 ACF
  文件1: app_p2.bin, 偏移 0x0
  输出格式: ACF
  -> 生成 app_p2.acf（文件头由模板自动生成）
  -> 右侧预览区显示 ACF 文件头内容
  -> 需确认器件型号

示例5: 混合输入
  文件1: boot_p2.acf, 偏移 0x0
  文件2: app_p2.bin,  偏移 0x400000
  输出格式: BIN（AS）+ BIN（PS）+ ACF
  -> 自动去除 ACF 文件头后合并
  -> ACF 输出文件使用 boot_p2.acf 的文件头
  -> 生成 .bin 和 _ps.bin 两个 BIN 文件

示例6: H1D03 器件 ACF 文件处理
  文件1: boot_h1d03.acf, 偏移 0x0
  输出格式: BIN（AS）
  -> 自动识别 H1D03 格式（无同步头，0x5A 打头）
  -> 格式信息正确显示 Flash 传输模式和压缩模式
  -> 生成 boot_h1d03.bin

14. 命令行模式
--------------
命令行脚本位于 bin/ 目录下，需在命令行中执行。
命令行脚本为纯 Python 标准库实现，无平台依赖，支持 Windows / Linux / macOS。
所有脚本均支持 -m 或 --man 参数查看详细帮助。

14.1 acfmerge_to_bin.py — ACF 文件合并为 BIN
  功能: 将两个 ACF 文件按偏移地址合并，输出为纯 BIN 文件。
  同时自动保存各 ACF 文件去除文件头后的 .bin 文件。

  用法:
    python acfmerge_to_bin.py -c <acf0> -d <acf1> -a <addr> -o <output>

  参数:
    -c [--acf0]   第一个 ACF 文件（boot，偏移 0）
    -d [--acf1]   第二个 ACF 文件（app，偏移 addr）
    -a [--addr]   第二个文件的起始偏移地址（十六进制，如 0x400000）
    -o [--output] 输出 BIN 文件路径
    -m [--man]    显示帮助信息

  示例:
    cd <工具目录>\bin
    python acfmerge_to_bin.py -c ..\samples\p2\boot_p2.acf -d ..\samples\p2\app_p2.acf -a 0x400000 -o ..\samples\p2\boot_and_app_p2.bin

14.2 acfmerge.py — ACF 文件合并为 ACF
  功能: 将两个 ACF 文件按偏移地址合并，输出为 ACF 文件。
  使用第一个 ACF 文件的文件头作为输出文件的文件头。

  用法:
    python acfmerge.py -c <acf0> -d <acf1> -a <addr> -o <output>

  参数:
    -c [--acf0]   第一个 ACF 文件（boot，偏移 0）
    -d [--acf1]   第二个 ACF 文件（app，偏移 addr）
    -a [--addr]   第二个文件的起始偏移地址（十六进制，如 0x400000）
    -o [--output] 输出 ACF 文件路径
    -m [--man]    显示帮助信息

  示例:
    cd <工具目录>\bin
    python acfmerge.py -c ..\samples\p2\boot_p2.acf -d ..\samples\p2\app_p2.acf -a 0x400000 -o ..\samples\p2\boot_and_app_p2.acf

14.3 binmerge.py — BIN 文件合并为 BIN
  功能: 将两个纯 BIN 文件按偏移地址合并，输出为 BIN 文件。
  无 ACF 文件头处理。

  用法:
    python binmerge.py -c <bin0> -d <bin1> -a <addr> -o <output>

  参数:
    -c [--bin0]   第一个 BIN 文件（boot，偏移 0）
    -d [--bin1]   第二个 BIN 文件（app，偏移 addr）
    -a [--addr]   第二个文件的起始偏移地址（十六进制，如 0x400000）
    -o [--output] 输出 BIN 文件路径
    -m [--man]    显示帮助信息

  示例:
    cd <工具目录>\bin
    python binmerge.py -c ..\samples\p2\boot_p2.bin -d ..\samples\p2\app_p2.bin -a 0x400000 -o ..\samples\p2\boot_and_app_p2.bin

14.4 命令行模式完整示例（Windows PowerShell）
  先切换到工具的 bin 目录，然后执行以下命令：

  # ACF 合并为 ACF
  python acfmerge.py -c ..\samples\p2\boot_p2.acf -d ..\samples\p2\app_p2.acf -a 0x400000 -o ..\samples\p2\boot_and_app_p2.acf

  # ACF 合并为 BIN（同时保存各文件的 .bin 副本）
  python acfmerge_to_bin.py -c ..\samples\p2\boot_p2.acf -d ..\samples\p2\app_p2.acf -a 0x400000 -o ..\samples\p2\boot_and_app_p2.bin

  # BIN 合并为 BIN
  python binmerge.py -c ..\samples\p2\boot_p2.bin -d ..\samples\p2\app_p2.bin -a 0x400000 -o ..\samples\p2\boot_and_app_p2.bin

15. 文件结构
------------
HME_ACF_BIN_Tool\
|-- HME_ACF_BIN_Tool.exe      GUI 可执行文件
|-- README.md                    本文件
|-- 设计报告.md                 软件设计文档
|-- 任务总结.md                 AI 编程规范（经验教训）
|-- config\                    配置文件目录
|   |-- config.json            上次使用配置（自动保存/恢复）
|   +-- default_config.json    用户设定的默认配置
|-- bin\                        源码和脚本目录
|   |-- acfmerge_gui.py         GUI 源码
|   |-- acfmerge.py             ACF 合并为 ACF 脚本
|   |-- acfmerge_to_bin.py      ACF 合并为 BIN 脚本
|   +-- binmerge.py             BIN 合并为 BIN 脚本
+-- samples\                    样例文件
    |-- H1C02N3Q32\
    |-- H1D03N0C144\
    |-- H7P20N0V213\
    +-- P2P50N0V324\

16. 注意事项
------------
- 偏移地址不能重叠，否则会报错
- ACF 输入文件会自动保存去除文件头后的 .bin 文件到输出目录
- 路径支持中文和空格
- 固定输出大小最大不超过 128 MB
- 自定义输出文件名仅支持英文、数字和下划线
- 输出位置默认跟随第一个输入文件目录
- 命令行脚本的偏移地址参数需要带 0x 前缀（如 0x400000）
- 配置文件（config.json、default_config.json）保存在 config/ 子目录下，
  非与 EXE 同目录
- 窗口支持拖拽调整大小；自动扩展仅在内容增加时生效，
  用户可随时手动缩小窗口
- H1D03 器件的 BIN 文件格式与标准格式不同（无同步头），
  软件通过 ACF 文件头或用户确认的器件型号自动适配

17. 技术信息
------------
- 开发者: 刘敏 & 吴建文
- 微信公众号: 老刘记事儿
- 网站: www.fpga.pw
- 版本: V1.41

18. 系统要求
-------------
GUI 模式:
  - Windows: Windows 10+，无需安装额外依赖（双击 EXE 即可）
  - Linux (CentOS/Ubuntu): Python 3.8+，tkinter，中文字体
    （推荐 Noto Sans CJK SC）
  - macOS: Python 3.8+，tkinter（未正式测试）

命令行模式:
  - Windows / Linux / macOS
  - Python 3.8+（无需 tkinter）
  - 命令行脚本仅依赖 Python 标准库，无第三方包

19. 平台说明
-------------
- Windows: 提供 HME_ACF_BIN_Tool.exe 可直接运行
- Linux: 需从源码运行 python3 acfmerge_gui.py，
  或使用 PyInstaller 自行打包为 Linux 可执行文件
- 命令行脚本（acfmerge.py / acfmerge_to_bin.py / binmerge.py）
  跨平台通用，无需修改

20. 免责声明
-------------
本软件工具为个人非盈利性开源作品，请谨慎评估使用，如造成商业损失，发布者概不负责。