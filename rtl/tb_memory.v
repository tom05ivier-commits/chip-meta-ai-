`timescale 1ns/1ps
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
