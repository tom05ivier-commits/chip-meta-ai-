`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// pe.v -- Processing Element output-stationary (MAC + akumulator lokal 32-bit)
// width=8 (INT8 signed). Protokol: driver pre-skew stream; valid_in
// dijaga selama jendela tile; acc_clear (1 siklus, valid=0) mengosongkan
// akumulator untuk tile berikutnya TANPA reset pipeline. valid_out adalah
// valid_in yang diregistrasi (rantai valid per-hop ke timur).
module pe #(
    parameter integer WIDTH = 8,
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
