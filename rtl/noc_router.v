`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// noc_router_0.v -- Router NoC XY-routing FUNGSIONAL per-flit.
// Header flit 64-bit: [63:61]=dst_x, [60:58]=dst_y, sisanya payload.
// SRC_X/SRC_Y parameter menunjukkan koordinat router ini. Satu flit per
// siklus per port; prioritas tetap lokal>north>south>west>east; TIDAK ada
// FIFO/backpressure (flit berlebih dibuang — keterbatasan terdokumentasi).
module noc_router_0 #(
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
