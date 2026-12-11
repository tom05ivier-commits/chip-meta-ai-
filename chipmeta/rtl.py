# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Generator RTL Verilog: systolic tile, memory controller, NoC router, chiplet top.

Status kejujuran (audit fab-readiness):
- PE/array: output-stationary per-PE. Driver wajib melakukan pre-skew
  (aktivasi masuk baris r terlambat r siklus, bobot kolom c terlambat c
  siklus) dan valid dijaga tinggi selama tile + drain; acc_clear memulai
  tile baru tanpa reset pipeline. Testbench golden MEMBUKTIKAN semantik
  ini untuk streaming konstan (formula harapan per-PE diperiksa semua).
- memory_controller: SRAM-backed fungsional (tulis/baca nyata, paritas ECC
  sederhana, respons satu siklus). Bukan LPDDR/HBM PHY.
- noc_router: routing XY nyata per-flit (header dst_x/dst_y), tanpa FIFO/
  backpressure (satu flit per siklus per port, prioritas tetap) — dinyatakan
  eksplisit, bukan diklaim sebagai router penuh.
- chiplet_top: kerangka integrasi array+memori+NoC untuk elaborasi/sintesis;
  belum ada PHY/DFT/SDC/PDK — lihat docs/layak-fabrikasi.md.
"""
from __future__ import annotations


def pe_module(width: int = 8) -> str:
    return f"""`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// pe.v -- Processing Element output-stationary (MAC + akumulator lokal 32-bit)
// width={width} (INT8 signed). Protokol: driver pre-skew stream; valid_in
// dijaga selama jendela tile; acc_clear (1 siklus, valid=0) mengosongkan
// akumulator untuk tile berikutnya TANPA reset pipeline. valid_out adalah
// valid_in yang diregistrasi (rantai valid per-hop ke timur).
module pe #(
    parameter integer WIDTH = {width},
    parameter integer ACC = 32
)(
    input  wire                  clk,
    input  wire                  rst_n,
    input  wire                  valid_in,
    input  wire                  acc_clear,
    input  wire signed [WIDTH-1:0] act_in,
    input  wire signed [WIDTH-1:0] w_north,
    output reg  signed [WIDTH-1:0] act_out,
    output reg  signed [WIDTH-1:0] w_south,
    output reg  signed [ACC-1:0]   psum_out,
    output reg                     valid_out
);
    reg signed [ACC-1:0] acc;
    wire signed [ACC-1:0] prod = act_in * w_north;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            act_out <= 0; w_south <= 0; psum_out <= 0; valid_out <= 0; acc <= 0;
        end else begin
            act_out <= act_in;
            w_south <= w_north;
            valid_out <= valid_in;
            if (acc_clear) begin
                acc <= 0; psum_out <= 0;
            end else if (valid_in) begin
                acc <= acc + prod;
                psum_out <= acc + prod;
            end
        end
    end
endmodule
"""


def systolic_array(rows: int, cols: int, width: int = 8) -> str:
    if rows < 1 or cols < 1 or rows > 64 or cols > 64:
        raise ValueError("ukuran array harus 1..64")
    insts = []
    decl = []
    for r in range(rows + 1):
        for c in range(cols):
            decl.append(f"    wire signed [{width-1}:0] w_{r}_{c};")
    for r in range(rows):
        for c in range(cols + 1):
            decl.append(f"    wire signed [{width-1}:0] a_{r}_{c};")
        for c in range(cols):
            decl.append(f"    wire signed [31:0] psum_{r}_{c};")
        for c in range(cols + 1):
            decl.append(f"    wire v_{r}_{c};")
    for r in range(rows):
        for c in range(cols):
            insts.append(
                f"    pe #(.WIDTH({width})) u_pe_{r}_{c} (.clk(clk), .rst_n(rst_n), "
                f".valid_in(v_{r}_{c}), .acc_clear(acc_clear), .act_in(a_{r}_{c}), .w_north(w_{r}_{c}), "
                f".act_out(a_{r}_{c+1}), .w_south(w_{r+1}_{c}), .psum_out(psum_{r}_{c}), .valid_out(v_{r}_{c+1}));"
            )
    assign = []
    for r in range(rows):
        assign.append(f"    assign a_{r}_0 = act_left_flat[{r*width} +: WIDTH];")
        assign.append(f"    assign v_{r}_0 = valid_in;")
        assign.append(f"    assign valid_flat[{r}] = v_{r}_{cols};")
        for c in range(cols):
            assign.append(f"    assign psum_flat[{(r*cols+c)*32} +: 32] = psum_{r}_{c};")
    for c in range(cols):
        assign.append(f"    assign w_0_{c} = weight_top_flat[{c*width} +: WIDTH];")
    header = f"""`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// systolic_array_{rows}x{cols}.v -- Tile systolic {rows}x{cols} output-stationary.
