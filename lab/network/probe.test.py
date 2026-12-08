#!/usr/bin/env python3
"""Real pinned ucode DNS and curl HTTPS; all network activity loopback-only."""
import http.server
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import struct
import subprocess
import tempfile
import threading
import time

ROOT=Path(__file__).resolve().parent
UCODE=os.environ["RR_UCODE"]
mode="answer"
queries=[]
hits=[]
dns=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
dns.bind(("127.0.0.1",0))
dns.settimeout(.2)
done=threading.Event()
def dns_loop():
    while not done.is_set():
        try:
            msg,addr=dns.recvfrom(4096)
        except socket.timeout:
            continue
        except OSError:
            return
        i=12
        labels=[]
        while i<len(msg) and msg[i]:
            n=msg[i]; labels.append(msg[i+1:i+1+n]);i+=n+1
        question=msg[12:i+5]
        name=b".".join(labels)
        queries.append(name)
        if name!=b"example.com" or mode=="timeout":
            continue
        flags=0x8183 if mode=="nxdomain" else 0x8180
        answer=(b"\xc0\x0c"+struct.pack("!HHIH",1,1,60,4)+socket.inet_aton("192.0.2.1")) if mode=="answer" else b""
        reply=msg[:2]+struct.pack("!HHHHH",flags,1,int(bool(answer)),0,0)+question+answer
        dns.sendto(reply,addr)
thread=threading.Thread(target=dns_loop,daemon=True);thread.start()
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def do_HEAD(self):
        hits.append((self.path,self.headers.get("Authorization")))
        self.send_response(302 if mode=="redirect" else 204)
        if mode=="redirect": self.send_header("Location","https://never.invalid/")
        self.end_headers()
try:
    with tempfile.TemporaryDirectory(prefix="rr-probe-") as tmp:
        p=Path(tmp);key=p/"key.pem";cert=p/"ca.pem"
        subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=example.com","-addext","subjectAltName=DNS:example.com","-keyout",str(key),"-out",str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        server=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
        server.socket=ctx.wrap_socket(server.socket,server_side=True)
        th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
        try:
            # Patch only temporary fixture copies. Production target/options stay fixed.
            (p/"dns.uc").write_text((ROOT/"dns.uc").read_text().replace("type:['A'],timeout:2000",f"type:['A'],nameserver:['127.0.0.1#{dns.getsockname()[1]}'],timeout:2000"))
            bindir=p/"bin";bindir.mkdir()
            (bindir/"ucode").symlink_to(UCODE)
            curl=shutil.which("curl");assert curl
            wrapper=bindir/"curl"
            wrapper.write_text(f'#!/bin/sh\nexec "{curl}" "$@" --connect-to example.com:443:127.0.0.1:{server.server_port}\n')
            wrapper.chmod(0o700)
            script=p/"probe.sh"
            script.write_text((ROOT/"probe.sh").read_text().replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin",f"PATH={bindir}:/usr/sbin:/usr/bin:/sbin:/bin").replace("unset CURL_CA_BUNDLE SSL_CERT_FILE SSL_CERT_DIR","# fixture CA injection"))
            env=os.environ.copy()
            env["HTTPS_PROXY"]="http://127.0.0.1:1"
            env["CURL_CA_BUNDLE"]=str(cert)
            def run(expected,trust=True):
                e=env.copy()
                if not trust:e["CURL_CA_BUNDLE"]=str(p/"missing-ca.pem")
                r=subprocess.run(["sh",str(script),"--probe"],env=e,capture_output=True,timeout=15)
                assert r.returncode==0,(r.returncode,r.stderr)
                assert json.loads(r.stdout)==expected,(r.stdout,expected)
                assert not r.stderr and b"192.0.2.1" not in r.stdout and b"example.com" not in r.stdout
            denied=subprocess.run(["sh",str(script)],env=env,capture_output=True,timeout=3)
            assert denied.returncode==2 and not denied.stdout and not queries and not hits
            # Only synthetic replies: diagnose the module and script independently.
            raw_script=p/"raw-fixture.uc"
            raw_script.write_text("import { query } from 'resolv'; print(query('example.com',{type:['A'],nameserver:['127.0.0.1#"+str(dns.getsockname()[1])+"'],timeout:2000,retries:1,edns_maxsize:0}), '\\n');")
            raw=subprocess.run([UCODE,str(raw_script)],capture_output=True,timeout=5)
            direct=subprocess.run([UCODE,str(p/"dns.uc"),"probe"],capture_output=True,timeout=5)
            print("synthetic DNS module",raw.returncode,raw.stdout,raw.stderr,"script",direct.returncode,direct.stdout,direct.stderr,flush=True)
            assert raw.returncode==0 and direct.returncode==0 and direct.stdout.strip()==b"resolved" and not direct.stderr
            run({"v":1,"dns_a":"resolved","https":"http_ok"})
            mode="nxdomain";run({"v":1,"dns_a":"nxdomain","https":"http_ok"})
            mode="timeout";run({"v":1,"dns_a":"timeout","https":"http_ok"})
            mode="redirect";run({"v":1,"dns_a":"unknown","https":"http_response"})
            mode="answer"
            # Without fixture trust, TLS must not reach HTTP handler.
            e=env.copy();e.pop("CURL_CA_BUNDLE",None);e.pop("SSL_CERT_FILE",None);e.pop("SSL_CERT_DIR",None)
            before=len(hits)
            r=subprocess.run(["sh",str(script),"--probe"],env=e,capture_output=True,timeout=15)
            assert json.loads(r.stdout)=={"v":1,"dns_a":"resolved","https":"tls_failure"},r.stdout
            assert len(hits)==before
            assert hits==[("/",None)]*4,hits
            assert queries and set(queries)=={b"example.com"}
            print("5 loopback DNS/TLS scenarios and disabled gate PASS")
        finally:
            server.shutdown();server.server_close();th.join(timeout=3)
finally:
    done.set();thread.join(timeout=2);dns.close()
