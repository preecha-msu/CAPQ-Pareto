import asyncio, os, sys, time
from aioquic.asyncio import connect, serve
from aioquic.quic.configuration import QuicConfiguration

PAYLOAD_1CT = os.urandom(132103)

def handle_stream(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    async def _echo():
        try:
            while True:
                req = await reader.read(8)
                if not req:
                    break
                writer.write(PAYLOAD_1CT)
                await writer.drain()
        except Exception:
            pass
        try:
            writer.write_eof()
        except Exception:
            pass
    asyncio.ensure_future(_echo())

async def run_aioquic_profile(host: str, port: int, profile_lbl: str, out_csv: str):
    srv_cfg = QuicConfiguration(is_client=False, alpn_protocols=["capq-1ct"])
    srv_cfg.load_cert_chain("/tmp/v9_quic_cert.pem", "/tmp/v9_quic_key.pem")
    srv_cfg.max_data = 64 * 1024 * 1024
    srv_cfg.max_stream_data = 16 * 1024 * 1024

    cli_cfg = QuicConfiguration(is_client=True, alpn_protocols=["capq-1ct"])
    cli_cfg.verify_mode = 0
    cli_cfg.max_data = 64 * 1024 * 1024
    cli_cfg.max_stream_data = 16 * 1024 * 1024

    server = await serve(host, port, configuration=srv_cfg, stream_handler=handle_stream)
    try:
        hs_times = []
        for _ in range(8):
            t0 = time.perf_counter()
            async with connect(host, port, configuration=cli_cfg) as client:
                await client.wait_connected()
                hs_times.append((time.perf_counter() - t0) * 1000.0)
        cold_hs_ms = sum(hs_times) / len(hs_times)

        lats = []
        c0 = time.process_time()
        async with connect(host, port, configuration=cli_cfg) as client:
            await client.wait_connected()
            reader, writer = await client.create_stream()
            for _ in range(120):
                q0 = time.perf_counter()
                writer.write(b"QRY1CT00")
                await writer.drain()
                buf = await reader.readexactly(132103)
                assert len(buf) == 132103
                lats.append((time.perf_counter() - q0) * 1000.0)
            writer.write_eof()
        cpu_ms_q = ((time.process_time() - c0) * 1000.0) / len(lats)
    finally:
        server.close()

    lats.sort()
    p50 = lats[int(0.50 * len(lats))]
    p95 = lats[int(0.95 * len(lats))]
    p99 = lats[min(len(lats) - 1, int(0.99 * len(lats)))]
    with open(out_csv, "a", newline="", encoding="utf-8") as fp:
        fp.write(f"{profile_lbl},IETF_RFC9000_QUIC_aioquic1.2,Classical_X25519_TLS1.3,120,{len(lats)},{cold_hs_ms:.3f},{p50:.3f},{p95:.3f},{p99:.3f},{cpu_ms_q:.3f},0.000\n")

if __name__ == "__main__":
    asyncio.run(run_aioquic_profile(sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]))
