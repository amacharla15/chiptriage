# Builds every PicoRV32 instruction test as its own program (upstream links them all into one).
import glob
import os
import shutil
import subprocess

CC = "riscv64-unknown-elf-gcc"
FLAGS = ["-mabi=ilp32", "-march=rv32im"]

# upstream prints "ERROR" and stops. this also prints which case failed, as two letters (A=0 ... P=15)
OLD = "\tsw\ta4,0(a0);\t\t\\\n\tebreak;"
NEW = """\tsw\ta4,0(a0);\t\t\\
\tsrli\ta4,TESTNUM,4;\t\t\\
\tandi\ta4,a4,15;\t\t\\
\taddi\ta4,a4,'A';\t\t\\
\tsw\ta4,0(a0);\t\t\\
\tandi\ta4,TESTNUM,15;\t\t\\
\taddi\ta4,a4,'A';\t\t\\
\tsw\ta4,0(a0);\t\t\\
\taddi\ta4,zero,'\\n';\t\t\\
\tsw\ta4,0(a0);\t\t\\
\tebreak;"""

shutil.rmtree("build", ignore_errors=True)
os.makedirs("build/src")
for f in glob.glob("picorv32/tests/*.S") + glob.glob("picorv32/tests/*.h"):
    shutil.copy(f, "build/src")

header = open("build/src/riscv_test.h").read()
assert OLD in header
header = header.replace(OLD, NEW)
open("build/src/riscv_test.h", "w").write(header)

count = 0
for f in sorted(glob.glob("build/src/*.S")):
    name = os.path.basename(f)[:-2]
    out = "build/" + name
    ret = name + "_ret"
    subprocess.run([CC, "-c"] + FLAGS + ["-DTEST_FUNC_NAME=" + name, '-DTEST_FUNC_TXT="' + name + '"',
                    "-DTEST_FUNC_RET=" + ret, "-o", out + ".o", f], check=True)
    subprocess.run([CC, "-c"] + FLAGS + ["-DTNAME=" + name, "-DTRET=" + ret,
                    "-o", out + "_start.o", "start_one.S"], check=True)
    subprocess.run([CC] + FLAGS + ["-nostdlib", "-Wl,--build-id=none,--no-warn-rwx-segments,-T,picorv32/firmware/sections.lds",
                    "-o", out + ".elf", out + "_start.o", out + ".o"], check=True)
    subprocess.run(["riscv64-unknown-elf-objcopy", "-O", "binary", out + ".elf", out + ".bin"], check=True)
    hexfile = open(out + ".hex", "w")
    subprocess.run(["python3", "picorv32/firmware/makehex.py", out + ".bin", "32768"], stdout=hexfile, check=True)
    hexfile.close()
    count += 1
print("built", count, "tests")
