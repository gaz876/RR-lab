#!/usr/bin/env python3
"""Real curl/TLS against a loopback-only server; all credentials are fixtures."""
import http.server
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile
import threading
import time

REPO = Path(__file__).resolve().parents[2]
TOKEN = "0" * 64
PAYLOAD = {"v": 2, "telemetry": {"v": 1, "uptime_s": 12, "mem_total_kib": 100, "mem_available_kib": 50, "load1_milli": 10}, "inventory": None, "services": None}
requests = []
mode = "ok"

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        requests.append((self.path, self.headers.get("Authorization"), json.loads(body)))
        if mode == "slow":
            time.sleep(14)
        status = {"redirect": 307, "auth": 401, "busy": 429}.get(mode, 200)
        try:
            self.send_response(status)
            if mode == "redirect":
                self.send_header("Location", "https://telemetry.invalid/never")
            self.send_header("Content-Length", "0")
            self.end_headers()
        except (BrokenPipeError, ConnectionResetError, ssl.SSLError):
            pass

with tempfile.TemporaryDirectory(prefix="rr-tls-") as tmp:
    root = Path(tmp)
    ca = root / "ca.pem"
    key = root / "key.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048",
                    "-nodes", "-days", "1", "-subj", "/CN=telemetry.invalid",
                    "-addext", "subjectAltName=DNS:telemetry.invalid",
                    "-keyout", str(key), "-out", str(ca)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(ca, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        # Only the fixture copy is redirected to temporary configuration paths.
        script = root / "send.sh"
        script.write_text((REPO / "lab/snapshot/send.sh").read_text()
                          .replace("/etc/rr-diagnostics/", tmp + "/")
                          .replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin", "PATH=" + tmp + "/bin:/usr/sbin:/usr/bin:/sbin:/bin")
                          .replace("unset CURL_CA_BUNDLE SSL_CERT_FILE SSL_CERT_DIR", "# fixture trust injection only"))
        sample = root / "collect.sh"
        sample.write_text("#!/bin/sh\nprintf '%s\\n' '" + json.dumps(PAYLOAD) + "'\n")
        sample.chmod(0o700)
        (root / "v2-token").write_text(TOKEN + "\n")
        curl = shutil.which("curl")
        assert curl, "real curl missing"
        bindir = root / "bin"
        bindir.mkdir()
        wrapper = bindir / "curl"
        # Route both synthetic hostnames to loopback without changing TLS SNI.
        # Keep production curl flags intact, including -q and timeout values.
        wrapper.write_text("#!/bin/sh\nexec " + curl + ' "$@" '
            + "--connect-to telemetry.invalid:443:127.0.0.1:" + str(server.server_port)
            + " --connect-to wrong.invalid:443:127.0.0.1:" + str(server.server_port) + "\n")
        wrapper.chmod(0o700)
        env = os.environ.copy()
        env["PATH"] = str(bindir) + os.pathsep + env["PATH"]
        env.pop("SSL_CERT_FILE", None)
        env.pop("SSL_CERT_DIR", None)
        env.pop("CURL_CA_BUNDLE", None)
        # Also prove production --noproxy overrides proxy environment.
        env["HTTPS_PROXY"] = "http://127.0.0.1:1"
        env["https_proxy"] = env["HTTPS_PROXY"]
        env["ALL_PROXY"] = env["HTTPS_PROXY"]

        def check(name, expected, host="telemetry.invalid", trusted=True, hits=1):
            before = len(requests)
            (root / "v2-endpoint").write_text("https://" + host + "/v2/telemetry\n")
            e = env.copy()
            if trusted:
                e["CURL_CA_BUNDLE"] = str(ca)
            start = time.monotonic()
            result = subprocess.run(["sh", str(script)], env=e, timeout=16,
                                    capture_output=True)
            elapsed = time.monotonic() - start
            assert result.returncode == expected, (name, result.returncode, expected)
            assert len(requests) - before == hits, (name, requests[before:])
            assert TOKEN.encode() not in result.stdout + result.stderr
            if hits:
                assert requests[-1] == ("/v2/telemetry", "Bearer " + TOKEN, PAYLOAD)
            print(name + ": PASS", flush=True)
            return elapsed

        check("trusted TLS", 0)
        check("untrusted certificate", 4, trusted=False, hits=0)
        check("hostname mismatch", 4, host="wrong.invalid", hits=0)
        mode = "redirect"
        check("redirect not followed", 7)
        mode = "auth"
        check("authorization rejected", 5)
        mode = "busy"
        check("rate limited", 6)
        mode = "slow"
        elapsed = check("real transfer timeout", 4)
        assert 10 <= elapsed <= 15, elapsed
        mode = "ok"
        before = len(requests)
        (root / "v2-endpoint").write_text("https://telemetry.invalid/v1/telemetry\n")
        result = subprocess.run(["sh", str(script)], env=env, timeout=16, capture_output=True)
        assert result.returncode == 2 and len(requests) == before
        (root / "v2-endpoint").write_text("https://telemetry.invalid/v2/telemetry\n")
        sample.write_text("#!/bin/sh\nexit 3\n")
        result = subprocess.run(["sh", str(script)], env=env, timeout=16, capture_output=True)
        assert result.returncode == 3 and len(requests) == before
        sample.write_text("#!/bin/sh\nhead -c 2049 /dev/zero | tr '\\000' x\n")
        result = subprocess.run(["sh", str(script)], env=env, timeout=16, capture_output=True)
        assert result.returncode == 3 and len(requests) == before
        print("10 loopback HTTPS cases passed")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
