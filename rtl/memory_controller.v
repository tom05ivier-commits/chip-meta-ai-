`timescale 1ns/1ps
// SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
// memory_controller.v -- Controller memori SRAM-backed FUNGSIONAL.
// Antarmuka client valid/ready satu transaksi: latch alamat/data, eksekusi
// pada siklus berikutnya dengan rsp_valid tepat SATU siklus. Penyimpanan:
// mem arrey + paritas per-word (deteksi error via ecc_error saat baca).
// CATATAN: ini BUKAN LPDDR/HBM PHY — tidak ada pin bus eksternal; alamat
// word = req_addr[$clog2(DEPTH)-1:0] (aliasing di luar rentang terdokumentasi).
module memory_controller #(
    parameter integer DATA_W = 64,
    parameter integer DEPTH  = 256,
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
