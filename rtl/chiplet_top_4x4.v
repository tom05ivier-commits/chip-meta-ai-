`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// chiplet_top_4x4.v -- Kerangka integrasi SATU chiplet: NoC lokal ->
// memory controller, array systolic digerakkan data memori. Skeleton
// elaborasi/sintesis (bukan SoC penuh: belum ada PHY LPDDR/HBM, DMA, DFT,
// clock/reset tree, atau kendala SDC/PDK).
module chiplet_top_4x4 #(
    parameter integer WIDTH = 8, parameter integer ROWS = 4, parameter integer COLS = 4
)(
    input  wire clk, input wire rst_n,
    input  wire [63:0] noc_in_l, input wire noc_in_l_valid,
    input  wire [31:0] act_left_flat,
    input  wire [31:0] weight_top_flat,
    input  wire array_valid, input wire array_clear,
    output wire [511:0] psum_flat,
    output wire [3:0] array_valid_flat,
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
        .req_write(noc_out_l[32]), .req_addr({noc_out_l[31:0]}),
        .req_wdata(noc_out_l), .rsp_valid(mem_rsp_valid),
        .rsp_rdata(mem_rsp_rdata), .ecc_error(mem_ecc_error));
    systolic_array_4x4 u_array (.clk(clk), .rst_n(rst_n),
        .valid_in(array_valid), .acc_clear(array_clear),
        .act_left_flat(act_left_flat), .weight_top_flat(weight_top_flat),
        .psum_flat(psum_flat), .valid_flat(array_valid_flat));
endmodule
