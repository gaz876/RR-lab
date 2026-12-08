import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,readFileSync,symlinkSync,chmodSync,rmSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
function fixture(name,fn){
 const d=mkdtempSync(join(tmpdir(),'rr-vpn-fixture-'));
 try{
   writeFileSync(join(d,name),readFileSync(new URL('./'+name,import.meta.url),'utf8').replace('PATH=/usr/sbin:/usr/bin:/sbin:/bin','PATH='+d));
   for(const cmd of ['awk','timeout','mktemp','rm','wc']){
     const r=spawnSync('/bin/sh',['-c','command -v '+cmd],{encoding:'utf8'});
     assert.equal(r.status,0);symlinkSync(r.stdout.trim(),join(d,cmd));
   }
   function put(cmd,body){writeFileSync(join(d,cmd),'#!/bin/sh\n'+body+'\n');chmodSync(join(d,cmd),0o700);}
   function run(...args){return spawnSync('/bin/sh',[join(d,name),...args],{encoding:'utf8',timeout:8000});}
   fn({put,run});
 }finally{rmSync(d,{recursive:true,force:true});}
}
test('TSMP requires one explicit canonical CGNAT peer and a matching actual pong',()=>{
 fixture('peer.sh',({put,run})=>{
   const args=['--probe','100.64.1.2'];
   const mock=(line,rc=0)=>put('tailscale','[ "$*" = "ping --tsmp --until-direct=false --c=1 --timeout=2s 100.64.1.2" ] || exit 99\nprintf \'%s\\n\' '+JSON.stringify(line)+'\nexit '+rc);
   function check(value){const r=run(...args);assert.equal(r.status,0,r.stderr);assert.deepEqual(JSON.parse(r.stdout),{v:1,tailnet_peer:value});assert.ok(!r.stdout.includes('100.64')&&!r.stdout.includes('SECRET_FIXTURE'));}
   mock('pong from SECRET_FIXTURE (100.64.1.2) via TSMP in 12ms');check('reachable');
   mock('100.64.1.2 is local Tailscale IP');check('unknown');
   mock('pong from SECRET_FIXTURE (100.64.1.3) via TSMP in 12ms');check('unknown');
   mock('pong from SECRET_FIXTURE (100.64.1.2) via DERP(x) in 12ms');check('unknown');
   mock('pong from SECRET_FIXTURE (100.64.1.2) via TSMP in 12ms',1);check('unknown');
   put('tailscale','printf \'%s\\n\' \'ping "100.64.1.2" timed out\'\nexit 1');check('no_reply');
   put('tailscale','exit 1');check('unknown');
   for(const ip of ['--help','example.com','100.63.1.2','100.128.1.2','100.64.256.2','100.064.1.2','100.64.1','100.64.1.2.3','1.1.1.1'])assert.equal(run('--probe',ip).status,2,ip);
   assert.equal(run().status,2);
 });
});
test('listener candidate matches fixed local addresses and protocols, never remote endpoints',()=>{
 fixture('listeners.sh',({put,run})=>{
   const header='Proto Recv-Q Send-Q Local Address Foreign Address State';
   const sample=rows=>put('netstat','[ "$*" = "-ln" ] || exit 99\nprintf \'%s\\n\' '+[header,...rows].map(x=>JSON.stringify(x)).join(' '));
   function check(dns,proxy){const r=run();assert.equal(r.status,0,r.stderr);assert.deepEqual(JSON.parse(r.stdout),{v:1,dns_listener:dns,proxy_listener:proxy});assert.ok(!r.stdout.includes('127.')&&!r.stdout.includes('SECRET_FIXTURE'));}
   sample(['tcp 0 0 127.0.0.42:53 0.0.0.0:* LISTEN','udp 0 0 127.0.0.42:53 0.0.0.0:*','tcp 0 0 127.0.0.1:1602 0.0.0.0:* LISTEN']);check('tcp_udp','tcp_only');
   sample(['tcp 0 0 127.0.0.1:1234 127.0.0.42:53 ESTABLISHED','tcp 0 0 127.0.0.1:16020 0.0.0.0:* LISTEN','udp 0 0 127.0.0.1:1602 SECRET_FIXTURE']);check('not_observed','udp_only');
   sample(['Active UNIX domain sockets','tcp 0 0 127.0.0.42:53 0.0.0.0:* LISTEN']);check('not_observed','not_observed');
   put('netstat','printf "%s\\n" "SECRET_FIXTURE"');check('unknown','unknown');
   put('netstat','exit 1');check('unknown','unknown');
 });
});
