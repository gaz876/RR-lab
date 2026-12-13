#!/usr/bin/env python3
"""Real dnsmasq with disposable loopback listeners and synthetic DNS upstreams."""
import collections
import contextlib
import ipaddress
import os
from pathlib import Path
import shutil
import signal
import socket
import socketserver
import struct
import subprocess
import tempfile
import threading
import time
import unittest

LOOPBACK = "127.0.0.1"
MANAGED = "split.test"
BLOCKED = "ads.test"
CHILD = "video.ads.test"
ALLOWED = "allow.ads.test"
RISK = "allow.split.test"
ORDINARY = "ordinary.test"
LAN = "router.home.arpa"
IPV4 = 1
IPV6 = 28
DIRECT = {IPV4: "192.0.2.10", IPV6: "2001:db8::10"}
VPN = {IPV4: "198.51.100.10", IPV6: "2001:db8:1::10"}
SPLIT = {IPV4: "198.18.0.10", IPV6: "2001:db8:2::10"}
NO_ANSWER = (3, 0, b"")


def wire_name(name):
    return b"".join(bytes((len(part),)) + part.encode("ascii") for part in name.split(".")) + b"\0"


def receive_exact(sock, size):
    result = bytearray()
    while len(result) < size:
        data = sock.recv(size - len(result))
        if not data:
            raise OSError("truncated DNS TCP frame")
        result.extend(data)
    return bytes(result)


def query(port, name, qtype, tcp=False, timeout=1.0, txid=0x9851):
    request = struct.pack("!6H", txid, 0x0100, 1, 0, 0, 0) + wire_name(name) + struct.pack("!HH", qtype, 1)
    if tcp:
        with socket.create_connection((LOOPBACK, port), timeout) as sock:
            sock.sendall(struct.pack("!H", len(request)) + request)
            size = struct.unpack("!H", receive_exact(sock, 2))[0]
            reply = receive_exact(sock, size)
    else:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(timeout)
            sock.connect((LOOPBACK, port))
            sock.send(request)
            reply = sock.recv(2048)
    ident, flags, questions, answers, _, _ = struct.unpack_from("!6H", reply)
    if ident != txid or not flags & 0x8000 or flags & 0x0200 or questions != 1:
        raise AssertionError("invalid DNS fixture response header")
    if reply[12:len(request)] != request[12:]:
        raise AssertionError("DNS response does not echo the question")
    return flags & 15, answers, reply[len(request):]


class UDPHandler(socketserver.BaseRequestHandler):
    def handle(self):
        packet, sock = self.request
        reply = self.server.reply(packet, False)
        if reply is not None:
            sock.sendto(reply, self.client_address)


class TCPHandler(socketserver.BaseRequestHandler):
    def handle(self):
        with self.request as conn:
            conn.settimeout(1)
            size = struct.unpack("!H", receive_exact(conn, 2))[0]
            reply = self.server.reply(receive_exact(conn, size), True)
            if reply is not None:
                conn.sendall(struct.pack("!H", len(reply)) + reply)


