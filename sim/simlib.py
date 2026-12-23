import glob
import os
import re
import subprocess

MAX_CYCLES = 60000   # upstream allows 1000000, which makes a hang take over 40 seconds


def all_tests():
    names = []
    for f in glob.glob("build/*.hex"):
        names.append(os.path.basename(f)[:-4])
    names.sort()
    return names


def build_sim(core_text, sim):
    # core_text is the text of picorv32.v at some commit
    tb = open("picorv32/testbench.v").read()
    tb = tb.replace("repeat (1000000)", "repeat (" + str(MAX_CYCLES) + ")")
    open(sim + "_tb.v", "w").write(tb)
    open(sim + "_core.v", "w").write("`define RISCV_FORMAL\n" + core_text)
    subprocess.run(["iverilog", "-s", "testbench", "-s", "mon", "-DCOMPRESSED_ISA", "-o", sim + ".vvp",
                    sim + "_tb.v", "mon.v", sim + "_core.v"], check=True)


def run_test(sim, test):
    trace_file = sim + "_" + test + ".trace"
    p = subprocess.run(["vvp", "-N", sim + ".vvp", "+firmware=build/" + test + ".hex", "+log=" + trace_file],
                       capture_output=True, text=True, timeout=120)
    log = p.stdout
    trace = open(trace_file).read().splitlines()
    os.remove(trace_file)
    if "ALL TESTS PASSED" in log:
        status = "pass"
    elif "TIMEOUT" in log:
        status = "hang"
    else:
        status = "fail"
    return status, log, trace


def instruction_at(test, pc):
    p = subprocess.run(["riscv64-unknown-elf-objdump", "-d", "-M", "no-aliases", "build/" + test + ".elf"],
                       capture_output=True, text=True)
    for line in p.stdout.splitlines():
        m = re.match(r"\s*([0-9a-f]+):\s+[0-9a-f ]+\t(\S+)", line)
        if m and int(m.group(1), 16) == pc:
            return m.group(2)
    return "unknown"


def signature(test, good, bad):
    # good and bad are traces of the same test. each line is: pc instruction register value
    n = min(len(good), len(bad))
    for i in range(n):
        if good[i] == bad[i]:
            continue
        good_pc = good[i].split()[0]
        bad_pc = bad[i].split()[0]
        if good_pc == bad_pc:
            return "wrong value from " + instruction_at(test, int(good_pc, 16)), i
        # went to a different place, so the instruction before this one jumped wrong
        if i == 0:
            return "wrong start", i
        prev_pc = good[i - 1].split()[0]
        return "wrong jump from " + instruction_at(test, int(prev_pc, 16)), i
    return "no difference in trace", n
