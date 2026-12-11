`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// systolic_array_4x4.v -- Tile systolic 4x4 output-stationary.
// Port bus datar (Verilog-2001): act_left_flat/weight_top_flat per WIDTH bit;
// psum_flat = semua psum per-PE (row-major, 32b/PE); valid_flat[r] = valid
// yang keluar tepi timur baris r (tanda drain selesai per baris).
module systolic_array_4x4 #(
    parameter integer WIDTH = 8, parameter integer ROWS = 4, parameter integer COLS = 4
)(
    input  wire clk, input wire rst_n, input wire valid_in, input wire acc_clear,
    input  wire [31:0] act_left_flat,
    input  wire [31:0] weight_top_flat,
    output wire [511:0] psum_flat,
    output wire [3:0] valid_flat
);
    wire signed [7:0] w_0_0;
    wire signed [7:0] w_0_1;
    wire signed [7:0] w_0_2;
    wire signed [7:0] w_0_3;
    wire signed [7:0] w_1_0;
    wire signed [7:0] w_1_1;
    wire signed [7:0] w_1_2;
    wire signed [7:0] w_1_3;
    wire signed [7:0] w_2_0;
    wire signed [7:0] w_2_1;
    wire signed [7:0] w_2_2;
    wire signed [7:0] w_2_3;
    wire signed [7:0] w_3_0;
    wire signed [7:0] w_3_1;
    wire signed [7:0] w_3_2;
    wire signed [7:0] w_3_3;
    wire signed [7:0] w_4_0;
    wire signed [7:0] w_4_1;
    wire signed [7:0] w_4_2;
    wire signed [7:0] w_4_3;
    wire signed [7:0] a_0_0;
    wire signed [7:0] a_0_1;
    wire signed [7:0] a_0_2;
    wire signed [7:0] a_0_3;
    wire signed [7:0] a_0_4;
    wire signed [31:0] psum_0_0;
    wire signed [31:0] psum_0_1;
    wire signed [31:0] psum_0_2;
    wire signed [31:0] psum_0_3;
    wire v_0_0;
    wire v_0_1;
    wire v_0_2;
    wire v_0_3;
    wire v_0_4;
    wire signed [7:0] a_1_0;
    wire signed [7:0] a_1_1;
    wire signed [7:0] a_1_2;
    wire signed [7:0] a_1_3;
    wire signed [7:0] a_1_4;
    wire signed [31:0] psum_1_0;
    wire signed [31:0] psum_1_1;
    wire signed [31:0] psum_1_2;
    wire signed [31:0] psum_1_3;
    wire v_1_0;
    wire v_1_1;
    wire v_1_2;
    wire v_1_3;
    wire v_1_4;
    wire signed [7:0] a_2_0;
    wire signed [7:0] a_2_1;
    wire signed [7:0] a_2_2;
    wire signed [7:0] a_2_3;
    wire signed [7:0] a_2_4;
    wire signed [31:0] psum_2_0;
    wire signed [31:0] psum_2_1;
    wire signed [31:0] psum_2_2;
    wire signed [31:0] psum_2_3;
    wire v_2_0;
    wire v_2_1;
    wire v_2_2;
    wire v_2_3;
    wire v_2_4;
    wire signed [7:0] a_3_0;
    wire signed [7:0] a_3_1;
    wire signed [7:0] a_3_2;
    wire signed [7:0] a_3_3;
    wire signed [7:0] a_3_4;
    wire signed [31:0] psum_3_0;
    wire signed [31:0] psum_3_1;
    wire signed [31:0] psum_3_2;
    wire signed [31:0] psum_3_3;
    wire v_3_0;
    wire v_3_1;
    wire v_3_2;
    wire v_3_3;
    wire v_3_4;
    assign a_0_0 = act_left_flat[0 +: WIDTH];
    assign v_0_0 = valid_in;
    assign valid_flat[0] = v_0_4;
    assign psum_flat[0 +: 32] = psum_0_0;
    assign psum_flat[32 +: 32] = psum_0_1;
    assign psum_flat[64 +: 32] = psum_0_2;
    assign psum_flat[96 +: 32] = psum_0_3;
    assign a_1_0 = act_left_flat[8 +: WIDTH];
    assign v_1_0 = valid_in;
    assign valid_flat[1] = v_1_4;
    assign psum_flat[128 +: 32] = psum_1_0;
    assign psum_flat[160 +: 32] = psum_1_1;
    assign psum_flat[192 +: 32] = psum_1_2;
    assign psum_flat[224 +: 32] = psum_1_3;
    assign a_2_0 = act_left_flat[16 +: WIDTH];
    assign v_2_0 = valid_in;
    assign valid_flat[2] = v_2_4;
    assign psum_flat[256 +: 32] = psum_2_0;
    assign psum_flat[288 +: 32] = psum_2_1;
    assign psum_flat[320 +: 32] = psum_2_2;
    assign psum_flat[352 +: 32] = psum_2_3;
    assign a_3_0 = act_left_flat[24 +: WIDTH];
    assign v_3_0 = valid_in;
    assign valid_flat[3] = v_3_4;
    assign psum_flat[384 +: 32] = psum_3_0;
    assign psum_flat[416 +: 32] = psum_3_1;
    assign psum_flat[448 +: 32] = psum_3_2;
    assign psum_flat[480 +: 32] = psum_3_3;
    assign w_0_0 = weight_top_flat[0 +: WIDTH];
    assign w_0_1 = weight_top_flat[8 +: WIDTH];
    assign w_0_2 = weight_top_flat[16 +: WIDTH];
    assign w_0_3 = weight_top_flat[24 +: WIDTH];
    pe #(.WIDTH(8)) u_pe_0_0 (.clk(clk), .rst_n(rst_n), .valid_in(v_0_0), .acc_clear(acc_clear), .act_in(a_0_0), .w_north(w_0_0), .act_out(a_0_1), .w_south(w_1_0), .psum_out(psum_0_0), .valid_out(v_0_1));
    pe #(.WIDTH(8)) u_pe_0_1 (.clk(clk), .rst_n(rst_n), .valid_in(v_0_1), .acc_clear(acc_clear), .act_in(a_0_1), .w_north(w_0_1), .act_out(a_0_2), .w_south(w_1_1), .psum_out(psum_0_1), .valid_out(v_0_2));
    pe #(.WIDTH(8)) u_pe_0_2 (.clk(clk), .rst_n(rst_n), .valid_in(v_0_2), .acc_clear(acc_clear), .act_in(a_0_2), .w_north(w_0_2), .act_out(a_0_3), .w_south(w_1_2), .psum_out(psum_0_2), .valid_out(v_0_3));
    pe #(.WIDTH(8)) u_pe_0_3 (.clk(clk), .rst_n(rst_n), .valid_in(v_0_3), .acc_clear(acc_clear), .act_in(a_0_3), .w_north(w_0_3), .act_out(a_0_4), .w_south(w_1_3), .psum_out(psum_0_3), .valid_out(v_0_4));
    pe #(.WIDTH(8)) u_pe_1_0 (.clk(clk), .rst_n(rst_n), .valid_in(v_1_0), .acc_clear(acc_clear), .act_in(a_1_0), .w_north(w_1_0), .act_out(a_1_1), .w_south(w_2_0), .psum_out(psum_1_0), .valid_out(v_1_1));
    pe #(.WIDTH(8)) u_pe_1_1 (.clk(clk), .rst_n(rst_n), .valid_in(v_1_1), .acc_clear(acc_clear), .act_in(a_1_1), .w_north(w_1_1), .act_out(a_1_2), .w_south(w_2_1), .psum_out(psum_1_1), .valid_out(v_1_2));
    pe #(.WIDTH(8)) u_pe_1_2 (.clk(clk), .rst_n(rst_n), .valid_in(v_1_2), .acc_clear(acc_clear), .act_in(a_1_2), .w_north(w_1_2), .act_out(a_1_3), .w_south(w_2_2), .psum_out(psum_1_2), .valid_out(v_1_3));
    pe #(.WIDTH(8)) u_pe_1_3 (.clk(clk), .rst_n(rst_n), .valid_in(v_1_3), .acc_clear(acc_clear), .act_in(a_1_3), .w_north(w_1_3), .act_out(a_1_4), .w_south(w_2_3), .psum_out(psum_1_3), .valid_out(v_1_4));
    pe #(.WIDTH(8)) u_pe_2_0 (.clk(clk), .rst_n(rst_n), .valid_in(v_2_0), .acc_clear(acc_clear), .act_in(a_2_0), .w_north(w_2_0), .act_out(a_2_1), .w_south(w_3_0), .psum_out(psum_2_0), .valid_out(v_2_1));
    pe #(.WIDTH(8)) u_pe_2_1 (.clk(clk), .rst_n(rst_n), .valid_in(v_2_1), .acc_clear(acc_clear), .act_in(a_2_1), .w_north(w_2_1), .act_out(a_2_2), .w_south(w_3_1), .psum_out(psum_2_1), .valid_out(v_2_2));
    pe #(.WIDTH(8)) u_pe_2_2 (.clk(clk), .rst_n(rst_n), .valid_in(v_2_2), .acc_clear(acc_clear), .act_in(a_2_2), .w_north(w_2_2), .act_out(a_2_3), .w_south(w_3_2), .psum_out(psum_2_2), .valid_out(v_2_3));
    pe #(.WIDTH(8)) u_pe_2_3 (.clk(clk), .rst_n(rst_n), .valid_in(v_2_3), .acc_clear(acc_clear), .act_in(a_2_3), .w_north(w_2_3), .act_out(a_2_4), .w_south(w_3_3), .psum_out(psum_2_3), .valid_out(v_2_4));
    pe #(.WIDTH(8)) u_pe_3_0 (.clk(clk), .rst_n(rst_n), .valid_in(v_3_0), .acc_clear(acc_clear), .act_in(a_3_0), .w_north(w_3_0), .act_out(a_3_1), .w_south(w_4_0), .psum_out(psum_3_0), .valid_out(v_3_1));
    pe #(.WIDTH(8)) u_pe_3_1 (.clk(clk), .rst_n(rst_n), .valid_in(v_3_1), .acc_clear(acc_clear), .act_in(a_3_1), .w_north(w_3_1), .act_out(a_3_2), .w_south(w_4_1), .psum_out(psum_3_1), .valid_out(v_3_2));
    pe #(.WIDTH(8)) u_pe_3_2 (.clk(clk), .rst_n(rst_n), .valid_in(v_3_2), .acc_clear(acc_clear), .act_in(a_3_2), .w_north(w_3_2), .act_out(a_3_3), .w_south(w_4_2), .psum_out(psum_3_2), .valid_out(v_3_3));
    pe #(.WIDTH(8)) u_pe_3_3 (.clk(clk), .rst_n(rst_n), .valid_in(v_3_3), .acc_clear(acc_clear), .act_in(a_3_3), .w_north(w_3_3), .act_out(a_3_4), .w_south(w_4_3), .psum_out(psum_3_3), .valid_out(v_3_4));
endmodule
