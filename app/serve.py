"""Start Sayslip on plain HTTP and, for phones on the same Wi-Fi, on HTTPS.

Phone browsers only allow the microphone on HTTPS. This serves the same app on a
second port with a self-signed certificate made on first start, so a phone can
open a worker link at https://<this computer's address>:8443 without a tunnel.
Both ports run in one process so every request shares one database connection.
"""
from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
from pathlib import Path

import uvicorn


def _certificate(directory: Path) -> tuple[Path, Path] | None:
    cert, key = directory / "sayslip.crt", directory / "sayslip.key"
    if cert.is_file() and key.is_file():
        return cert, key
    if not shutil.which("openssl"):
        print("sayslip: openssl is not installed, so HTTPS for phones is off.", flush=True)
        return None
    directory.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "825",
                        "-subj", "/CN=Sayslip demo", "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
                        "-keyout", str(key), "-out", str(cert)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.SubprocessError):
        print("sayslip: could not make a certificate, so HTTPS for phones is off.", flush=True)
        return None
    key.chmod(0o600)
    return cert, key


async def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    servers = [uvicorn.Server(uvicorn.Config("app.main:app", host=host, port=port))]
    https_port = os.environ.get("HTTPS_PORT", "8443").strip()
    if https_port and https_port != "0":
        tls = _certificate(Path(os.environ.get("TLS_DIR", Path(os.environ.get("DATABASE_PATH", "data/sayslip.db")).parent / "tls")))
        if tls:
            servers.append(uvicorn.Server(uvicorn.Config(
                "app.main:app", host=host, port=int(https_port),
                ssl_certfile=str(tls[0]), ssl_keyfile=str(tls[1]))))
    print(f"sayslip: open http://localhost:{port} on this computer.", flush=True)
    if len(servers) > 1:
        print(f"sayslip: phones on the same Wi-Fi open https://<this computer's address>:{https_port} "
              "(on a Mac: ipconfig getifaddr en0). Accept the certificate warning once.", flush=True)
    await asyncio.gather(*(server.serve() for server in servers))


if __name__ == "__main__":
    asyncio.run(main())
