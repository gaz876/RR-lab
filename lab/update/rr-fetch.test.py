#!/usr/bin/env python3
"""Actual native libcurl TLS transport, local synthetic HTTPS only."""
import os,pathlib,subprocess,tempfile,ssl,threading,http.server,time
BIN=os.environ["RR_FETCH_FIXTURE"]
class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(self,*args):pass
    def reply(self,status,body=b"",headers=()):
        self.send_response(status)
        for k,v in headers:self.send_header(k,v)
        self.send_header("Content-Length",str(len(body)));self.end_headers()
        if body:
            try:self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError,ssl.SSLError):pass
    def do_GET(self):
        requests.append((self.headers.get("Host"),self.path))
        assert not self.headers.get("Authorization")
        if self.headers.get("Host")=="api.github.com":
            assert self.headers.get("X-GitHub-Api-Version")=="2026-03-10"
            if self.path.endswith("/releases/latest"):return self.reply(200,b'{"fixture":true}')
            n=int(self.path.rsplit("/",1)[1])
            if n==1:return self.reply(200,b"abc")
            if n==2:return self.reply(302,b"redirect",(("Location","https://release-assets.githubusercontent.com/a?opaque=1"),))
            if n==3:return self.reply(302,b"",(("Location","https://evil.invalid/a"),))
            if n==4:return self.reply(302,b"",(("Location","https://release-assets.githubusercontent.com/again"),))
            if n==5:return self.reply(200,b"abcd")
            if n==6:return self.reply(200,b"ab")
            if n==7:
                self.send_response(200);self.send_header("Transfer-Encoding","chunked");self.end_headers()
                try:self.wfile.write(b"4\r\nabcd\r\n0\r\n\r\n")
                except OSError:pass
                return
            if n==8:return self.reply(200,b"abc",(("Content-Encoding","gzip"),))
            if n==9:return self.reply(302,b"",(("Location","https://release-assets.githubusercontent.com/a"),("Location","https://evil.invalid/a")))
            if n==10:
                self.send_response(200);self.send_header("X-Large","a"*17000);self.send_header("Content-Length","3");self.end_headers()
                try:self.wfile.write(b"abc")
                except OSError:pass
                return
            if n==11:
                time.sleep(14)
                return self.reply(200,b"abc")
        else:
            assert self.headers.get("Host")=="release-assets.githubusercontent.com"
            assert not self.headers.get("X-GitHub-Api-Version")
            if self.path=="/a?opaque=1":return self.reply(200,b"abc")
            if self.path=="/again":return self.reply(302,b"",(("Location","https://release-assets.githubusercontent.com/a"),))
        self.reply(404)
with tempfile.TemporaryDirectory(prefix="rr-fetch-tls-") as raw:
    d=pathlib.Path(raw);cert=d/"cert.pem";key=d/"key.pem"
    subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=api.github.com","-addext","subjectAltName=DNS:api.github.com,DNS:release-assets.githubusercontent.com","-keyout",str(key),"-out",str(cert)],check=True,capture_output=True)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
    srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
    srv.socket=ctx.wrap_socket(srv.socket,server_side=True)
    requests=[]
    thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
    env={**os.environ,"RR_TEST_PORT":str(srv.server_port),"RR_TEST_CA":str(cert),"HTTPS_PROXY":"http://127.0.0.1:1","ALL_PROXY":"http://127.0.0.1:1"}
    def run(*args,code=0,override=None):
        r=subprocess.run([BIN,*args],env={**env,**(override or {})},capture_output=True,timeout=30)
        assert r.returncode==code,(args,r.returncode,r.stdout,r.stderr)
        assert not r.stderr
        return r.stdout
    try:
        assert run("--latest")==b'{"fixture":true}'
        assert run("--asset","1","3")==b"abc"
        assert run("--asset","2","3")==b"abc"
        for n in range(3,11):
            run("--asset",str(n),"3",code=3)
        n=len(requests)
        for args in [("--asset","01","3"),("--asset","1","0"),("--asset","1","2097153"),("--asset","1/evil","3"),("--url","https://evil.invalid")]:
            run(*args,code=2)
        assert len(requests)==n
        run("--asset","1","3",code=3,override={"RR_TEST_CA":"/etc/ssl/certs/ca-certificates.crt"})
        start=time.monotonic();run("--asset","11","3",code=3);assert time.monotonic()-start<15
        assert all(host in ("api.github.com","release-assets.githubusercontent.com") for host,path in requests)
        print("RR-11 real TLS native stream, fixed redirect, size/header/time limits and untrusted CA refusal PASS")
    finally:srv.shutdown();srv.server_close()