// Port bus datar (Verilog-2001): act_left_flat/weight_top_flat per WIDTH bit;
// psum_flat = semua psum per-PE (row-major, 32b/PE); valid_flat[r] = valid
// yang keluar tepi timur baris r (tanda drain selesai per baris).
module systolic_array_{rows}x{cols} #(
    parameter integer WIDTH = {width}, parameter integer ROWS = {rows}, parameter integer COLS = {cols}
)(
    input  wire clk, input wire rst_n, input wire valid_in, input wire acc_clear,
    input  wire [{rows*width-1}:0] act_left_flat,
    input  wire [{cols*width-1}:0] weight_top_flat,
    output wire [{rows*cols*32-1}:0] psum_flat,
    output wire [{rows-1}:0] valid_flat
);
"""
    return header + "\n".join(decl) + "\n" + "\n".join(assign + insts) + "\nendmodule\n"


def memory_controller(width: int = 64, depth: int = 256) -> str:
    return f"""`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// memory_controller.v -- Controller memori SRAM-backed FUNGSIONAL.
// Antarmuka client valid/ready satu transaksi: latch alamat/data, eksekusi
// pada siklus berikutnya dengan rsp_valid tepat SATU siklus. Penyimpanan:
// mem arrey + paritas per-word (deteksi error via ecc_error saat baca).
// CATATAN: ini BUKAN LPDDR/HBM PHY — tidak ada pin bus eksternal; alamat
// word = req_addr[$clog2(DEPTH)-1:0] (aliasing di luar rentang terdokumentasi).
module memory_controller #(
    parameter integer DATA_W = {width},
    parameter integer DEPTH  = {depth},
    parameter integer ADDR_W = 32
)(
    input  wire clk, input wire rst_n,
    input  wire req_valid, output reg req_ready,
    input  wire req_write, input wire [ADDR_W-1:0] req_addr,
    input  wire [DATA_W-1:0] req_wdata,
    output reg rsp_valid, output reg [DATA_W-1:0] rsp_rdata,
    output reg ecc_error
);
    localparam S_IDLE = 2'd0, S_EXEC = 2'd1;
    reg [1:0] state;
    reg [ADDR_W-1:0] lat_addr;
    reg lat_write;
    reg [DATA_W-1:0] lat_wdata;
    reg [DATA_W-1:0] mem [0:DEPTH-1];
    reg parity_bits [0:DEPTH-1];
    wire [ADDR_W-1:0] word_addr = req_addr % DEPTH;
    wire [ADDR_W-1:0] lat_word = lat_addr % DEPTH;
    integer i;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S_IDLE; req_ready <= 1'b1; rsp_valid <= 1'b0;
            rsp_rdata <= 0; ecc_error <= 1'b0; lat_addr <= 0; lat_write <= 0; lat_wdata <= 0;
            // Array memori/paritas TIDAK di-reset massal (isi tak tentu saat
            // power-up, seperti SRAM nyata) — hanya register kendali yang reset.
        end else begin
            rsp_valid <= 1'b0;
            case (state)
                S_IDLE: begin
                    req_ready <= 1'b1;
                    if (req_valid) begin
                        lat_addr <= req_addr; lat_write <= req_write; lat_wdata <= req_wdata;
                        req_ready <= 1'b0; state <= S_EXEC;
                    end
                end
                S_EXEC: begin
                    if (lat_write) begin
                        mem[lat_word] <= lat_wdata;
                        parity_bits[lat_word] <= ^lat_wdata;
                        rsp_rdata <= lat_wdata; ecc_error <= 1'b0;
                    end else begin
                        rsp_rdata <= mem[lat_word];
                        ecc_error <= (^mem[lat_word] != parity_bits[lat_word]);
                    end
                    rsp_valid <= 1'b1;
                    req_ready <= 1'b1;
                    state <= S_IDLE;
                end
                default: state <= S_IDLE;
            endcase
        end
    end
endmodule
"""


def noc_router(router_id: int = 0) -> str:
    return f"""`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// noc_router_{router_id}.v -- Router NoC XY-routing FUNGSIONAL per-flit.