@contextlib.contextmanager
def upstream(addresses):
    hits = collections.Counter()
    lock = threading.Lock()
    unavailable = threading.Event()

    def reply(packet, tcp):
        ident, flags, nquestions, _, _, _ = struct.unpack_from("!6H", packet)
        if nquestions != 1:
            raise AssertionError("unexpected upstream DNS shape")
        labels, pos = [], 12
        while packet[pos]:
            length = packet[pos]
            if length > 63:
                raise AssertionError("unexpected compressed DNS question")
            labels.append(packet[pos + 1:pos + 1 + length].decode("ascii").lower())
            pos += 1 + length
        kind, klass = struct.unpack_from("!HH", packet, pos + 1)
        if klass != 1 or kind not in addresses:
            raise AssertionError("unexpected upstream DNS type")
        with lock:
            hits[(".".join(labels), kind, tcp)] += 1
        if unavailable.is_set():
            return None
        data = ipaddress.ip_address(addresses[kind]).packed
        return (struct.pack("!6H", ident, 0x8080 | (flags & 0x0100), 1, 1, 0, 0) +
                packet[12:pos + 5] + b"\xc0\x0c" + struct.pack("!HHIH", kind, 1, 5, len(data)) + data)

    with socketserver.UDPServer((LOOPBACK, 0), UDPHandler) as udp:
        port = udp.server_address[1]
        with socketserver.TCPServer((LOOPBACK, port), TCPHandler) as tcp:
            workers = []
            for server in [udp, tcp]:
                server.reply = reply
                worker = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .025}, daemon=True)
                worker.start()
                workers.append((server, worker))
            try:
                yield port, hits, unavailable
            finally:
                for server, worker in workers:
                    server.shutdown()
                    worker.join(timeout=2)


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tcp:
        tcp.bind((LOOPBACK, 0))
        port = tcp.getsockname()[1]
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            udp.bind((LOOPBACK, port))
        return port


@contextlib.contextmanager
def resolver(binary, directory, upstream_port, split_port):
    port = free_port()
    rules = directory / "servers"
    rules.write_text("", encoding="ascii")
    args = [binary, "--conf-file=", "--keep-in-foreground", "--bind-interfaces",
            f"--listen-address={LOOPBACK}", f"--port={port}", "--no-resolv", "--no-hosts",
            "--cache-size=0", f"--pid-file={directory / 'dnsmasq.pid'}", f"--servers-file={rules}",
            f"--server={LOOPBACK}#{upstream_port}", f"--server=/{MANAGED}/{LOOPBACK}#{split_port}",
            f"--host-record={LAN},192.0.2.1,2001:db8::1"]
    syntax = subprocess.run([*args, "--test"], capture_output=True, check=True, timeout=5)
    assert b"syntax check OK" in syntax.stderr
    with (directory / "dnsmasq.log").open("w+b") as output:
        child = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=output, stderr=output)
        try:
            wait_for(child, lambda: query(port, LAN, IPV4, timeout=.2)[1] == 1)
            yield port, rules, child
        except Exception:
            output.seek(0)
            print(output.read().decode("utf-8", "replace"))
            raise
        finally:
            if child.poll() is None:
                child.terminate()
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=3)


def wait_for(child, check):
    limit = time.monotonic() + 4
    while time.monotonic() < limit and child.poll() is None:
        try:
            if check():
                return
        except OSError:
            pass
        time.sleep(.025)
    raise AssertionError(f"dnsmasq did not reach expected loopback state (exit={child.poll()})")


def apply_rules(child, path, lines):
    staging = path.with_suffix(".next")
    staging.write_text("".join(line + "\n" for line in lines), encoding="ascii")
    staging.replace(path)
    child.send_signal(signal.SIGHUP)


class FixtureTransport(unittest.TestCase):
    def test_synthetic_upstream(self):
        with upstream(DIRECT) as (port, hits, _unavailable):
            for tcp in [False, True]:
                for family in [IPV4, IPV6]:
                    code, count, answer = query(port, ORDINARY, family, tcp)
                    self.assertEqual((code, count), (0, 1))
                    self.assertTrue(answer.endswith(ipaddress.ip_address(DIRECT[family]).packed))
                    self.assertEqual(hits[(ORDINARY, family, tcp)], 1)


