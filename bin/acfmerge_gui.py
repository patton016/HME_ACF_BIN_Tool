#!/usr/bin/python
# -*- coding: utf-8 -*-
"""
HME ACF/BIN Tool - 图形界面版
支持 ACF 和 BIN 文件的合并、转换操作。
"""

import os
import re
import sys
import subprocess
import webbrowser
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import datetime

# ============================================================
#  跨平台适配
# ============================================================

_IS_WINDOWS = sys.platform == 'win32'

def _get_ui_font():
    """返回跨平台 UI 字体族名称。"""
    if _IS_WINDOWS:
        return 'Microsoft YaHei UI'
    else:
        return 'Noto Sans CJK SC'

def _open_file(filepath):
    """跨平台打开文件（帮助文档等）。"""
    if _IS_WINDOWS:
        os.startfile(filepath)
    else:
        # Linux / macOS: 尝试 xdg-open, 再 fallback 到 webbrowser
        try:
            subprocess.Popen(['xdg-open', filepath],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except FileNotFoundError:
            webbrowser.open('file://' + os.path.abspath(filepath))


# ============================================================
#  ACF 文件头模板
# ============================================================

ACF_HEADER_TEMPLATE = (
    "//===========================================\n"
    "//   FILE VERSION: 5.0\n"
    "//    DEVICE_NAME: {device_name}\n"
    "//           TYPE: BINARY\n"
    "//      ENCRYPTED: NO\n"
    "//    ENCRYPT_KEY:\n"
    "//COMPRESSED_MODE: {compressed_mode}\n"
    "//      GENERATOR: HME ACF/BIN Tool V1.41\n"
    "//    DATE & TIME: {datetime}\n"
    "//==========================================="
)

DEVICE_OPTIONS = [
    'H1C02N0Q68I7',
    'H1C02N0Q68C7',
    'H1D03N0Q68I7',
    'H1D03N0Q68C7',
    'H1D03N0C144I7',
    'H1D03N0C144C7',
    'H7P20N0Q68-M0H1I7',
    'H7P20N0Q68-M0H1C7',
    'H7P20N0V324-M0X1I7',
    'H7P20N0V324-M0X1C7',
    'H7P20N0L128-M3H1I7',
    'H7P20N0L128-M3H1C7',
    'H7P20N0L176-M0H1I7',
    'H7P20N0L176-M0H1C7',
    'HR03PN0Q32I7',
    'HR03PN0Q32C7',
    'H7P20N0V213-S1H1C7',
    'H7P20N0V213-S1H1I7',
    'P2P50N0V324-M4H1C7',
    'P2P50N0V324-M4H1I7',
]

DEFAULT_DEVICE = 'P2P50N0V324-M4H1I7'


def build_acf_header(device_name=None, compressed_mode=None):
    if device_name is None:
        device_name = DEFAULT_DEVICE
    if compressed_mode is None:
        compressed_mode = 'NO'
    now = datetime.datetime.now()
    datetime_str = now.strftime('%b %d %Y - %H:%M:%S')
    header = ACF_HEADER_TEMPLATE.format(
        device_name=device_name,
        compressed_mode=compressed_mode,
        datetime=datetime_str
    )
    return (header + '\n').encode('utf-8')


# ============================================================
#  核心处理函数
# ============================================================

def skip_acf_header(f):
    header_len = 0
    while True:
        pos = f.tell()
        line = f.readline()
        if not line:
            break
        if not line.startswith(b'//'):
            f.seek(pos, 0)
            break
        header_len += len(line)
    return header_len


def read_acf_header(filepath):
    header_bytes = b''
    with open(filepath, 'rb') as f:
        while True:
            pos = f.tell()
            line = f.readline()
            if not line:
                break
            if not line.startswith(b'//'):
                break
            header_bytes += line
    return header_bytes


def parse_device_from_header(header_bytes):
    m = re.search(rb'DEVICE_NAME:\s*(\S+)', header_bytes)
    if m:
        return m.group(1).decode('ascii', errors='replace')
    return None


def read_file_payload(filepath):
    ext = os.path.splitext(filepath)[1].lower()
    if ext == '.acf':
        header = read_acf_header(filepath)
        with open(filepath, 'rb') as f:
            skip_acf_header(f)
            payload = f.read()
        return payload, header
    else:
        with open(filepath, 'rb') as f:
            payload = f.read()
        return payload, None


# ============================================================
#  文件条目数据模型
# ============================================================

class FileEntry:
    def __init__(self, filepath='', offset_digits='0'):
        self.filepath = filepath
        self.offset_digits = offset_digits

    @property
    def offset(self):
        try:
            s = self.offset_digits.strip()
            return int(s, 16)
        except (ValueError, TypeError):
            return None

    @property
    def file_type(self):
        if not self.filepath:
            return ''
        ext = os.path.splitext(self.filepath)[1].lower()
        if ext == '.acf':
            return 'acf'
        elif ext == '.bin':
            return 'bin'
        else:
            return ''

    @property
    def is_valid(self):
        if not self.filepath or not os.path.isfile(self.filepath):
            return False
        if self.file_type not in ('acf', 'bin'):
            return False
        if self.offset is None or self.offset < 0:
            return False
        return True


# ============================================================
#  GUI 应用
# ============================================================

class AcfMergeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("HME ACF/BIN Tool")
        self.root.geometry("780x680")
        self.root.minsize(780, 680)

        self.file_entries = []
        self.working = False
        self._device_confirmed = False
        self.var_size_warn = False
        self._user_set_output_path = False
        
        # 配置文件路径：统一保存到 config 子目录
        if getattr(sys, 'frozen', False):
            _app_dir = os.path.dirname(sys.executable)
        else:
            _app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self._config_dir = os.path.join(_app_dir, 'config')
        os.makedirs(self._config_dir, exist_ok=True)
        self.config_file = os.path.join(self._config_dir, 'config.json')
        self.default_config_file = os.path.join(self._config_dir, 'default_config.json')
        
        self._build_ui()
        self._load_default_config()
        # 如果没有加载到配置文件，添加默认的两个空条目
        if len(self.file_entries) == 0:
            self._add_file_entry(offset_digits='0')
            self._add_file_entry(offset_digits='200000')
        else:
            self._update_state()

    # ---- UI 构建 ----

    def _build_ui(self):
        style = ttk.Style()
        _ui_font = _get_ui_font()
        style.configure('Header.TLabel', font=(_ui_font, 10, 'bold'))
        style.configure('BrandLink.TLabel', font=(_ui_font, 9),
                        foreground='#4472C4')
        style.configure('Warn.TLabel', foreground='red')

        # ========== 顶部品牌标识栏 ==========
        brand_bar = ttk.Frame(self.root)
        brand_bar.pack(fill=tk.X, padx=10, pady=(8, 0))

        ttk.Label(brand_bar, text="HME ACF/BIN Tool",
                  font=(_ui_font, 12, 'bold')).pack(side=tk.LEFT)

        brand_right = ttk.Frame(brand_bar)
        brand_right.pack(side=tk.RIGHT)
        brand_top = ttk.Frame(brand_right)
        brand_top.pack(anchor='e')

        lbl_website = ttk.Label(brand_top, text="www.fpga.pw",
                                style='BrandLink.TLabel', cursor='hand2')
        lbl_website.pack(side=tk.LEFT, padx=(0, 12))
        lbl_website.bind('<Button-1>', lambda e: webbrowser.open('http://www.fpga.pw'))
        btn_help = ttk.Button(brand_top, text="Help", width=5,
                               command=self._on_help)
        btn_help.pack(side=tk.LEFT)

        # ========== 文件输入区 ==========
        frame_input = ttk.LabelFrame(self.root, text=" 输入文件（acf/bin） ", padding=8)
        frame_input.pack(fill=tk.X, padx=10, pady=(10, 4))

        COL_OFFSET = 0
        COL_PATH = 1
        COL_TYPE = 2
        COL_OPS = 3

        hdr = ttk.Frame(frame_input)
        hdr.pack(fill=tk.X)

        hdr_offset = ttk.Frame(hdr)
        hdr_offset.grid(row=0, column=COL_OFFSET, sticky='ew', padx=(0, 8))
        ttk.Label(hdr_offset, text="偏移地址（16进制）",
                  style='Header.TLabel').pack()

        ttk.Label(hdr, text="文件路径",
                  style='Header.TLabel').grid(row=0, column=COL_PATH, sticky='w')

        hdr_type = ttk.Frame(hdr)
        hdr_type.grid(row=0, column=COL_TYPE, padx=(6, 0))
        ttk.Label(hdr_type, text="类型", style='Header.TLabel').pack()

        hdr_ops = ttk.Frame(hdr)
        hdr_ops.grid(row=0, column=COL_OPS, padx=(6, 0))
        ttk.Label(hdr_ops, text="操作", style='Header.TLabel').pack()

        self.entries_frame = ttk.Frame(frame_input)
        self.entries_frame.pack(fill=tk.X, pady=(4, 0))

        # + 按钮行 + 红字警告标签 + 设为默认按钮
        btn_frame = ttk.Frame(frame_input)
        btn_frame.pack(fill=tk.X, pady=(6, 0))
        ttk.Button(btn_frame, text="+ 添加文件", command=self._add_file_entry,
                   width=14).pack(side=tk.LEFT)
        self.lbl_input_warn = ttk.Label(btn_frame, text="", foreground='red')
        self.lbl_input_warn.pack(side=tk.LEFT, padx=(12, 0))
        ttk.Button(btn_frame, text="恢复初始设置", command=self._restore_defaults,
                   width=12).pack(side=tk.RIGHT, padx=(0, 3))
        ttk.Button(btn_frame, text="设为默认", command=self._save_as_default,
                   width=10).pack(side=tk.RIGHT, padx=(0, 12))

        # ========== 选项 + ACF 文件头 并排区域 ==========
        self.mid_row = ttk.Frame(self.root)
        self.mid_row.pack(fill=tk.X, padx=10, pady=4)

        # --- 左侧：输出选项 ---
        self.frame_opts = ttk.LabelFrame(self.mid_row, text=" 输出选项 ", padding=8)
        self.frame_opts.pack(side=tk.LEFT, padx=(0, 4))
        frame_opts = self.frame_opts

        # --- 第一行：输出位置 ---
        row_out = ttk.Frame(frame_opts)
        row_out.pack(fill=tk.X, pady=2)
        ttk.Label(row_out, text="输出位置:").pack(side=tk.LEFT)
        self.var_output_path = tk.StringVar()
        self.var_output_path.trace_add('write', lambda *a: self._update_state())
        frame_out_entry = ttk.Frame(row_out)
        frame_out_entry.pack(side=tk.LEFT, padx=(4, 4), fill=tk.X, expand=True)
        self.ent_output_path = ttk.Entry(frame_out_entry, textvariable=self.var_output_path,
                                          width=30)  # 减小默认宽度，让布局更灵活
        self.ent_output_path.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(row_out, text="浏览...", command=self._browse_output_dir,
                   width=8).pack(side=tk.RIGHT)

        # --- 第二行：输出文件名（可选） ---
        row_name = ttk.Frame(frame_opts)
        row_name.pack(fill=tk.X, pady=(6, 2))

        self.var_custom_name = tk.BooleanVar(value=False)
        ttk.Checkbutton(row_name, text="输出文件名:",
                         variable=self.var_custom_name,
                         command=self._on_custom_name_toggle).pack(side=tk.LEFT)
        # 先 pack 右侧固定元素，再 pack 可扩展的 Entry
        self.lbl_name_error = ttk.Label(row_name, text="", foreground='red')
        self.lbl_name_error.pack(side=tk.RIGHT, padx=(4, 0))
        ttk.Label(row_name, text="（仅支持英文、数字、下划线）",
                  foreground='gray').pack(side=tk.RIGHT)
        frame_name_entry = ttk.Frame(row_name)
        frame_name_entry.pack(side=tk.LEFT, padx=(4, 4), fill=tk.X, expand=True)
        self.var_output_name = tk.StringVar()
        self.ent_output_name = ttk.Entry(frame_name_entry, textvariable=self.var_output_name,
                                          width=20, state='disabled')
        self.ent_output_name.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.var_output_name.trace_add('write', lambda *a: self._update_state())

        # --- 第三行：生成文件大小 ---
        row_size = ttk.Frame(frame_opts)
        row_size.pack(fill=tk.X, pady=(6, 2))
        ttk.Label(row_size, text="生成文件大小:").pack(side=tk.LEFT)
        self.var_size_mode = tk.StringVar(value='auto')
        self.var_size_mode.trace_add('write', lambda *a: self._update_state())
        ttk.Radiobutton(row_size, text="可变（自动）", variable=self.var_size_mode,
                         value='auto').pack(side=tk.LEFT, padx=(8, 4))
        ttk.Radiobutton(row_size, text="固定", variable=self.var_size_mode,
                         value='fixed').pack(side=tk.LEFT, padx=(0, 4))
        self.var_fixed_size = tk.StringVar(value='8')
        self.var_fixed_size.trace_add('write', lambda *a: self._update_state())
        self.ent_fixed_size = ttk.Entry(row_size, textvariable=self.var_fixed_size,
                                         width=5)
        self.ent_fixed_size.pack(side=tk.LEFT, padx=(4, 4))
        self.cmb_size_unit = ttk.Combobox(row_size, values=['KB', 'MB'],
                                            width=4, state='readonly')
        self.cmb_size_unit.set('MB')
        self.cmb_size_unit.pack(side=tk.LEFT, padx=(0, 4))
        self.cmb_size_unit.bind('<<ComboboxSelected>>', lambda e: self._update_state())
        self.lbl_fixed_hint = ttk.Label(row_size, text="（最大 128 MB）", foreground='gray')
        self.lbl_fixed_hint.pack(side=tk.LEFT, padx=(4, 0))

        # --- 第四行：填充值设定 ---
        row_fill = ttk.Frame(frame_opts)
        row_fill.pack(fill=tk.X, pady=(6, 2))
        ttk.Label(row_fill, text="码流空白区填充数据（16进制）:").pack(side=tk.LEFT)
        lbl_fill_prefix = tk.Label(row_fill, text="0x", font=('Consolas', 10),
                                    fg='black', bg='#f0f0f0', relief='sunken',
                                    width=3, padx=2, pady=3)
        lbl_fill_prefix.pack(side=tk.LEFT, padx=(8, 0))
        self.var_fill_digits = tk.StringVar(value='FF')
        self.ent_fill_digits = ttk.Entry(row_fill, textvariable=self.var_fill_digits,
                                          width=6)
        self.ent_fill_digits.pack(side=tk.LEFT, padx=(0, 0))

        # --- 第五行（尾行）：输出格式 + 转换按钮 ---
        row_fmt = ttk.Frame(frame_opts)
        row_fmt.pack(fill=tk.X, pady=(6, 2))
        ttk.Label(row_fmt, text="输出格式:").pack(side=tk.LEFT)
        self.var_out_bin = tk.BooleanVar(value=True)
        self.var_out_ps = tk.BooleanVar(value=False)
        self.var_out_acf = tk.BooleanVar(value=False)
        self.chk_acf = ttk.Checkbutton(row_fmt, text="ACF", variable=self.var_out_acf,
                                        command=self._on_acf_toggle)
        self.chk_acf.pack(side=tk.LEFT, padx=(8, 4))
        self.chk_bin = ttk.Checkbutton(row_fmt, text="BIN（AS）", variable=self.var_out_bin,
                                        command=self._update_state)
        self.chk_bin.pack(side=tk.LEFT, padx=(0, 4))
        self.chk_ps = ttk.Checkbutton(row_fmt, text="BIN（PS）", variable=self.var_out_ps,
                                       command=self._update_state)
        self.chk_ps.pack(side=tk.LEFT, padx=(0, 16))

        self.btn_convert = tk.Button(row_fmt, text="转换", command=self._on_convert,
                                      width=10, font=(_ui_font, 9),
                                      relief='raised', bd=2)
        self.btn_convert.pack(side=tk.LEFT, padx=(0, 8))
        self.btn_convert.config(state='disabled')

        self.lbl_convert_hint = ttk.Label(row_fmt, text="", style='Warn.TLabel')
        self.lbl_convert_hint.pack(side=tk.LEFT, padx=(8, 12))

        ttk.Button(row_fmt, text="清空日志", command=self._clear_log,
                   width=8).pack(side=tk.RIGHT)

        # ========== ACF 文件头区域（右侧，勾选 ACF 输出时显示） ==========
        self.acf_header_frame = ttk.LabelFrame(self.mid_row, text=" ACF 文件头 ", padding=6)
        self.acf_header_frame.pack(side=tk.LEFT, padx=(4, 0))
        self.acf_header_frame.pack_forget()

        acf_ctrl_row = ttk.Frame(self.acf_header_frame)
        acf_ctrl_row.pack(fill=tk.X, pady=(0, 4))

        ttk.Label(acf_ctrl_row, text="DEVICE_NAME:").pack(side=tk.LEFT)
        self.var_device = tk.StringVar(value=DEFAULT_DEVICE)
        self.cmb_device = ttk.Combobox(acf_ctrl_row, textvariable=self.var_device,
                                         values=DEVICE_OPTIONS, width=32,
                                         state='readonly')
        self.cmb_device.pack(side=tk.LEFT, padx=(4, 8))
        self.cmb_device.bind('<<ComboboxSelected>>', self._on_device_selected)
        self.lbl_acf_hint = ttk.Label(acf_ctrl_row, text="", foreground='gray')
        self.lbl_acf_hint.pack(side=tk.LEFT)

        # COMPRESSED_MODE 和 FLASH_MODE 由偏移地址最小的输入文件自动决定
        self.var_compressed_mode = tk.StringVar(value='NO')
        self.var_flash_mode = tk.StringVar(value='00')

        self.acf_preview_text = scrolledtext.ScrolledText(
            self.acf_header_frame, height=10, state='disabled', wrap=tk.NONE,
            font=('Consolas', 9), bg='#fafafa', width=50)
        self.acf_preview_text.pack(fill=tk.BOTH, expand=True)

        # ========== 日志区 ==========
        frame_log = ttk.LabelFrame(self.root, text=" 运行日志 ", padding=4)
        frame_log.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 10))

        self.log_text = scrolledtext.ScrolledText(
            frame_log, height=2, state='disabled', wrap=tk.WORD,
            font=('Consolas', 10), spacing1=1, spacing3=1)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # 初始状态
        self._update_state()

    # ---- 文件条目管理 ----

    def _add_file_entry(self, offset_digits='0'):
        if self.file_entries:
            last = self.file_entries[-1]
            if last.offset is not None:
                next_offset = last.offset + 0x200000
                offset_digits = format(next_offset, 'X')
        entry = FileEntry(offset_digits=offset_digits)
        self.file_entries.append(entry)
        self._render_entries()
        self._update_state()

    def _remove_file_entry(self, index):
        if len(self.file_entries) <= 1:
            return
        self.file_entries.pop(index)
        self._render_entries()
        self._update_state()

    def _render_entries(self):
        for w in self.entries_frame.winfo_children():
            w.destroy()

        for i, entry in enumerate(self.file_entries):
            row = ttk.Frame(self.entries_frame)
            row.pack(fill=tk.X, pady=1)

            frame_offset = ttk.Frame(row)
            frame_offset.pack(side=tk.LEFT, padx=(0, 8))
            lbl_prefix = tk.Label(frame_offset, text="0x", font=('Consolas', 10),
                                   fg='black', bg='#f0f0f0', relief='sunken',
                                   width=3, padx=2, pady=3)
            lbl_prefix.pack(side=tk.LEFT)
            var_offset = tk.StringVar(value=entry.offset_digits)
            ent_offset = ttk.Entry(frame_offset, textvariable=var_offset, width=10)
            ent_offset.pack(side=tk.LEFT)
            var_offset.trace_add('write',
                                  lambda *a, idx=i, v=var_offset: self._on_offset_changed(idx, v))

            frame_path = ttk.Frame(row)
            frame_path.pack(side=tk.LEFT, padx=(0, 6))
            var_path = tk.StringVar(value=entry.filepath)
            ent_path = ttk.Entry(frame_path, textvariable=var_path, width=50)
            ent_path.pack(side=tk.LEFT)
            var_path.trace_add('write',
                                lambda *a, idx=i, v=var_path: self._on_path_changed(idx, v))

            frame_type = ttk.Frame(row)
            frame_type.pack(side=tk.LEFT, padx=(0, 6))
            lbl_type = ttk.Label(frame_type,
                                  text=entry.file_type.upper() if entry.file_type else '--',
                                  foreground='#0066cc' if entry.file_type == 'acf'
                                  else '#009900' if entry.file_type == 'bin'
                                  else 'gray')
            lbl_type.pack()

            # 添加 AS/PS 模式、Flash 传输模式、压缩模式、文件大小信息显示（在row右侧）
            frame_ops = ttk.Frame(row)
            frame_ops.pack(side=tk.LEFT, padx=(0, 0))
            btn_browse = ttk.Button(frame_ops, text="浏览", width=5,
                                      command=lambda idx=i: self._browse_file(idx))
            btn_browse.pack(side=tk.LEFT, padx=(0, 2))
            btn_del = ttk.Button(frame_ops, text="-", width=3,
                                  command=lambda idx=i: self._remove_file_entry(idx))
            btn_del.pack(side=tk.LEFT)

            # 格式信息紧挨"-"按钮后面（在frame_ops中）
            as_ps_mode = '-'
            flash_mode_str = '-'
            compress_mode_str = '-'
            size_mb_str = '-'

            if os.path.exists(entry.filepath) and entry.filepath.lower().endswith(('.bin', '.acf')):
                is_h1d03 = self._is_h1d03_for_file(
                    entry.filepath, entry.file_type)
                as_ps_mode, flash_mode_str, compress_mode_str, size_mb = \
                    self._identify_bin_format(entry.filepath, is_h1d03=is_h1d03)
                if size_mb >= 1.0:
                    size_mb_str = "%.2fMB" % size_mb
                elif size_mb > 0:
                    size_mb_str = "%dKB" % (size_mb * 1024)
                else:
                    size_mb_str = "-"

            lbl_format_info = ttk.Label(frame_ops,
                text=" %s, %s, %s, %s" % (as_ps_mode, flash_mode_str, compress_mode_str, size_mb_str),
                font=(_get_ui_font(), 9),
                foreground='gray')
            lbl_format_info.pack(side=tk.LEFT, padx=(6, 0))

            entry._var_path = var_path
            entry._var_offset = var_offset
            entry._lbl_type = lbl_type
            entry._ent_path = ent_path
            entry._lbl_format_info = lbl_format_info

    def _on_path_changed(self, index, var):
        val = var.get()
        entry = self.file_entries[index]
        entry.filepath = val
        ext = os.path.splitext(val)[1].lower() if val else ''
        if ext == '.acf':
            entry._lbl_type.config(text='ACF', foreground='#0066cc')
        elif ext == '.bin':
            entry._lbl_type.config(text='BIN', foreground='#009900')
        else:
            entry._lbl_type.config(text='--', foreground='gray')
        self._device_confirmed = False
        self._sync_default_output_dir()
        self._update_state()
        
        # 更新格式信息
        if hasattr(entry, '_lbl_format_info') and entry._lbl_format_info:
            as_ps_mode, flash_mode_str, compress_mode_str = '-', '-', '-'
            size_mb_str = '-'
            if os.path.exists(entry.filepath) and entry.filepath.lower().endswith(('.bin', '.acf')):
                is_h1d03 = self._is_h1d03_for_file(
                    entry.filepath, entry.file_type)
                as_ps_mode, flash_mode_str, compress_mode_str, size_mb = \
                    self._identify_bin_format(entry.filepath, is_h1d03=is_h1d03)
                if size_mb >= 1.0:
                    size_mb_str = "%.2fMB" % size_mb
                elif size_mb > 0:
                    size_mb_str = "%dKB" % (size_mb * 1024)
                else:
                    size_mb_str = "-"
            entry._lbl_format_info.config(
                text=" %s, %s, %s, %s" % (as_ps_mode, flash_mode_str, compress_mode_str, size_mb_str),
                foreground='gray')

    def _sync_default_output_dir(self):
        if self._user_set_output_path:
            # 如果当前输出路径的目录不存在，视为无效，重置为跟随输入文件
            current = self.var_output_path.get().strip()
            if current and not os.path.isdir(current):
                self._user_set_output_path = False
        if self._user_set_output_path:
            return
        for e in self.file_entries:
            if e.filepath and os.path.isfile(e.filepath):
                d = os.path.dirname(e.filepath)
                if d:
                    self.var_output_path.set(d)
                return
        # 所有文件条目都为空时清空输出路径
        self.var_output_path.set('')

    def _on_offset_changed(self, index, var):
        self.file_entries[index].offset_digits = var.get()
        self._update_state()

    def _browse_file(self, index):
        filepath = filedialog.askopenfilename(
            title="选择 ACF 或 BIN 文件",
            filetypes=[("ACF/BIN 文件", "*.acf *.bin"), ("所有文件", "*.*")],
            parent=self.root)
        if filepath:
            self.file_entries[index]._var_path.set(filepath)

    def _browse_output_dir(self):
        directory = filedialog.askdirectory(
            title="选择输出文件夹", parent=self.root)
        if directory:
            self._user_set_output_path = True
            self.var_output_path.set(directory)

    def _on_custom_name_toggle(self):
        if self.var_custom_name.get():
            self.ent_output_name.config(state='normal')
            valid = [e for e in self.file_entries if e.is_valid]
            if valid:
                self.var_output_name.set(self._compute_default_basename(valid))
            else:
                self.var_output_name.set('')
        else:
            valid = [e for e in self.file_entries if e.is_valid]
            if valid:
                self.var_output_name.set(self._compute_default_basename(valid))
            else:
                self.var_output_name.set('')
            self.ent_output_name.config(state='disabled')
        self._update_state()

    def _on_device_selected(self, event=None):
        self._device_confirmed = True
        self._update_state()

    def _on_acf_toggle(self):
        if self.var_out_acf.get():
            has_acf = self._has_acf_input()
            if not has_acf:
                self._device_confirmed = False
        self._update_state()

    def _compute_default_basename(self, valid_entries):
        names = [os.path.splitext(os.path.basename(e.filepath))[0] for e in valid_entries]
        if len(names) == 1:
            return names[0]
        elif len(names) <= 3:
            return '_and_'.join(names)
        else:
            return '%s_and_%s_and_more_%d' % (names[0], names[1], len(names))

    def _on_help(self):
        if getattr(sys, 'frozen', False):
            # 打包 EXE 运行：Help 文件与 EXE 同目录
            base_dir = os.path.dirname(sys.executable)
        else:
            # 源码运行：Help 文件在 bin 目录的上一级
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        help_path = os.path.join(base_dir, 'README.md')
        if os.path.isfile(help_path):
            _open_file(help_path)
        else:
            messagebox.showinfo("帮助", "使用说明文件未找到。", parent=self.root)

    # ---- 统一状态更新 ----

    def _is_h1d03_for_file(self, filepath, ftype):
        """判断指定文件是否为 H1D03 器件（通过 ACF 文件头 DEVICE_NAME 判断）"""
        if ftype == 'acf':
            try:
                header = read_acf_header(filepath)
                if header:
                    device = parse_device_from_header(header)
                    if device and device.startswith('H1D03'):
                        return True
            except Exception:
                pass
        return False

    def _is_h1d03_context(self):
        """
        判断当前是否处于 H1D03 上下文：
        - 如果有 ACF 输入文件且其 DEVICE_NAME 以 H1D03 开头 → True
        - 如果勾选了 ACF 输出且用户选择的 DEVICE_NAME 以 H1D03 开头 → True
        - 否则 → False
        """
        # 检查输入 ACF 文件
        for e in self.file_entries:
            if e.is_valid and e.file_type == 'acf':
                if self._is_h1d03_for_file(e.filepath, 'acf'):
                    return True
        # 检查 ACF 输出的器件选择
        if self.var_out_acf.get():
            device = self.var_device.get()
            if device.startswith('H1D03'):
                return True
        return False

    def _refresh_format_info(self, entry):
        """刷新单个文件条目的格式信息显示"""
        if not hasattr(entry, '_lbl_format_info') or not entry._lbl_format_info:
            return
        as_ps_mode, flash_mode_str, compress_mode_str, size_mb_str = '-', '-', '-', '-'
        size_mb_str = '-'
        if os.path.exists(entry.filepath) and entry.filepath.lower().endswith(('.bin', '.acf')):
            # 判断 H1D03 上下文
            is_h1d03 = self._is_h1d03_for_file(
                entry.filepath, entry.file_type) or (
                entry.file_type == 'bin' and self._is_h1d03_context())
            as_ps_mode, flash_mode_str, compress_mode_str, size_mb = \
                self._identify_bin_format(entry.filepath, is_h1d03=is_h1d03)
            if size_mb >= 1.0:
                size_mb_str = "%.2fMB" % size_mb
            elif size_mb > 0:
                size_mb_str = "%dKB" % (size_mb * 1024)
            else:
                size_mb_str = "-"
        entry._lbl_format_info.config(
            text=" %s, %s, %s, %s" % (as_ps_mode, flash_mode_str, compress_mode_str, size_mb_str),
            foreground='gray')

    def _refresh_all_format_info(self):
        """刷新所有文件条目的格式信息"""
        for e in self.file_entries:
            self._refresh_format_info(e)

    def _has_acf_input(self):
        for e in self.file_entries:
            if e.is_valid and e.file_type == 'acf':
                return True
        return False

    def _has_invalid_file_type(self):
        for e in self.file_entries:
            if e.filepath and e.filepath.strip() and os.path.isfile(e.filepath):
                if e.file_type not in ('acf', 'bin'):
                    return True
        return False

    def _get_acf_device_names(self):
        names = []
        for e in self.file_entries:
            if e.is_valid and e.file_type == 'acf':
                header = read_acf_header(e.filepath)
                if header:
                    device = parse_device_from_header(header)
                    if device:
                        names.append(device)
        return names

    def _check_device_consistency(self):
        names = self._get_acf_device_names()
        if len(names) <= 1:
            return True, ''
        bases = set()
        for n in names:
            if len(n) >= 2:
                bases.add(n[:-2])
            else:
                bases.add(n)
        if len(bases) == 1:
            return True, ''
        return False, '输入文件的器件类型不一致，请重新选择！'

    def _sync_device_from_acf_input(self):
        for e in self.file_entries:
            if e.is_valid and e.file_type == 'acf':
                header = read_acf_header(e.filepath)
                if header:
                    device = parse_device_from_header(header)
                    if device:
                        self.var_device.set(device)
                        return

    def _sync_acf_mode_from_entries(self):
        """从偏移地址最小的有效输入文件中提取压缩模式和Flash传输模式"""
        valid_entries = [e for e in self.file_entries if e.is_valid]
        if not valid_entries:
            self.var_compressed_mode.set('NO')
            self.var_flash_mode.set('00')
            return
        
        # 找偏移地址最小的
        min_entry = min(valid_entries, key=lambda e: e.offset)
        try:
            is_h1d03 = self._is_h1d03_for_file(
                min_entry.filepath, min_entry.file_type)
            _, flash_str, compress_str, _ = self._identify_bin_format(
                min_entry.filepath, is_h1d03=is_h1d03)
            # 将识别结果转换为 ACF 头值
            compress_map = {'无': 'NO', 'LZ': 'LZ', 'ZZ': 'ZZ'}
            flash_map = {'单线': '00', '双线': '01', '四线': '10', 'Unknown': '00'}
            self.var_compressed_mode.set(compress_map.get(compress_str, 'NO'))
            self.var_flash_mode.set(flash_map.get(flash_str, '00'))
        except Exception:
            self.var_compressed_mode.set('NO')
            self.var_flash_mode.set('00')

    def _update_acf_header_preview(self):
        has_acf = self._has_acf_input()
        user_device = self.var_device.get()
        compressed_mode = self.var_compressed_mode.get()

        if has_acf:
            for e in self.file_entries:
                if e.is_valid and e.file_type == 'acf':
                    header = read_acf_header(e.filepath)
                    if header:
                        acf_device = parse_device_from_header(header)
                        # 从源ACF读取compressed_mode
                        src_mode = self._parse_compressed_mode_from_header(header)
                        if src_mode:
                            compressed_mode = src_mode
                        if acf_device and acf_device != user_device:
                            # 用户更改了 DEVICE_NAME：保留原始 GENERATOR，仅替换 DEVICE_NAME
                            preview_header = self._update_header_datetime(header)
                            preview_header = self._replace_header_field(preview_header, 'DEVICE_NAME', user_device)
                        else:
                            # 保持原始 ACF 文件头（含原始 GENERATOR），仅更新 DATE & TIME
                            preview_header = self._update_header_datetime(header)
                        try:
                            text = preview_header.decode('utf-8')
                        except UnicodeDecodeError:
                            text = preview_header.decode('latin-1')
                        self._show_preview(text)
                        return

        header = build_acf_header(user_device, compressed_mode)
        try:
            text = header.decode('utf-8')
        except UnicodeDecodeError:
            text = header.decode('latin-1')
        self._show_preview(text)

    def _parse_compressed_mode_from_header(self, header_bytes):
        """从ACF头中解析COMPRESSED_MODE值"""
        try:
            text = header_bytes.decode('utf-8')
            for line in text.split('\n'):
                if 'COMPRESSED_MODE' in line and ':' in line:
                    mode = line.split(':', 1)[1].strip()
                    return mode
        except Exception:
            pass
        return None

    def _compute_natural_size_mb(self, valid_entries):
        """计算当前输入文件合并后的自然输出大小（MB），返回浮点数。"""
        if not valid_entries:
            return 0.0
        max_end = 0
        for e in valid_entries:
            payload, _ = read_file_payload(e.filepath)
            end = e.offset + len(payload)
            if end > max_end:
                max_end = end
        return max_end / (1024.0 * 1024.0)

    def _compute_entries_data(self, valid_entries):
        """
        一次性读取所有有效输入文件的 payload，返回列表。
        用于 _on_convert 中避免重复读取文件。
        返回: [(FileEntry, payload_bytes, header_bytes_or_None), ...]
        """
        results = []
        for e in valid_entries:
            payload, header = read_file_payload(e.filepath)
            results.append((e, payload, header))
        return results

    def _auto_resize_entries(self):
        """自适应路径长度调整 Entry 宽度，路径缩短时也能缩回"""
        # 输出路径
        path = self.var_output_path.get()
        if path:
            self.ent_output_path.config(width=max(30, len(path) + 2))
        else:
            self.ent_output_path.config(width=30)
        # 输出文件名
        text = self.var_output_name.get()
        if text:
            self.ent_output_name.config(width=max(20, len(text) + 2))
        else:
            self.ent_output_name.config(width=20)
        # 输入路径条目统一对齐
        max_len = 50
        for e in self.file_entries:
            p = e.filepath
            if p and len(p) > max_len:
                max_len = len(p)
        unified = max_len + 2
        for e in self.file_entries:
            if hasattr(e, '_ent_path'):
                e._ent_path.config(width=unified)

    def _show_preview(self, header_text):
        self.acf_preview_text.config(state='normal')
        self.acf_preview_text.delete('1.0', tk.END)
        self.acf_preview_text.insert('1.0', header_text.rstrip('\n'))
        lines = header_text.rstrip('\n').split('\n')
        max_line_len = max(len(line) for line in lines) if lines else 0
        # ACF 文件头最长行（DEVICE_NAME）约 28 字符，确保至少 50 + 1 余量
        new_width = max(50, max_line_len + 1)
        self.acf_preview_text.config(width=new_width, state='disabled')

    def _update_state(self):
        types = self._get_input_types()
        valid_entries = [e for e in self.file_entries if e.is_valid]
        n = len(valid_entries)
        has_acf = self._has_acf_input()
        out_acf = self.var_out_acf.get()
        out_bin = self.var_out_bin.get()
        has_invalid = self._has_invalid_file_type()

        if not self.var_custom_name.get():
            if valid_entries:
                self.var_output_name.set(self._compute_default_basename(valid_entries))
            else:
                self.var_output_name.set('')
        self._auto_resize_entries()
        # H1D03 上下文变化时刷新 BIN 输入文件的格式信息
        self._refresh_all_format_info()

        if self.var_custom_name.get():
            name = self.var_output_name.get().strip()
            if name and not re.match(r'^[A-Za-z0-9_]+$', name):
                self.lbl_name_error.config(text="输出文件名格式错误，请修正！")
            else:
                self.lbl_name_error.config(text="")
        else:
            self.lbl_name_error.config(text="")

        if out_acf:
            self.acf_header_frame.pack(side=tk.LEFT, padx=(4, 0), after=self.frame_opts)
            self._sync_device_from_acf_input()
            self._sync_acf_mode_from_entries()
            # ACF 输出器件变化后，BIN 输入文件的 H1D03 上下文可能改变，刷新格式信息
            self._refresh_all_format_info()
            # 不支持码流压缩的器件限制
            device = self.var_device.get()
            if any(device.startswith(p) for p in ('H1C', 'H1D', 'H7', 'HR0')):
                self.var_compressed_mode.set('NO')
            self._update_acf_header_preview()
        else:
            self.acf_header_frame.pack_forget()

        # 动态调整窗口宽度（仅扩展，不设 minsize，允许用户手动缩小）
        self.root.update_idletasks()
        opts_w = self.frame_opts.winfo_reqwidth()
        entries_w = self.entries_frame.winfo_reqwidth()
        acf_extra = 0
        if out_acf and self.acf_header_frame.winfo_ismapped():
            acf_extra = self.acf_header_frame.winfo_reqwidth() + 10
        need_w = max(opts_w + acf_extra + 40, entries_w + 40)
        cur_w = self.root.winfo_width()
        if cur_w < need_w:
            self.root.geometry('%dx%d' % (need_w, self.root.winfo_height()))

        if out_acf and has_acf:
            self.cmb_device.config(state='disabled')
        elif out_acf:
            self.cmb_device.config(state='readonly')
        else:
            self.cmb_device.config(state='readonly')

        if out_acf and not has_acf and not self._device_confirmed:
            self.lbl_acf_hint.config(text="请选择确认器件型号", foreground='red')
        elif out_acf and has_acf:
            self.lbl_acf_hint.config(text="", foreground='gray')
        else:
            self.lbl_acf_hint.config(text="", foreground='gray')

        warn_text = ''
        if has_invalid:
            warn_text = '输入文件格式错误，请重新选择！'
        elif out_acf and has_acf:
            consistent, msg = self._check_device_consistency()
            if not consistent:
                warn_text = msg
        self.lbl_input_warn.config(text=warn_text)

        # --- 生成文件大小提示 ---
        natural_mb = self._compute_natural_size_mb(valid_entries)
        if self.var_size_mode.get() == 'auto':
            if n > 0:
                self.lbl_fixed_hint.config(text="当前 %.2f MB" % natural_mb, foreground='gray')
            else:
                self.lbl_fixed_hint.config(text="", foreground='gray')
            self.var_size_warn = False
        else:
            # 固定模式：检查用户设定值是否小于自然大小
            try:
                val = float(self.var_fixed_size.get())
            except (ValueError, TypeError):
                val = 0
            unit = self.cmb_size_unit.get()
            fixed_mb = val if unit == 'MB' else val / 1024.0
            if n > 0 and fixed_mb < natural_mb:
                self.lbl_fixed_hint.config(
                    text="请增大固定文件大小设定，最小 %.2f MB" % natural_mb,
                    foreground='red')
                self.var_size_warn = True
            else:
                self.lbl_fixed_hint.config(text="（最大 128 MB）", foreground='gray')
                self.var_size_warn = False

        hint = ''
        hint_is_warn = (n == 0)

        if n == 0:
            hint = '请选择有效的输入文件'
        elif n == 1:
            fmt_parts = []
            if out_bin:
                fmt_parts.append('BIN(AS)')
            if self.var_out_ps.get():
                fmt_parts.append('BIN(PS)')
            if out_acf:
                fmt_parts.append('ACF')
            fmt_str = ' + '.join(fmt_parts) if fmt_parts else '?'
            t = list(types)[0] if types else '?'
            hint = '%s -> %s 转换' % (t.upper(), fmt_str)
        else:
            if len(types) == 1:
                out_parts = []
                if out_bin:
                    out_parts.append('BIN(AS)')
                if self.var_out_ps.get():
                    out_parts.append('BIN(PS)')
                if out_acf:
                    out_parts.append('ACF')
                out_str = ' + '.join(out_parts) if out_parts else types.pop().upper()
                hint = '多文件合并 -> %s' % out_str
            else:
                hint = '混合输入（自动去除 ACF 头）'

        if hint_is_warn:
            self.lbl_convert_hint.config(text=hint, foreground='red')
        else:
            self.lbl_convert_hint.config(text=hint, foreground='gray')

        disabled = False

        if n == 0:
            disabled = True
        elif has_invalid:
            disabled = True
        elif warn_text:
            disabled = True
        elif not self.var_output_path.get().strip():
            disabled = True
        elif out_acf and not has_acf and not self._device_confirmed:
            disabled = True
        elif self.var_size_warn:
            disabled = True
        else:
            if not out_bin and not out_acf and not self.var_out_ps.get():
                disabled = True
            elif n == 1 and len(types) == 1:
                t = list(types)[0]
                first_entry = valid_entries[0]
                if first_entry.offset == 0:
                    if t == 'acf' and out_acf and not out_bin and not self.var_out_ps.get():
                        disabled = True
                    elif t == 'bin' and out_bin and not out_acf and not self.var_out_ps.get():
                        disabled = True
            if not disabled and self.var_custom_name.get():
                name = self.var_output_name.get().strip()
                if not name or not re.match(r'^[A-Za-z0-9_]+$', name):
                    disabled = True

        if disabled or n == 0:
            self.btn_convert.config(state='disabled', background='#f0f0f0')
        else:
            self.btn_convert.config(state='normal')
            if not self.working:
                self.btn_convert.config(background='#fff3cd')
        


    def _identify_bin_format(self, filepath, is_h1d03=False):
        """
        识别BIN文件格式：
        从去除ACF头之后的BIN数据中提取判断。
        - AS模式（标准）：同步头由16个32位数据'33 5a a5 cc'组成（64字节）
        - PS模式（标准）：同步头由15个32位'FF FF 00 00' + 1个32位'FF 00 FF 00'组成（64字节）
        - H1D03 器件：无同步头，ACF头之后直接是以'5A'打头的32位数据
          bits[23:22] = fm (Flash传输模式), bits[21:20] = cm (码流压缩模式)
        - 同步头之后紧随的32位数据 word0 中：
          bits[23:22] = fm (Flash传输模式)
          bits[21:20] = cm (码流压缩模式)
        参数 is_h1d03: 是否为 H1D03 器件格式（无同步头）
        返回: (mode_str, flash_str, compress_str, size_mb)
        """
        try:
            data = self._read_bin_payload(filepath)
            if len(data) < 8:
                return "Unknown", "Unknown", "Unknown", 0.0

            if is_h1d03:
                # H1D03 器件：无同步头，直接以'5A'打头的32位数据
                word0 = (data[0] << 24) | (data[1] << 16) | (data[2] << 8) | data[3]
                # 验证高字节为 0x5A
                if data[0] == 0x5A:
                    fm = (word0 >> 22) & 0x03   # bits[23:22]
                    cm = (word0 >> 20) & 0x03   # bits[21:20]
                    flash_map = {0: "单线", 1: "双线", 2: "四线", 3: "Unknown"}
                    comp_map = {0: "无", 1: "无", 2: "LZ", 3: "ZZ"}
                    size_mb = len(data) / (1024.0 * 1024.0)
                    return "AS", flash_map.get(fm, "Unknown"), comp_map.get(cm, "Unknown"), size_mb

                size_mb = len(data) / (1024.0 * 1024.0)
                return "Unknown", "Unknown", "Unknown", size_mb

            # 标准格式识别
            if len(data) < 72:
                size_mb = len(data) / (1024.0 * 1024.0)
                return "Unknown", "Unknown", "Unknown", size_mb

            # 检查AS模式：16个'33 5a a5 cc' (64字节)
            as_pattern = b'\x33\x5a\xa5\xcc' * 16
            if data.startswith(as_pattern):
                # 解析紧跟同步头之后的 word0（偏移64）
                word0 = (data[64] << 24) | (data[65] << 16) | (data[66] << 8) | data[67]
                fm = (word0 >> 22) & 0x03   # bits[23:22]
                cm = (word0 >> 20) & 0x03   # bits[21:20]
                flash_map = {0: "单线", 1: "双线", 2: "四线", 3: "Unknown"}
                comp_map = {0: "无", 1: "无", 2: "LZ", 3: "ZZ"}
                size_mb = len(data) / (1024.0 * 1024.0)
                return "AS", flash_map.get(fm, "Unknown"), comp_map.get(cm, "Unknown"), size_mb

            # 检查PS模式：15个'FF FF 00 00' + 1个'FF 00 FF 00' (64字节)
            ps_pattern = b'\xFF\xFF\x00\x00' * 15 + b'\xFF\x00\xFF\x00'
            if data.startswith(ps_pattern):
                # 解析紧跟PS同步头之后的 word0（偏移64）
                word0 = (data[64] << 24) | (data[65] << 16) | (data[66] << 8) | data[67]
                fm = (word0 >> 22) & 0x03   # bits[23:22]
                cm = (word0 >> 20) & 0x03   # bits[21:20]
                flash_map = {0: "单线", 1: "双线", 2: "四线", 3: "Unknown"}
                comp_map = {0: "无", 1: "无", 2: "LZ", 3: "ZZ"}
                size_mb = len(data) / (1024.0 * 1024.0)
                return "PS", flash_map.get(fm, "Unknown"), comp_map.get(cm, "Unknown"), size_mb

            # 兜底：检查是否为 H1D03 格式（以 0x5A 打头，无标准同步头）
            if data[0] == 0x5A and len(data) >= 4:
                word0 = (data[0] << 24) | (data[1] << 16) | (data[2] << 8) | data[3]
                fm = (word0 >> 22) & 0x03   # bits[23:22]
                cm = (word0 >> 20) & 0x03   # bits[21:20]
                flash_map = {0: "单线", 1: "双线", 2: "四线", 3: "Unknown"}
                comp_map = {0: "无", 1: "无", 2: "LZ", 3: "ZZ"}
                size_mb = len(data) / (1024.0 * 1024.0)
                return "AS", flash_map.get(fm, "Unknown"), comp_map.get(cm, "Unknown"), size_mb

            size_mb = len(data) / (1024.0 * 1024.0)
            return "Unknown", "Unknown", "Unknown", size_mb

        except Exception:
            return "Unknown", "Unknown", "Unknown", 0.0

    def _read_bin_payload(self, filepath):
        """读取文件的有效BIN数据（ACF文件跳过ACF头）"""
        with open(filepath, 'rb') as f:
            # 检查是否为ACF文件（以//开头）
            first_bytes = f.read(2)
            if first_bytes == b'//':
                f.seek(0)
                # 跳过ACF头
                while True:
                    pos = f.tell()
                    line = f.readline()
                    if not line:
                        break
                    if not line.startswith(b'//'):
                        f.seek(pos, 0)
                        break
                return f.read()
            else:
                f.seek(0)
                return f.read()



    def _get_input_types(self):
        types = set()
        for e in self.file_entries:
            if e.filepath and os.path.isfile(e.filepath) and e.file_type:
                types.add(e.file_type)
        return types

    # ---- 工具方法 ----

    def _set_btn_color(self, color):
        def _apply():
            try:
                self.btn_convert.config(background=color)
            except Exception:
                pass
        self.root.after(0, _apply)

    def _parse_fill_byte(self):
        try:
            s = self.var_fill_digits.get().strip()
            val = int(s, 16)
            if val < 0 or val > 0xFF:
                return None
            return val
        except (ValueError, TypeError):
            return None

    def _get_output_size_bytes(self, natural_size):
        if self.var_size_mode.get() == 'auto':
            return natural_size
        try:
            val = float(self.var_fixed_size.get())
        except (ValueError, TypeError):
            return natural_size
        unit = self.cmb_size_unit.get()
        if unit == 'KB':
            fixed = int(val * 1024)
        else:
            fixed = int(val * 1024 * 1024)
        if fixed > 128 * 1024 * 1024:
            return None
        return fixed

    def _get_custom_basename(self, valid_entries):
        if not self.var_custom_name.get():
            return None
        name = self.var_output_name.get().strip()
        if not name or not re.match(r'^[A-Za-z0-9_]+$', name):
            return None
        return name

    def _get_output_basename(self, sorted_entries):
        custom = self._get_custom_basename(sorted_entries)
        if custom:
            return custom
        if len(sorted_entries) == 1:
            return os.path.splitext(os.path.basename(sorted_entries[0].filepath))[0]
        else:
            names = [os.path.splitext(os.path.basename(e.filepath))[0] for e in sorted_entries]
            if len(names) <= 3:
                return '_and_'.join(names)
            else:
                return '%s_and_%s_and_more_%d' % (names[0], names[1], len(names))

    def _update_header_datetime(self, header_bytes):
        """保持 ACF 文件头的 GENERATOR 等信息不变，仅更新 DATE & TIME 行"""
        import re as _re
        now = datetime.datetime.now()
        new_datetime = now.strftime('%b %d %Y - %H:%M:%S')
        header_str = header_bytes.decode('utf-8', errors='replace')
        updated = _re.sub(
            r'//    DATE & TIME:.*',
            '//    DATE & TIME: %s' % new_datetime,
            header_str
        )
        return (updated + '\n').encode('utf-8')

    def _replace_header_field(self, header_bytes, field_name, new_value):
        """替换 ACF 文件头中指定字段的值，保持其他行不变"""
        import re as _re
        header_str = header_bytes.decode('utf-8', errors='replace')
        updated = _re.sub(
            r'//%s:\s*\S+' % field_name,
            '//%s: %s' % (field_name, new_value),
            header_str
        )
        return (updated + '\n').encode('utf-8')

    def _get_acf_header(self, payloads):
        user_device = self.var_device.get()
        compressed_mode = self.var_compressed_mode.get()
        for addr, payload, header, filepath, ftype in payloads:
            if ftype == 'acf' and header:
                acf_device = parse_device_from_header(header)
                # 保持原始 GENERATOR，仅更新 DATE & TIME
                updated_header = self._update_header_datetime(header)
                if acf_device and acf_device != user_device:
                    # 用户更改了 DEVICE_NAME：替换该行，保持 GENERATOR
                    updated_header = self._replace_header_field(updated_header, 'DEVICE_NAME', user_device)
                    src_mode = self._parse_compressed_mode_from_header(header)
                    if src_mode:
                        updated_header = self._replace_header_field(updated_header, 'COMPRESSED_MODE', src_mode)
                    return updated_header, '来源: %s (DEVICE_NAME: %s)' % (os.path.basename(filepath), user_device)
                else:
                    return updated_header, '来源: %s' % os.path.basename(filepath)
        header = build_acf_header(user_device, compressed_mode)
        return header, '模板生成 (DEVICE_NAME: %s)' % user_device

    # ---- 日志 ----

    def _log(self, msg):
        def _append():
            ts = datetime.datetime.now().strftime('%H:%M:%S')
            self.log_text.config(state='normal')
            self.log_text.insert(tk.END, "[%s] %s\n" % (ts, msg))
            self.log_text.see(tk.END)
            self.log_text.config(state='disabled')
        self.root.after(0, _append)

    def _clear_log(self):
        self.log_text.config(state='normal')
        self.log_text.delete('1.0', tk.END)
        self.log_text.config(state='disabled')

    # ---- 执行 ----

    def _on_convert(self):
        if self.working:
            return

        # 转换前重新检测所有输入文件是否存在
        missing = []
        for e in self.file_entries:
            if e.filepath and e.filepath.strip():
                if not os.path.isfile(e.filepath):
                    missing.append(e)
        if missing:
            names = "\n".join("  %s" % e.filepath for e in missing)
            messagebox.showwarning("文件不存在",
                    "以下输入文件路径已不存在，已自动清除：\n\n%s" % names,
                    parent=self.root)
            for e in missing:
                e.filepath = ''
                e.file_type = ''
                e.size = 0
            self._render_entries()
            self._update_state()

        for e in self.file_entries:
            if e.filepath and e.filepath.strip() and os.path.isfile(e.filepath):
                if e.file_type not in ('acf', 'bin'):
                    messagebox.showerror(
                        "文件类型错误",
                        "输入文件必须是 .acf 或 .bin 格式。\n\n"
                        "当前选择的文件:\n  %s\n\n"
                        "扩展名为 \"%s\", 不受支持。" % (
                            e.filepath, os.path.splitext(e.filepath)[1]),
                        parent=self.root)
                    return

        valid_entries = [e for e in self.file_entries if e.is_valid]
        if not valid_entries:
            messagebox.showwarning("提示", "没有有效的输入文件！", parent=self.root)
            return

        for e in valid_entries:
            if e.offset is None:
                messagebox.showerror("错误",
                                      "文件 \"%s\" 的偏移地址格式无效！" % e.filepath,
                                      parent=self.root)
                return

        out_acf = self.var_out_acf.get()
        has_acf = self._has_acf_input()
        if out_acf and has_acf:
            consistent, msg = self._check_device_consistency()
            if not consistent:
                messagebox.showerror("错误", msg, parent=self.root)
                return

        fill_byte = self._parse_fill_byte()
        if fill_byte is None:
            messagebox.showerror("错误",
                                  "填充值格式无效！请输入十六进制值（00 ~ FF）。",
                                  parent=self.root)
            return

        output_dir = self.var_output_path.get().strip()
        if not output_dir:
            messagebox.showwarning("提示", "请指定输出文件位置！", parent=self.root)
            return
        if not os.path.isdir(output_dir):
            messagebox.showerror("错误", "输出路径不存在:\n%s" % output_dir,
                                  parent=self.root)
            return

        out_bin = self.var_out_bin.get()
        out_ps = self.var_out_ps.get()
        if not out_bin and not out_acf and not out_ps:
            messagebox.showwarning("提示", "请至少选择一种输出格式！", parent=self.root)
            return

        if self.var_custom_name.get():
            name = self.var_output_name.get().strip()
            if not name:
                messagebox.showwarning("提示", "请输入输出文件名！", parent=self.root)
                return
            if not re.match(r'^[A-Za-z0-9_]+$', name):
                messagebox.showerror("错误",
                                      "输出文件名仅支持英文、数字和下划线！\n当前输入: \"%s\"" % name,
                                      parent=self.root)
                return

        if self.var_size_mode.get() == 'fixed':
            try:
                val = float(self.var_fixed_size.get())
            except (ValueError, TypeError):
                messagebox.showerror("错误", "固定大小数值无效！", parent=self.root)
                return
            unit = self.cmb_size_unit.get()
            if unit == 'KB':
                fixed = val * 1024
            else:
                fixed = val * 1024 * 1024
            if fixed > 128 * 1024 * 1024:
                messagebox.showerror("错误", "固定大小超出上限 128 MB！", parent=self.root)
                return

        sorted_entries = sorted(valid_entries, key=lambda e: e.offset)

        # 一次性读取所有文件数据（避免后续重复 I/O）
        entries_data = self._compute_entries_data(sorted_entries)
        max_end = 0
        for e, payload, _ in entries_data:
            end = e.offset + len(payload)
            if end > max_end:
                max_end = end

        if self.var_size_mode.get() == 'fixed':
            try:
                val = float(self.var_fixed_size.get())
            except (ValueError, TypeError):
                val = 0
            unit = self.cmb_size_unit.get()
            if unit == 'KB':
                fixed = val * 1024
            else:
                fixed = val * 1024 * 1024
            if max_end > fixed:
                natural_mb = max_end / (1024 * 1024)
                fixed_mb = fixed / (1024 * 1024)
                messagebox.showerror(
                    "文件大小超出",
                    "合并文件的自然大小（%.2f MB）超出了您设定的固定大小（%.2f MB）。\n\n"
                    "请修改固定大小为一个更大的值，或切换为\"可变（自动）\"模式。" % (
                        natural_mb, fixed_mb),
                    parent=self.root)
                return

        for i in range(len(entries_data) - 1):
            e_i, payload_i, _ = entries_data[i]
            e_next, _, _ = entries_data[i + 1]
            end_i = e_i.offset + len(payload_i)
            if e_next.offset < end_i:
                messagebox.showerror(
                    "错误",
                    "文件 \"%s\"（偏移 0x%x，"
                    "大小 0x%x，结束 0x%x）"
                    "与文件 \"%s\""
                    "（偏移 0x%x）存在地址重叠！" % (
                        e_i.filepath, e_i.offset,
                        len(payload_i), end_i,
                        e_next.filepath, e_next.offset),
                    parent=self.root)
                return

        custom_base = self._get_custom_basename(sorted_entries)

        self.working = True
        self.btn_convert.config(state='disabled', background='#6cb4ee')

        thread = threading.Thread(
            target=self._do_convert,
            args=(sorted_entries, output_dir, out_bin, out_ps, out_acf, fill_byte, custom_base),
            daemon=True)
        thread.start()

    def _do_convert(self, sorted_entries, output_dir, out_bin, out_ps, out_acf, fill_byte, custom_base):
        fill = bytes([fill_byte])
        try:
            self._log("========== 开始处理 ==========")

            input_types = self._get_input_types()
            self._log("输入文件数: %d" % len(sorted_entries))
            self._log("输入类型: %s" % ', '.join(t.upper() for t in sorted(input_types)))
            self._log("填充值: 0x%02X" % fill_byte)

            payloads = []
            for e in sorted_entries:
                payload, header = read_file_payload(e.filepath)
                fsize = os.path.getsize(e.filepath)
                self._log("  [%s] %s" % (e.file_type.upper(), os.path.basename(e.filepath)))
                self._log("    文件大小: 0x%x (%d bytes)" % (fsize, fsize))
                if e.file_type == 'acf' and header:
                    self._log("    文件头: %d bytes, 有效数据: 0x%x (%d bytes)" % (
                        len(header), len(payload), len(payload)))
                else:
                    self._log("    有效数据: 0x%x (%d bytes)" % (len(payload), len(payload)))
                payloads.append((e.offset, payload, header, e.filepath, e.file_type))

            max_end = 0
            for addr, payload, _, _, _ in payloads:
                end = addr + len(payload)
                if end > max_end:
                    max_end = end

            bin_data = bytearray(fill * max_end)
            for addr, payload, _, _, _ in payloads:
                bin_data[addr:addr + len(payload)] = payload

            self._log("合并后自然大小: 0x%x (%d bytes)" % (len(bin_data), len(bin_data)))

            output_size = self._get_output_size_bytes(len(bin_data))
            if output_size is None:
                self._log("错误: 固定大小超出 128 MB 上限！")
                self.root.after(0, lambda: messagebox.showerror(
                    "错误", "固定大小超出 128 MB 上限！", parent=self.root))
                return

            if output_size > len(bin_data):
                bin_data.extend(fill * (output_size - len(bin_data)))
                self._log("填充至固定大小: 0x%x (%d bytes)" % (output_size, output_size))
            elif output_size < len(bin_data):
                self._log("警告: 固定大小 0x%x 小于自然大小 0x%x，数据将被截断！" % (
                    output_size, len(bin_data)))
                bin_data = bin_data[:output_size]

            if custom_base:
                base = custom_base
            else:
                base = self._get_output_basename(sorted_entries)

            for addr, payload, header, filepath, ftype in payloads:
                if ftype == 'acf':
                    bin_save_path = os.path.join(
                        output_dir,
                        os.path.splitext(os.path.basename(filepath))[0] + '.bin')
                    with open(bin_save_path, 'wb') as f:
                        f.write(payload)
                    self._log("保存去除文件头后的 BIN: %s" % bin_save_path.replace(os.sep, '/'))

            if out_bin:
                bin_out_path = os.path.join(output_dir, base + '.bin')
                with open(bin_out_path, 'wb') as f:
                    f.write(bin_data)
                out_size = os.path.getsize(bin_out_path)
                self._log("输出 BIN(AS): %s" % bin_out_path.replace(os.sep, '/'))
                self._log("  大小: 0x%x (%d bytes)" % (out_size, out_size))
            elif out_acf and not out_bin:
                # 仅输出 ACF 时，也保存合并后的 BIN 文件
                bin_out_path = os.path.join(output_dir, base + '.bin')
                with open(bin_out_path, 'wb') as f:
                    f.write(bin_data)
                out_size = os.path.getsize(bin_out_path)
                self._log("保存合并后 BIN: %s" % bin_out_path.replace(os.sep, '/'))
                self._log("  大小: 0x%x (%d bytes)" % (out_size, out_size))

            if out_ps:
                # 生成 PS 同步头：15个32位'FF FF 00 00' + 1个32位'FF 00 FF 00'
                ps_sync = b'\xFF\xFF\x00\x00' * 15 + b'\xFF\x00\xFF\x00'
                is_h1d03 = self._is_h1d03_context()
                if is_h1d03:
                    # H1D03 器件：BIN(AS) 无同步头，PS 同步头插入到数据最前面
                    ps_data = bytearray(ps_sync + bin_data)
                    self._log("BIN(PS): H1D03 器件，PS 同步头插入到数据前")
                else:
                    # 标准器件：将 AS 同步头（前64字节）替换为 PS 同步头
                    ps_data = bytearray(ps_sync + bin_data[64:])
                    self._log("BIN(PS): 标准器件，AS 同步头替换为 PS 同步头")
                ps_out_path = os.path.join(output_dir, base + '_ps.bin')
                with open(ps_out_path, 'wb') as f:
                    f.write(ps_data)
                out_size = os.path.getsize(ps_out_path)
                self._log("输出 BIN(PS): %s" % ps_out_path.replace(os.sep, '/'))
                self._log("  大小: 0x%x (%d bytes)" % (out_size, out_size))

            if out_acf:
                acf_header, header_desc = self._get_acf_header(payloads)
                acf_out_path = os.path.join(output_dir, base + '.acf')
                with open(acf_out_path, 'wb') as f:
                    f.write(acf_header)
                    f.write(bin_data)

                self._log("输出 ACF: %s" % acf_out_path.replace(os.sep, '/'))
                self._log("  ACF 头部 %s" % header_desc)
                self._log("  头部大小: %d bytes" % len(acf_header))
                out_size = os.path.getsize(acf_out_path)
                self._log("  总大小: 0x%x (%d bytes)" % (out_size, out_size))

            self._log("========== 处理完成 ==========")
            self._set_btn_color('#90ee90')

        except Exception as exc:
            err_msg = str(exc)
            self._log("错误: %s" % err_msg)
            self.root.after(0, lambda msg=err_msg: messagebox.showerror("处理错误", msg,
                                                              parent=self.root))
        finally:
            self.working = False
            self.root.after(0, self._update_state)

    def _save_as_default(self, silent=False):
        """将当前配置和GUI参数设为默认，下次启动自动恢复"""
        config = {
            'window_geometry': self.root.geometry(),
            'file_entries': [
                {'filepath': e.filepath, 'offset_digits': e.offset_digits}
                for e in self.file_entries
            ],
            'output_path': self.var_output_path.get(),
            'custom_name_enabled': self.var_custom_name.get(),
            'output_name': self.var_output_name.get() if self.var_custom_name.get() else '',
            'size_mode': self.var_size_mode.get(),
            'fixed_size': int(self.var_fixed_size.get()) if self.var_fixed_size.get().isdigit() else 0,
            'size_unit': self.cmb_size_unit.get(),
            'fill_digits': self.var_fill_digits.get(),
            'out_formats': {
                'acf': self.var_out_acf.get(),
                'bin': self.var_out_bin.get(),
                'ps': self.var_out_ps.get()
            },
            'device_model': self.var_device.get() if self.var_out_acf.get() else '',
        }
        try:
            with open(self.default_config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            if not silent:
                messagebox.showinfo("设为默认", "当前配置已设为默认参数。\n下次启动软件时将自动恢复。",
                                    parent=self.root)
        except Exception as e:
            if not silent:
                    messagebox.showerror("保存失败", "保存默认配置失败: %s" % e, parent=self.root)

    def _restore_defaults(self):
        """恢复到软件初始默认状态（删除默认配置文件并重置所有参数）"""
        if not messagebox.askyesno("恢复初始设置",
                "确定要恢复到软件初始默认状态吗？\n\n将删除已保存的默认配置，并重置所有参数。",
                parent=self.root):
            return

        # 删除默认配置文件
        if os.path.exists(self.default_config_file):
            try:
                os.remove(self.default_config_file)
            except Exception:
                pass

        # 重置所有参数
        self.file_entries.clear()
        self._add_file_entry(offset_digits='0')
        self._add_file_entry(offset_digits='200000')
        self.var_output_path.set('')
        self._user_set_output_path = False
        self.var_custom_name.set(False)
        self.var_output_name.set('')
        self.ent_output_name.config(state='disabled')
        self.var_size_mode.set('auto')
        self.var_fixed_size.set('8')
        self.cmb_size_unit.set('MB')
        self.var_fill_digits.set('FF')
        self.var_out_bin.set(True)
        self.var_out_acf.set(False)
        self.var_out_ps.set(False)
        self.var_device.set(DEFAULT_DEVICE)
        self.var_compressed_mode.set('NO')
        self.var_flash_mode.set('00')
        self._device_confirmed = False
        # 清空日志
        self._clear_log()
        # 恢复默认窗口尺寸
        self.root.minsize(780, 680)
        self.root.geometry("780x680")
        self._update_state()

        messagebox.showinfo("恢复初始设置", "已恢复到软件初始默认状态。", parent=self.root)

    def _load_default_config(self):
        """从默认配置文件恢复参数（在 _build_ui 之后调用）"""
        if not os.path.exists(self.default_config_file):
            return
        try:
            with open(self.default_config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)

            # 恢复窗口尺寸
            if 'window_geometry' in config:
                self.root.minsize(780, 680)
                self.root.geometry(config['window_geometry'])

            # 恢复输入文件列表（检查文件是否存在）
            if 'file_entries' in config and config['file_entries']:
                entries_data = config['file_entries']
                self.file_entries.clear()
                missing_files = []
                for ed in entries_data:
                    fp = ed.get('filepath', '')
                    entry = FileEntry(filepath=fp,
                                      offset_digits=ed.get('offset_digits', '0'))
                    self.file_entries.append(entry)
                    if fp and not os.path.isfile(fp):
                        missing_files.append(fp)
                        entry.filepath = ''
                self._render_entries()

                if missing_files:
                    msg = "以下文件路径已不存在，已清除对应路径设定：\n\n" + "\n".join(missing_files)
                    messagebox.showwarning("配置恢复提示", msg, parent=self.root)
                    self._save_as_default(silent=True)

            # 恢复输出路径
            if 'output_path' in config and config['output_path']:
                self.var_output_path.set(config['output_path'])
                self._user_set_output_path = True

            # 恢复输出文件名
            if 'custom_name_enabled' in config:
                self.var_custom_name.set(config['custom_name_enabled'])
                if config.get('custom_name_enabled', False) and 'output_name' in config:
                    self.var_output_name.set(config['output_name'])
                    self.ent_output_name.config(state='normal')

            # 恢复文件大小模式
            if 'size_mode' in config:
                self.var_size_mode.set(config['size_mode'])
            if 'fixed_size' in config:
                self.var_fixed_size.set(str(config['fixed_size']))
            if 'size_unit' in config:
                self.cmb_size_unit.set(config['size_unit'])

            # 恢复填充值
            if 'fill_digits' in config:
                self.var_fill_digits.set(config['fill_digits'])

            # 恢复输出格式
            if 'out_formats' in config:
                out_formats = config['out_formats']
                self.var_out_acf.set(out_formats.get('acf', False))
                self.var_out_bin.set(out_formats.get('bin', False))
                self.var_out_ps.set(out_formats.get('ps', False))
                if out_formats.get('acf', False) and 'device_model' in config:
                    self.var_device.set(config['device_model'])

            # 恢复完成后更新状态（触发 ACF 头重新扫描）
            self._update_state()

        except Exception as e:
            print("加载默认配置失败: %s" % e)


def main():
    root = tk.Tk()
    app = AcfMergeApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
