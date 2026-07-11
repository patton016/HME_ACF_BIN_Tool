#!/usr/bin/python

import os, sys, getopt


def log(msg):
    print(msg)


def read_acf_header(filepath):
    """读取 ACF 文件的注释头部分（所有以 // 开头的行），返回 header bytes。
    不含文件头的数据部分不在此函数中处理。"""
    header_bytes = b''
    with open(filepath, 'rb') as f:
        while True:
            pos = f.tell()
            line = f.readline()
            if not line:
                break  # EOF
            if not line.startswith(b'//'):
                break  # 非注释行，停止
            header_bytes += line
    return header_bytes


def skip_acf_header(f):
    """跳过 ACF 文件开头的 // 注释头。
    读取完成后文件指针指向有效数据起始位置。返回跳过的字节数。"""
    header_len = 0
    while True:
        pos = f.tell()
        line = f.readline()
        if not line:
            break  # EOF
        if not line.startswith(b'//'):
            f.seek(pos, 0)  # 回退到非注释行起始
            break
        header_len += len(line)
    return header_len


def acfmerge(acf0, acf1, addr, output):
    """
    生成 ACF 文件：先按 acfmerge_to_bin 的逻辑生成 bin 数据，
    然后在 0 地址插入 acf0 的文件头，后续数据整体后移。

    步骤：
    1. 去除 acf0 和 acf1 的文件头，得到 boot_payload 和 app_payload
    2. 拼接: boot_payload + 0xFF填充至addr + app_payload = bin_data
    3. 读取 acf0 的文件头 header
    4. 输出: header + bin_data
    """
    log("")
    log("Start to merge the files (generate ACF).")

    sacf0 = os.path.getsize(acf0)
    sacf1 = os.path.getsize(acf1)
    log("acf0 file size: 0x%x (%d bytes)." % (sacf0, sacf0))
    log("acf1 file size: 0x%x (%d bytes)." % (sacf1, sacf1))

    # ---------- 读取 acf0 的文件头 ----------
    header = read_acf_header(acf0)
    log("acf0 header length: %d bytes." % len(header))

    # ---------- 读取 acf0 有效数据（去除文件头） ----------
    with open(acf0, 'rb') as facf0:
        hdr_len0 = skip_acf_header(facf0)
        data0 = facf0.read()
    log("acf0 payload size: 0x%x (%d bytes)." % (len(data0), len(data0)))

    # ---------- 读取 acf1 有效数据（去除文件头） ----------
    with open(acf1, 'rb') as facf1:
        hdr_len1 = skip_acf_header(facf1)
        log("acf1 header length: %d bytes." % hdr_len1)
        data1 = facf1.read()
    log("acf1 payload size: 0x%x (%d bytes)." % (len(data1), len(data1)))

    # ---------- 构造 bin 数据（与 acfmerge_to_bin.py 逻辑一致） ----------
    bin_data = bytearray(data0)

    # 填充 0xFF 至 addr
    fill_len = addr - len(data0)
    if fill_len > 0:
        bin_data.extend(b'\xff' * fill_len)
        log("Fill 0xFF: %d bytes (0x%x) to reach address 0x%x." % (fill_len, fill_len, addr))
    elif fill_len < 0:
        log("Warning: acf0 payload (0x%x) exceeds target address (0x%x). No fill." % (len(data0), addr))

    # 追加 app 数据
    bin_data.extend(data1)

    # ---------- 写入 ACF 文件：header + bin_data ----------
    with open(output, 'wb') as foutput:
        foutput.write(header)
        foutput.write(bin_data)

    output_size = os.path.getsize(output)
    log("Output file size: 0x%x (%d bytes)." % (output_size, output_size))
    log("  (header: %d + bin_data: %d)" % (len(header), len(bin_data)))
    log("Merge files finished.")
    return 0


def usage():
    print("    Usage: %s -c <acf0> -d <acf1> -a <addr> -o <output>" % __file__)
    print("    Type '-m [--man]' for usage!")


def manpage():
    print("    -c [--acf0]: Specify boot ACF file (e.g. boot_p2.acf).")
    print("    -d [--acf1]: Specify app ACF file (e.g. app_p2.acf).")
    print("    -a [--addr]: Specify app BIN start address in hex (e.g. 0x400000).")
    print("    -o [--output]: Specify output ACF file path.")


def main():
    print("")
    try:
        opts, args = getopt.getopt(sys.argv[1:], "mc:d:a:o:", ["man", "acf0", "acf1", "addr", "output"])
    except getopt.GetoptError:
        usage()
        sys.exit(1)

    acf0 = ""
    acf1 = ""
    addr = 0x0
    output = ""
    for o, v in opts:
        if o in ("-m", "--man"):
            manpage()
            sys.exit(1)
        elif o in ("-c", "--acf0"):
            acf0 = v
        elif o in ("-d", "--acf1"):
            acf1 = v
        elif o in ("-a", "--addr"):
            addr = int(v, 16)
        elif o in ("-o", "--output"):
            output = v
        else:
            usage()

    if acf0 != "" and acf1 != "" and output != "":
        if addr <= 0 or addr >= 0x2000000:
            log("Warning: addr 0x%x out of valid range (0x1 ~ 0x1ffffff), defaulting to 0x400000." % addr)
            addr = 0x400000

        log("acf0 file: %s" % acf0)
        log("acf1 file: %s" % acf1)
        log("app start addr: 0x%x" % addr)
        log("output file: %s" % output)

        code = acfmerge(acf0, acf1, addr, output)
        sys.exit(code)
    else:
        usage()
        sys.exit(1)


if __name__ == "__main__":
    main()
