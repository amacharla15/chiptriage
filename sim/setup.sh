#!/bin/bash
# Ubuntu / WSL. Installs the simulator and compiler, gets the processor, builds the 45 tests.
set -e
cd "$(dirname "$0")"
if ! command -v iverilog > /dev/null || ! command -v riscv64-unknown-elf-gcc > /dev/null; then
  sudo apt-get update
  sudo apt-get install -y iverilog gcc-riscv64-unknown-elf
fi
if [ ! -d picorv32 ]; then
  git clone https://github.com/YosysHQ/picorv32
  git -C picorv32 checkout -q ef203c2b0a3fb793280f5114941416c425c5b461
fi
python3 build_tests.py