// Header flit 64-bit: [63:61]=dst_x, [60:58]=dst_y, sisanya payload.
// SRC_X/SRC_Y parameter menunjukkan koordinat router ini. Satu flit per
// siklus per port; prioritas tetap lokal>north>south>west>east; TIDAK ada
// FIFO/backpressure (flit berlebih dibuang — keterbatasan terdokumentasi).
module noc_router_{router_id} #(
    parameter integer DATA_W = 64,
    parameter integer SRC_X = 0,
    parameter integer SRC_Y = 0
)(
    input  wire clk, input wire rst_n,
    input  wire [DATA_W-1:0] in_n, in_s, in_e, in_w, in_l,
    input  wire v_n, v_s, v_e, v_w, v_l,
    output reg [DATA_W-1:0] out_n, out_s, out_e, out_w, out_l,
    output reg ov_n, ov_s, ov_e, ov_w, ov_l
);
    reg [DATA_W-1:0] sel;
    reg sel_valid;
    reg [2:0] dst_x, dst_y;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            out_n<=0; out_s<=0; out_e<=0; out_w<=0; out_l<=0;
            ov_n<=0; ov_s<=0; ov_e<=0; ov_w<=0; ov_l<=0; sel<=0; sel_valid<=0; dst_x<=0; dst_y<=0;
        end else begin
            ov_n<=0; ov_s<=0; ov_e<=0; ov_w<=0; ov_l<=0;
            sel_valid <= v_l | v_n | v_s | v_w | v_e;
            sel <= v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e;
            dst_x <= (v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e) >> 61;
            dst_y <= ((v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e) >> 58) & 3'b111;
            if (v_l | v_n | v_s | v_w | v_e) begin
                if (((v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e) >> 61) == SRC_X[2:0]
                    && (((v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e) >> 58) & 3'b111) == SRC_Y[2:0]) begin
                    out_l <= (v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e); ov_l <= 1'b1;
                end else if (((v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e) >> 61) > SRC_X[2:0]) begin
                    out_e <= (v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e); ov_e <= 1'b1;
                end else if (((v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e) >> 61) < SRC_X[2:0]) begin
                    out_w <= (v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e); ov_w <= 1'b1;
                end else if ((((v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e) >> 58) & 3'b111) > SRC_Y[2:0]) begin
                    out_n <= (v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e); ov_n <= 1'b1;
                end else begin
                    out_s <= (v_l ? in_l : v_n ? in_n : v_s ? in_s : v_w ? in_w : in_e); ov_s <= 1'b1;
                end
            end
        end
    end
endmodule
"""


def chiplet_top(rows: int, cols: int, width: int = 8) -> str:
    return f"""`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// chiplet_top_{rows}x{cols}.v -- Kerangka integrasi SATU chiplet: NoC lokal ->
// memory controller, array systolic digerakkan data memori. Skeleton
// elaborasi/sintesis (bukan SoC penuh: belum ada PHY LPDDR/HBM, DMA, DFT,
// clock/reset tree, atau kendala SDC/PDK).
module chiplet_top_{rows}x{cols} #(
    parameter integer WIDTH = {width}, parameter integer ROWS = {rows}, parameter integer COLS = {cols}
)(
    input  wire clk, input wire rst_n,
    input  wire [63:0] noc_in_l, input wire noc_in_l_valid,
    input  wire [{rows*width-1}:0] act_left_flat,
    input  wire [{cols*width-1}:0] weight_top_flat,
    input  wire array_valid, input wire array_clear,
    output wire [{rows*cols*32-1}:0] psum_flat,
    output wire [{rows-1}:0] array_valid_flat,
    output wire mem_rsp_valid,
    output wire [63:0] mem_rsp_rdata,
    output wire mem_ecc_error,
    output wire [63:0] noc_out_l, output wire noc_out_l_valid
);
    noc_router_0 u_noc (.clk(clk), .rst_n(rst_n),
        .in_n(64'b0), .in_s(64'b0), .in_e(64'b0), .in_w(64'b0), .in_l(noc_in_l),
        .v_n(1'b0), .v_s(1'b0), .v_e(1'b0), .v_w(1'b0), .v_l(noc_in_l_valid),
        .out_n(), .out_s(), .out_e(), .out_w(), .out_l(noc_out_l),
        .ov_n(), .ov_s(), .ov_e(), .ov_w(), .ov_l(noc_out_l_valid));
    memory_controller u_mem (.clk(clk), .rst_n(rst_n),
        .req_valid(noc_out_l_valid), .req_ready(),
        .req_write(noc_out_l[32]), .req_addr({{noc_out_l[31:0]}}),
        .req_wdata(noc_out_l), .rsp_valid(mem_rsp_valid),
        .rsp_rdata(mem_rsp_rdata), .ecc_error(mem_ecc_error));
    systolic_array_{rows}x{cols} u_array (.clk(clk), .rst_n(rst_n),
        .valid_in(array_valid), .acc_clear(array_clear),
        .act_left_flat(act_left_flat), .weight_top_flat(weight_top_flat),
        .psum_flat(psum_flat), .valid_flat(array_valid_flat));
endmodule
"""


def testbench(rows: int, cols: int) -> str:
    return f"""`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// tb_systolic_{rows}x{cols}.v -- Testbench GOLDEN self-checking (streaming konstan).
// Harapan per PE(r,c) setelah N siklus valid: psum = A*W*max(0, N-max(r,c))
// (keterlambatan hop akt x c dan bobot x r tumpang-tindih sebagai max).
// Fase 2 membuktikan acc_clear mengosongkan semua psum tanpa reset.
// Gagal apa pun -> $fatal (exit non-numerik); lolos -> "TB PASS".
module tb_systolic;
    localparam integer ROWS = {rows}, COLS = {cols}, N = 12, A = 2, W = 3;
    reg clk = 0, rst_n = 0, valid = 0, acc_clear = 0;
    reg [ROWS*8-1:0] act_flat;
    reg [COLS*8-1:0] w_flat;
    wire [ROWS*COLS*32-1:0] psum_flat;
    wire [ROWS-1:0] valid_flat;
    systolic_array_{rows}x{cols} dut (
        .clk(clk), .rst_n(rst_n), .valid_in(valid), .acc_clear(acc_clear),
        .act_left_flat(act_flat), .weight_top_flat(w_flat),
        .psum_flat(psum_flat), .valid_flat(valid_flat));
    always #5 clk = ~clk;
    integer i, r, c, expected, got, errors;
    task failmsg(input [8*40-1:0] msg);
        begin $display("TB FAIL: %0s", msg); $fatal(1); end
    endtask
    initial begin
        errors = 0;
        for (i = 0; i < ROWS; i = i + 1) act_flat[i*8 +: 8] = A;
        for (i = 0; i < COLS; i = i + 1) w_flat[i*8 +: 8] = W;
        repeat (4) @(posedge clk);
        @(negedge clk); rst_n = 1; valid = 1;
        repeat (N) @(posedge clk);
        @(negedge clk);
        if (^psum_flat === 1'bx) failmsg("X pada psum_flat");
        if (valid_flat !== {{ROWS{{1'b1}}}}) failmsg("valid_flat tidak lengkap setelah drain");
        for (r = 0; r < ROWS; r = r + 1)
            for (c = 0; c < COLS; c = c + 1) begin
                expected = A * W * ((N > ((r>c)?r:c)) ? (N - ((r>c)?r:c)) : 0);
                got = psum_flat[(r*COLS+c)*32 +: 32];
                if (got !== expected) begin
                    $display("PE(%0d,%0d) got=%0d expected=%0d", r, c, got, expected);
                    errors = errors + 1;
                end
            end
        if (errors != 0) failmsg("golden mismatch fase 1");
        // Fase 2: acc_clear satu siklus (valid=0) mengosongkan akumulator
        @(negedge clk); valid = 0; acc_clear = 1;
        @(posedge clk);
        @(negedge clk); acc_clear = 0; valid = 1;
        repeat (4) @(posedge clk);
        @(negedge clk);
        got = psum_flat[0*32 +: 32];
        if (got !== A*W*4) failmsg("acc_clear/fase2 pe00 salah");
        $display("TB PASS systolic {rows}x{cols} golden: semua psum + valid + acc_clear benar");
        $finish;
    end
endmodule
"""


def tb_memory() -> str:
    return """`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// tb_memory.v -- Testbench memory_controller: tulis->baca kembali, satu pulsa rsp.
module tb_memory;
    reg clk = 0, rst_n = 0, req_valid = 0, req_write = 0;
    reg [31:0] req_addr = 0;
    reg [63:0] req_wdata = 0;
    wire req_ready, rsp_valid, ecc_error;
    wire [63:0] rsp_rdata;
    memory_controller dut (.clk(clk), .rst_n(rst_n), .req_valid(req_valid), .req_ready(req_ready),
        .req_write(req_write), .req_addr(req_addr), .req_wdata(req_wdata),
        .rsp_valid(rsp_valid), .rsp_rdata(rsp_rdata), .ecc_error(ecc_error));
    always #5 clk = ~clk;
    integer pulses;
    task do_txn(input wr, input [31:0] addr, input [63:0] data);
        begin
            @(negedge clk); req_write = wr; req_addr = addr; req_wdata = data; req_valid = 1;
            @(posedge clk);
            @(negedge clk); req_valid = 0;
            pulses = 0;
            while (!rsp_valid) begin @(posedge clk); @(negedge clk); end
            pulses = pulses + 1;
            @(posedge clk); @(negedge clk);
            if (rsp_valid) pulses = pulses + 1;
            if (pulses != 1) begin $display("TB FAIL: rsp pulses=%0d", pulses); $fatal(1); end
        end
    endtask
    initial begin
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        do_txn(1'b1, 32'd7, 64'hDEADBEEFCAFEF00D);
        do_txn(1'b0, 32'd7, 64'b0);
        @(negedge clk);
        if (rsp_rdata !== 64'hDEADBEEFCAFEF00D) begin
            $display("TB FAIL: readback got=%h", rsp_rdata); $fatal(1);
        end
        if (ecc_error !== 1'b0) begin $display("TB FAIL: ecc_error menyala tanpa korup"); $fatal(1); end
        do_txn(1'b1, 32'd8, 64'b0);
        do_txn(1'b0, 32'd8, 64'b0);
        @(negedge clk);
        if (rsp_rdata !== 64'b0) begin $display("TB FAIL: alamat lain ikut berubah"); $fatal(1); end
        $display("TB PASS memory_controller write/read/pulse");
        $finish;
    end
endmodule
"""


def tb_noc() -> str:
    return """`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// tb_noc.v -- Testbench noc_router XY: dst lokal/timur/barat/selatan dari (2,2).
module tb_noc;
    reg clk = 0, rst_n = 0;
    reg [63:0] in_n=0, in_s=0, in_e=0, in_w=0, in_l=0;
    reg v_n=0, v_s=0, v_e=0, v_w=0, v_l=0;
    wire [63:0] out_n, out_s, out_e, out_w, out_l;
    wire ov_n, ov_s, ov_e, ov_w, ov_l;
    noc_router_0 #(.SRC_X(2), .SRC_Y(2)) dut (.clk(clk), .rst_n(rst_n),
        .in_n(in_n), .in_s(in_s), .in_e(in_e), .in_w(in_w), .in_l(in_l),
        .v_n(v_n), .v_s(v_s), .v_e(v_e), .v_w(v_w), .v_l(v_l),
        .out_n(out_n), .out_s(out_s), .out_e(out_e), .out_w(out_w), .out_l(out_l),
        .ov_n(ov_n), .ov_s(ov_s), .ov_e(ov_e), .ov_w(ov_w), .ov_l(ov_l));
    always #5 clk = ~clk;
    function [63:0] flit(input [2:0] dx, input [2:0] dy, input [31:0] payload);
        begin flit = {dx, dy, 58'b0} | payload; end
    endfunction
    task send_local(input [63:0] f);
        begin
            @(negedge clk); in_l = f; v_l = 1;
            @(posedge clk); @(negedge clk); v_l = 0;
        end
    endtask
    initial begin
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        // lokal: dst=(2,2)
        send_local(flit(3'd2, 3'd2, 32'hAAAA0001));
        if (!ov_l || out_l[31:0] !== 32'hAAAA0001) begin $display("TB FAIL lokal ov=%b out=%h", ov_l, out_l); $fatal(1); end
        // barat: dst=(0,2)
        send_local(flit(3'd0, 3'd2, 32'hBBBB0002));
        if (!ov_w || out_w[31:0] !== 32'hBBBB0002) begin $display("TB FAIL barat ov=%b", ov_w); $fatal(1); end
        // selatan: dst=(2,0)
        send_local(flit(3'd2, 3'd0, 32'hCCCC0003));
        if (!ov_s || out_s[31:0] !== 32'hCCCC0003) begin $display("TB FAIL selatan ov=%b", ov_s); $fatal(1); end
        // timur: dst=(3,2) via port utara (forwarding dari port mana pun)
        @(negedge clk); in_n = flit(3'd3, 3'd2, 32'hDDDD0004); v_n = 1;
        @(posedge clk); @(negedge clk); v_n = 0;
        if (!ov_e || out_e[31:0] !== 32'hDDDD0004) begin $display("TB FAIL timur ov=%b", ov_e); $fatal(1); end
        $display("TB PASS noc_router XY lokal/barat/selatan/timur");
        $finish;
    end
endmodule
"""


def generate_all(rows: int = 4, cols: int = 4, width: int = 8) -> dict[str, str]:
    if rows < 1 or cols < 1 or rows > 64 or cols > 64:
        raise ValueError("ukuran array harus 1..64")
    return {
        "pe.v": pe_module(width),
        "systolic_array.v": systolic_array(rows, cols, width),
        "memory_controller.v": memory_controller(),
        "noc_router.v": noc_router(0),
        f"chiplet_top_{rows}x{cols}.v": chiplet_top(rows, cols, width),
        f"tb_systolic_{rows}x{cols}.v": testbench(rows, cols),
        "tb_memory.v": tb_memory(),
        "tb_noc.v": tb_noc(),
    }
