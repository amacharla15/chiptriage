// prints one line per finished instruction, using the core's RVFI outputs
module mon;
  integer f; reg [1023:0] nm;
  initial begin if (!$value$plusargs("log=%s", nm)) nm="retire.log"; f=$fopen(nm,"w"); end
  always @(posedge testbench.clk) if (testbench.top.uut.rvfi_valid)
    $fwrite(f,"%x %x x%0d %x\n",testbench.top.uut.rvfi_pc_rdata,testbench.top.uut.rvfi_insn,testbench.top.uut.rvfi_rd_addr,testbench.top.uut.rvfi_rd_wdata);
endmodule
