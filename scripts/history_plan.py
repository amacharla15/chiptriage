# The commits make_history.py writes, in order.
# Each step is (message, bug to add, bug to remove, harmless edits). An edit is (old text, new text).

STEPS = [
    ("Simplify the PCPI result mux", None, None, [
        ("pcpi_int_wr = ENABLE_PCPI ? pcpi_wr : 0;", "pcpi_int_wr = pcpi_wr;"),
        ("pcpi_int_rd = ENABLE_PCPI ? pcpi_rd : 0;", "pcpi_int_rd = pcpi_rd;"),
    ]),
    ("Name the fetch case in the address mux", None, None, [
        ("assign mem_la_addr = (mem_do_prefetch || mem_do_rinst) ?",
         "wire mem_la_fetch = mem_do_prefetch || mem_do_rinst;\n\tassign mem_la_addr = mem_la_fetch ?"),
    ]),
    ("Tidy the serial shifter", "sra_zero_fill", None, [
        ("if (reg_sh == 0) begin", "if (!reg_sh) begin"),
        ("TWO_STAGE_SHIFT && reg_sh >= 4", "TWO_STAGE_SHIFT && reg_sh > 3"),
        ("reg_sh <= reg_sh - 1;", "reg_sh <= reg_sh - 5'd1;"),
    ]),
    ("Use a sized increment for the cycle counter", None, None, [
        ("count_cycle <= resetn ? count_cycle + 1 : 0;", "count_cycle <= resetn ? count_cycle + 64'd1 : 64'd0;"),
    ]),
    ("Clean up the load state", "lh_zero_extend", None, [
        ("latched_is_lu: reg_out <= mem_rdata_word;", "latched_is_lu: reg_out <= mem_rdata_word[31:0];"),
        ("instr_lh || instr_lhu: mem_wordsize <= 1;", "instr_lh || instr_lhu: mem_wordsize <= 2'd1;"),
    ]),
    ("Write the U-type immediate as a concat", None, None, [
        ("decoded_imm <= mem_rdata_q[31:12] << 12;", "decoded_imm <= {mem_rdata_q[31:12], 12'b0};"),
    ]),
    ("Sized shift amounts in the serial shifter", None, "sra_zero_fill", [
        ("reg_sh <= reg_sh - 4;", "reg_sh <= reg_sh - 5'd4;"),
    ]),
    ("Spell out the busy signal", None, None, [
        ("wire mem_busy = |{mem_do_prefetch, mem_do_rinst, mem_do_rdata, mem_do_wdata};",
         "wire mem_busy = mem_do_prefetch || mem_do_rinst || mem_do_rdata || mem_do_wdata;"),
    ]),
    ("Sized word sizes in the load state", None, "lh_zero_extend", [
        ("instr_lb || instr_lbu: mem_wordsize <= 2;", "instr_lb || instr_lbu: mem_wordsize <= 2'd2;"),
    ]),
    ("Simplify the timer expiry check", None, None, [
        ("if (timer - 1 == 0)", "if (timer == 1)"),
    ]),
    ("Shorten the multiplier step count", None, None, [
        ("mul_counter <= (instr_any_mulh ? 63 - STEPS_AT_ONCE : 31 - STEPS_AT_ONCE);",
         "mul_counter <= (instr_any_mulh ? 63 : 31) - STEPS_AT_ONCE;"),
    ]),
    ("Rework load decode flags", "lb_zero_extend", None, [
        ("is_lbu_lhu_lw <= |{instr_lbu, instr_lhu, instr_lw};", "is_lbu_lhu_lw <= instr_lbu || instr_lhu || instr_lw;"),
        ("instr_lw: mem_wordsize <= 0;", "instr_lw: mem_wordsize <= 2'd0;"),
    ]),
    ("Write store data as plain concats", None, None, [
        ("mem_la_wdata = {2{reg_op2[15:0]}};", "mem_la_wdata = {reg_op2[15:0], reg_op2[15:0]};"),
    ]),
    ("Restructure the ALU inputs", "lt_unsigned", None, [
        ("alu_add_sub = instr_sub ? reg_op1 - reg_op2 : reg_op1 + reg_op2;",
         "alu_add_sub = reg_op1 + (instr_sub ? -reg_op2 : reg_op2);"),
        ("alu_ltu = reg_op1 < reg_op2;", "alu_ltu = reg_op2 > reg_op1;"),
    ]),
    ("Select the multiplier result by bit range", None, None, [
        ("pcpi_rd <= instr_any_mulh ? rd >> 32 : rd;", "pcpi_rd <= instr_any_mulh ? rd[63:32] : rd[31:0];"),
    ]),
    ("Use a concat for the aligned next PC", None, None, [
        ("latched_store && latched_branch ? reg_out & ~1 : reg_next_pc;",
         "latched_store && latched_branch ? {reg_out[31:1], 1'b0} : reg_next_pc;"),
    ]),
    ("Sized constants in the store state", None, "lb_zero_extend", [
        ("instr_sb: mem_wordsize <= 2;", "instr_sb: mem_wordsize <= 2'd2;"),
        ("instr_sh: mem_wordsize <= 1;", "instr_sh: mem_wordsize <= 2'd1;"),
    ]),
    ("Write the I-type immediate as a concat", None, None, [
        ("decoded_imm <= $signed(mem_rdata_q[31:20]);",
         "decoded_imm <= {{20{mem_rdata_q[31]}}, mem_rdata_q[31:20]};"),
    ]),
    ("Group the compare flags", None, "lt_unsigned", [
        ("is_slti_blt_slt <= |{instr_slti, instr_blt, instr_slt};", "is_slti_blt_slt <= instr_slti || instr_blt || instr_slt;"),
    ]),
    ("Sized link offset", None, None, [
        ("cpuregs_wrdata = reg_pc + (latched_compr ? 2 : 4);", "cpuregs_wrdata = reg_pc + (latched_compr ? 32'd2 : 32'd4);"),
    ]),
    ("Clean up the compare logic", "bne_as_beq", None, [
        ("alu_out_0 = !alu_lts;", "alu_out_0 = ~alu_lts;"),
        ("alu_out_0 = !alu_ltu;", "alu_out_0 = ~alu_ltu;"),
    ]),
    ("Split the counter width check over two lines", None, None, [
        ("if (!ENABLE_COUNTERS64) count_cycle[63:32] <= 0;", "if (!ENABLE_COUNTERS64)\n\t\t\t\tcount_cycle[63:32] <= 0;"),
    ]),
    ("Use the same operator style in the ALU", None, "bne_as_beq", [
        ("is_sltiu_bltu_sltu <= |{instr_sltiu, instr_bltu, instr_sltu};",
         "is_sltiu_bltu_sltu <= instr_sltiu || instr_bltu || instr_sltu;"),
    ]),
    ("Sized zero for the LUI operand", None, None, [
        ("reg_op1 <= instr_lui ? 0 : reg_pc;", "reg_op1 <= instr_lui ? 32'd0 : reg_pc;"),
    ]),
    ("Tidy the memory lane logic", "halfword_high", None, [
        ("mem_la_wstrb = reg_op1[1] ? 4'b1100 : 4'b0011;", "mem_la_wstrb = {{2{reg_op1[1]}}, {2{!reg_op1[1]}}};"),
        ("1'b0: mem_rdata_word = {16'b0, mem_rdata[15: 0]};", "1'b0: mem_rdata_word = {16'h0000, mem_rdata[15:0]};"),
        ("mem_la_wstrb = 4'b0001 << reg_op1[1:0];", "mem_la_wstrb = 4'd1 << reg_op1[1:0];"),
    ]),
    ("Add brackets to the shift operand select", None, None, [
        ("reg_op2 <= is_slli_srli_srai && BARREL_SHIFTER ? decoded_rs2 : decoded_imm;",
         "reg_op2 <= (is_slli_srli_srai && BARREL_SHIFTER) ? decoded_rs2 : decoded_imm;"),
    ]),
    ("Tidy the divider", "div_sign", None, [
        ("(pcpi_rs1[31] != pcpi_rs2[31]) && |pcpi_rs2", "(pcpi_rs1[31] ^ pcpi_rs2[31]) && pcpi_rs2 != 0"),
        ("quotient_msk <= 1 << 31;", "quotient_msk <= 32'h80000000;"),
        ("if (divisor <= dividend) begin", "if (dividend >= divisor) begin"),
    ]),
    ("Write the S-type immediate as a concat", None, None, [
        ("decoded_imm <= $signed({mem_rdata_q[31:25], mem_rdata_q[11:7]});",
         "decoded_imm <= {{20{mem_rdata_q[31]}}, mem_rdata_q[31:25], mem_rdata_q[11:7]};"),
    ]),
    ("Line up the byte lanes", None, "halfword_high", [
        ("2'b00: mem_rdata_word = {24'b0, mem_rdata[ 7: 0]};", "2'b00: mem_rdata_word = {24'b0, mem_rdata[7:0]};"),
        ("2'b01: mem_rdata_word = {24'b0, mem_rdata[15: 8]};", "2'b01: mem_rdata_word = {24'b0, mem_rdata[15:8]};"),
    ]),
    ("Gate the partial product with a mask", None, None, [
        ("this_rs2 = next_rs1[0] ? next_rs2 : 0;", "this_rs2 = next_rs2 & {64{next_rs1[0]}};"),
    ]),
    ("Merge the interrupt bits with one operator", None, None, [
        ("next_irq_pending = next_irq_pending | irq;", "next_irq_pending = irq | next_irq_pending;"),
    ]),
    ("Shift the divider with concats", None, "div_sign", [
        ("divisor <= divisor >> 1;", "divisor <= {1'b0, divisor[62:1]};"),
        ("quotient_msk <= quotient_msk >> 1;", "quotient_msk <= {1'b0, quotient_msk[31:1]};"),
    ]),
    ("Spell out the divide decode", None, None, [
        ("wire instr_any_div_rem = |{instr_div, instr_divu, instr_rem, instr_remu};",
         "wire instr_any_div_rem = instr_div || instr_divu || instr_rem || instr_remu;"),
    ]),
    ("Write byte store data as a concat", None, None, [
        ("mem_la_wdata = {4{reg_op2[7:0]}};", "mem_la_wdata = {reg_op2[7:0], reg_op2[7:0], reg_op2[7:0], reg_op2[7:0]};"),
    ]),
    ("Sized decrement for the timer", None, None, [
        ("timer <= timer - 1;", "timer <= timer - 32'd1;"),
    ]),
    ("Use explicit bit ranges in the shifter", "sra_zero_fill", None, [
        ("instr_slli || instr_sll: reg_op1 <= reg_op1 << 1;", "instr_slli || instr_sll: reg_op1 <= {reg_op1[30:0], 1'b0};"),
        ("instr_slli || instr_sll: reg_op1 <= reg_op1 << 4;", "instr_slli || instr_sll: reg_op1 <= {reg_op1[27:0], 4'b0};"),
    ]),
    ("Compare operands with a reduction", None, None, [
        ("alu_eq = reg_op1 == reg_op2;", "alu_eq = ~|(reg_op1 ^ reg_op2);"),
    ]),
    ("Shift the multiplier operand with a concat", None, None, [
        ("next_rs1 = next_rs1 >> 1;", "next_rs1 = {1'b0, next_rs1[63:1]};"),
    ]),
    ("Sized zero for the x0 register read", None, None, [
        ("cpuregs_rs1 = decoded_rs ? cpuregs[decoded_rs] : 0;", "cpuregs_rs1 = decoded_rs ? cpuregs[decoded_rs] : 32'd0;"),
    ]),
]
