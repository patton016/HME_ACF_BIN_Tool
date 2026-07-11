#!/usr/bin/python

import os, sys, getopt


def log(msg):
    print(msg)


def binmerge(bin0, bin1, addr, output):
    """
    合并两个纯 BIN 文件（无 ACF 文件头）。
    将 bin0 的内容放在 0 地址起始，bin1 的内容放在 addr 地址起始，
    中间空缺部分填充 0xFF，生成合并后的 BIN 文件。

    用法与 acfmerge_to_bin.py 类似，但输入文件为 .bin 格式（无需去除文件头）。
    """
    log("")
    log("Start to merge the BIN files.")

    sbin0 = os.path.getsize(bin0)
    sbin1 = os.path.getsize(bin1)
    log("bin0 file size: 0x%x (%d bytes)." % (sbin0, sbin0))
    log("bin1 file size: 0x%x (%d bytes)." % (sbin1, sbin1))

    # ---------- 读取 bin0 ----------
    with open(bin0, 'rb') as fbin0:
        data0 = fbin0.read()
    log("bin0 data size: 0x%x (%d bytes)." % (len(data0), len(data0)))

    # ---------- 写入 boot 数据从 0 地址 ----------
    with open(output, 'wb') as foutput:
        foutput.write(data0)

        # ---------- 填充 0xFF 至 addr ----------
        fill_len = addr - len(data0)
        if fill_len > 0:
            foutput.write(b'\xff' * fill_len)
            log("Fill 0xFF: %d bytes (0x%x) to reach address 0x%x." % (fill_len, fill_len, addr))
        elif fill_len < 0:
            log("Warning: bin0 data (0x%x) exceeds target address (0x%x). No fill." % (len(data0), addr))

        # ---------- 读取并写入 bin1 ----------
        with open(bin1, 'rb') as fbin1:
            data1 = fbin1.read()
        log("bin1 data size: 0x%x (%d bytes)." % (len(data1), len(data1)))
        foutput.write(data1)

    output_size = os.path.getsize(output)
    log("Output file size: 0x%x (%d bytes)." % (output_size, output_size))
    log("Merge files finished.")
    return 0


def usage():
    print("    Usage: %s -c <bin0> -d <bin1> -a <addr> -o <output>" % __file__)
    print("    Type '-m [--man]' for usage!")


def manpage():
    print("    -c [--bin0]: Specify boot BIN file (e.g. boot_p2.bin).")
    print("    -d [--bin1]: Specify app BIN file (e.g. app_p2.bin / boot_h7.bin).")
    print("    -a [--addr]: Specify app BIN start address in hex (e.g. 0x400000).")
    print("    -o [--output]: Specify output BIN file path.")


def main():
    print("")
    try:
        opts, args = getopt.getopt(sys.argv[1:], "mc:d:a:o:", ["man", "bin0", "bin1", "addr", "output"])
    except getopt.GetoptError:
        usage()
        sys.exit(1)

    bin0 = ""
    bin1 = ""
    addr = 0x0
    output = ""
    for o, v in opts:
        if o in ("-m", "--man"):
            manpage()
            sys.exit(1)
        elif o in ("-c", "--bin0"):
            bin0 = v
        elif o in ("-d", "--bin1"):
            bin1 = v
        elif o in ("-a", "--addr"):
            addr = int(v, 16)
        elif o in ("-o", "--output"):
            output = v
        else:
            usage()

    if bin0 != "" and bin1 != "" and output != "":
        if addr <= 0 or addr >= 0x2000000:
            log("Warning: addr 0x%x out of valid range (0x1 ~ 0x1ffffff), defaulting to 0x400000." % addr)
            addr = 0x400000

        log("bin0 file: %s" % bin0)
        log("bin1 file: %s" % bin1)
        log("app start addr: 0x%x" % addr)
        log("output file: %s" % output)

        code = binmerge(bin0, bin1, addr, output)
        sys.exit(code)
    else:
        usage()
        sys.exit(1)


if __name__ == "__main__":
    main()
