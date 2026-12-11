`timescale 1ns/1ps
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