class Conformance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.binary = os.environ.get("RR_DNSMASQ") or shutil.which("dnsmasq")
        if not cls.binary:
            raise RuntimeError("dnsmasq is required (dnsmasq-base in Ubuntu); no test skipped")

    def address(self, port, name, family, expected, tcp=False):
        code, count, answer = query(port, name, family, tcp)
        self.assertEqual((code, count), (0, 1))
        self.assertEqual(answer[-len(ipaddress.ip_address(expected).packed):], ipaddress.ip_address(expected).packed)

    def test_scoped_blocking_allow_and_rollback(self):
        with (tempfile.TemporaryDirectory(prefix="rr-adblock-") as work,
              upstream(DIRECT) as (direct, direct_hits, direct_unavailable),
              upstream(VPN) as (vpn, vpn_hits, _vpn_unavailable),
              upstream(SPLIT) as (split, split_hits, _split_unavailable)):
            roots = [Path(work) / x for x in ("direct", "vpn")]
            for root in roots:
                root.mkdir()
            with (resolver(self.binary, roots[0], direct, split) as (dp, rules, dc),
                  resolver(self.binary, roots[1], vpn, split) as (vp, _vp_rules, _vc)):
                for family in [IPV4, IPV6]:
                    self.address(dp, CHILD, family, DIRECT[family])
                    self.address(vp, CHILD, family, VPN[family])
                    self.address(dp, RISK, family, SPLIT[family])
                    self.address(vp, RISK, family, SPLIT[family])

                before = direct_hits.copy()
                apply_rules(dc, rules, [f"server=/{BLOCKED}/", f"server=/{ALLOWED}/#"])
                wait_for(dc, lambda: query(dp, CHILD, IPV4) == NO_ANSWER)
                for tcp in [False, True]:
                    for family in [IPV4, IPV6]:
                        self.assertEqual(query(dp, BLOCKED, family, tcp), NO_ANSWER)
                        self.assertEqual(query(dp, CHILD, family, tcp), NO_ANSWER)
                        self.address(dp, ALLOWED, family, DIRECT[family], tcp)
                        self.address(dp, ORDINARY, family, DIRECT[family], tcp)
                        self.address(dp, RISK, family, SPLIT[family], tcp)
                        self.address(dp, LAN, family, {IPV4: "192.0.2.1", IPV6: "2001:db8::1"}[family], tcp)
                        self.address(vp, CHILD, family, VPN[family], tcp)
                        self.assertEqual(direct_hits[(CHILD, family, tcp)], before[(CHILD, family, tcp)])
                        self.assertEqual(direct_hits[(BLOCKED, family, tcp)], 0)
                        self.assertGreater(vpn_hits[(CHILD, family, tcp)], 0)
                        self.assertGreater(split_hits[(RISK, family, tcp)], 0)

                # The adblock-fast allow syntax routes a more-specific name to the
                # normal upstream and can override a split/FakeIP parent rule.
                apply_rules(dc, rules, [f"server=/{BLOCKED}/", f"server=/{RISK}/#"])
                wait_for(dc, lambda: query(dp, RISK, IPV4)[2].endswith(ipaddress.ip_address(DIRECT[IPV4]).packed))
                for family in [IPV4, IPV6]:
                    self.address(dp, RISK, family, DIRECT[family])
                    self.address(vp, RISK, family, SPLIT[family])

                # Losing one default resolver must not use the other segment's
                # resolver or change the configured split/LAN behavior.
                direct_unavailable.set()
                before_loss = vpn_hits[(ORDINARY, IPV4, False)]
                try:
                    code, count, _ = query(dp, ORDINARY, IPV4, timeout=.35)
                except TimeoutError:
                    pass
                else:
                    self.assertEqual((code, count), (2, 0))
                self.assertEqual(vpn_hits[(ORDINARY, IPV4, False)], before_loss)
                self.address(dp, MANAGED, IPV4, SPLIT[IPV4])
                self.address(dp, LAN, IPV4, "192.0.2.1")
                self.address(vp, ORDINARY, IPV4, VPN[IPV4])
                direct_unavailable.clear()

                apply_rules(dc, rules, [])
                wait_for(dc, lambda: query(dp, CHILD, IPV4)[1] == 1)
                for tcp in [False, True]:
                    for family in [IPV4, IPV6]:
                        self.address(dp, CHILD, family, DIRECT[family], tcp)
                        self.address(dp, RISK, family, SPLIT[family], tcp)
                        self.address(vp, CHILD, family, VPN[family], tcp)


if __name__ == "__main__":
    unittest.main(verbosity=2)
