FROM ubuntu:24.04
RUN apt-get update \
  && apt-get install -y --no-install-recommends \
    ca-certificates git iverilog binutils-riscv64-unknown-elf python3 python3-venv \
  && rm -rf /var/lib/apt/lists/*
ENV PATH=/venv/bin:$PATH
WORKDIR /app
COPY worker/requirements.txt worker/
RUN python3 -m venv /venv && pip install --no-cache-dir -r worker/requirements.txt
COPY sim/simlib.py sim/mon.v sim/
COPY sim/picorv32/testbench.v sim/picorv32/
COPY sim/build/*.hex sim/build/*.elf sim/build/
COPY worker/*.py worker/
CMD ["python3", "worker/worker.py"]
