#!/usr/bin/python

import os, sys, getopt


def log(msg):
    print(msg)


def skip_acf_header(f):
    """跳过 ACF 文件开头的 // 注释头，返回注释头的字节长度。
    读取完成后文件指针指向有效数据起始位置。"""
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


def acf_to_bin_path(acf_path):
    """将 ACF 文件路径转换为对应的 BIN 文件路径。
    例如: ./p2/boot_p2.acf -> ./p2/boot_p2.bin"""
    return os.path.splitext(acf_path)[0] + '.bin'


def acfmerge(acf0, acf1, addr, output):
    log("")
    log("Start to merge the files (generate BIN).")

    sacf0 = os.path.getsize(acf0)
    sacf1 = os.path.getsize(acf1)
    log("acf0 file size: 0x%x (%d bytes)." % (sacf0, sacf0))
    log("acf1 file size: 0x%x (%d bytes)." % (sacf1, sacf1))

    # ---------- 读取 acf0，去除文件头 ----------
    with open(acf0, 'rb') as facf0:
        hdr_len0 = skip_acf_header(facf0)
        log("acf0 header length: %d bytes." % hdr_len0)
        data0 = facf0.read()  # 读取剩余全部有效数据
    log("acf0 payload size: 0x%x (%d bytes)." % (len(data0), len(data0)))

    # ---------- 保存 acf0 的有效数据为 .bin 文件 ----------
    bin0_path = acf_to_bin_path(acf0)
    with open(bin0_path, 'wb') as fbin0:
        fbin0.write(data0)
    log("Saved acf0 payload as: %s" % bin0_path)

    # ---------- 读取 acf1，去除文件头 ----------
    with open(acf1, 'rb') as facf1:
        hdr_len1 = skip_acf_header(facf1)
        log("acf1 header length: %d bytes." % hdr_len1)
        data1 = facf1.read()
    log("acf1 payload size: 0x%x (%d bytes)." % (len(data1), len(data1)))

    # ---------- 保存 acf1 的有效数据为 .bin 文件 ----------
    bin1_path = acf_to_bin_path(acf1)
    with open(bin1_path, 'wb') as fbin1:
        fbin1.write(data1)
    log("Saved acf1 payload as: %s" % bin1_path)

    # ---------- 合并写入输出文件 ----------
    with open(output, 'wb') as foutput:
        # 写入 boot 数据从 0 地址
        foutput.write(data0)

        # 填充 0xFF 至 addr
        fill_len = addr - len(data0)
        if fill_len > 0:
            foutput.write(b'\xff' * fill_len)
            log("Fill 0xFF: %d bytes (0x%x) to reach address 0x%x." % (fill_len, fill_len, addr))
        elif fill_len < 0:
            log("Warning: acf0 payload (0x%x) exceeds target address (0x%x). No fill." % (len(data0), addr))

        # 写入 app 数据从 addr 地址
        foutput.write(data1)

    output_size = os.path.getsize(output)
    log("Output file size: 0x%x (%d bytes)." % (output_size, output_size))
    log("Merge files finished.")
    return 0


def usage():
    print("    Usage: %s -c <acf0> -d <acf1> -a <addr> -o <output>" % __file__)
    print("    Type '-m [--man]' for usage!")


def manpage():
    print("    -c [--acf0]: Specify boot ACF file (e.g. boot_p2.acf).")
    print("    -d [--acf1]: Specify app ACF file (e.g. app_p2.acf).")
    print("    -a [--addr]: Specify app BIN start address in hex (e.g. 0x400000).")
    print("    -o [--output]: Specify output BIN file path.")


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
