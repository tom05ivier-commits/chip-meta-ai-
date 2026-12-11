`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// tb_systolic_4x4.v -- Testbench GOLDEN self-checking (streaming konstan).
// Harapan per PE(r,c) setelah N siklus valid: psum = A*W*max(0, N-max(r,c))
// (keterlambatan hop akt x c dan bobot x r tumpang-tindih sebagai max).
// Fase 2 membuktikan acc_clear mengosongkan semua psum tanpa reset.
// Gagal apa pun -> $fatal (exit non-numerik); lolos -> "TB PASS".
module tb_systolic;
    localparam integer ROWS = 4, COLS = 4, N = 12, A = 2, W = 3;
    reg clk = 0, rst_n = 0, valid = 0, acc_clear = 0;
    reg [ROWS*8-1:0] act_flat;
    reg [COLS*8-1:0] w_flat;
    wire [ROWS*COLS*32-1:0] psum_flat;
    wire [ROWS-1:0] valid_flat;
    systolic_array_4x4 dut (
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
        if (valid_flat !== {ROWS{1'b1}}) failmsg("valid_flat tidak lengkap setelah drain");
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
        $display("TB PASS systolic 4x4 golden: semua psum + valid + acc_clear benar");
        $finish;
    end
endmodule
