#!/usr/bin/env python3
"""Root-only native transport with real local TLS; no external endpoint."""
import os,pathlib,pwd,grp,tempfile,subprocess,threading,ssl,http.server
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-time-tls-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    host="fixture.lab.workers.dev";nonce="a"*64
    cert=d/"cert";key=d/"key"
    subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN="+host,"-addext","subjectAltName=DNS:"+host,"-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
    cert.chmod(0o644)
    src=(ROOT/"rr-time-fetch.c").read_text().replace('getpwnam("rrupdate")','getpwnam("nobody")').replace('getgrnam("rrupdate")','getgrnam("'+grp.getgrgid(u.pw_gid).gr_name+'")')
    (d/"fetch.c").write_text(src)
    exe=d/"fetch"
    flags=subprocess.check_output(["pkg-config","--cflags","--libs","libcurl"],text=True).split()
    subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror","-DRR_FIXTURE_TLS",str(d/"fetch.c"),"-o",str(exe)]+flags,check=True)
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            assert self.path=="/v1/time/"+nonce
            mode=self.server.mode
            body=b"x"*257 if mode=="large" else b"fixture\n"
            self.send_response(302 if mode=="redirect" else 200)
            if mode=="redirect":self.send_header("Location","https://example.invalid/")
            if mode=="encoding":self.send_header("Content-Encoding","gzip")
            self.send_header("Content-Length",str(len(body)));self.end_headers()
            try:self.wfile.write(body)
            except (BrokenPipeError,ssl.SSLError):pass
        def log_message(self,*a):pass
    server=http.server.HTTPServer(("127.0.0.1",0),Handler)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
    server.socket=ctx.wrap_socket(server.socket,server_side=True)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    env=dict(os.environ,RR_TEST_PORT=str(server.server_port),RR_TEST_CA=str(cert))
    def run(expect,mode="ok",h=host,n=nonce,**kw):
        server.mode=mode
        r=subprocess.run([str(exe),h,n],env=env,capture_output=True,timeout=6,**kw)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        assert r.stdout==(b"fixture\n" if expect==0 else b"")
    try:
        run(0);run(3,"large");run(3,"redirect");run(3,"encoding")
        run(3,h="wrong.lab.workers.dev")
        run(2,h="fixture.lab.workers.dev@evil.invalid")
        run(2,n="bad")
        run(2,user=u.pw_uid,group=u.pw_gid,extra_groups=[])
    finally:server.shutdown();server.server_close()
print("RR-11 time HTTPS hostname, TLS, response bound, redirect and privilege refusal PASS")
