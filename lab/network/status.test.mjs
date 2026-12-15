import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,readFileSync,copyFileSync,symlinkSync,chmodSync,rmSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {validateNetwork} from './contract.mjs';
const ucode=process.env.RR_UCODE;
assert.ok(ucode);
const parser=new URL('./status.uc',import.meta.url);
test('real pinned ucode parses only typed WAN and backend states',()=>{
 const d=mkdtempSync(join(tmpdir(),'rr-network-parser-'));
 try{
   function parse(kind,raw){
     const path=join(d,'input');
     writeFileSync(path,raw);
     const r=spawnSync(ucode,[parser.pathname,kind,path],{encoding:'utf8',timeout:3000});
     assert.equal(r.status,0,r.stderr);
     return r.stdout.trim();
   }
   for(const [up,pending,available,result] of [
      [true,false,true,'up'],[false,true,true,'pending'],[false,false,true,'down'],
      [false,false,false,'unavailable'],[true,true,true,'invalid_reply'],[true,false,false,'invalid_reply'],
      [1,false,true,'invalid_reply'],[false,false,null,'invalid_reply']
   ])assert.equal(parse('wan',JSON.stringify({up,pending,available,'ipv4-address':[{address:'SECRET_FIXTURE'}]})),result);
   for(const [value,result] of [['Running','running'],['Starting','starting'],['NeedsLogin','needs_login'],['NeedsMachineAuth','needs_approval'],['Stopped','stopped'],['NoState','no_state'],['future','unknown'],[true,'unknown']])
     assert.equal(parse('tailscale',JSON.stringify({BackendState:value,Self:{HostName:'SECRET_FIXTURE'}})),result);
   for(const raw of ['{','[]','{}','null',' '.repeat(65537)])assert.equal(parse('wan',raw),'invalid_reply');
   assert.equal(parse('invalid','{}'),'unknown');
 }finally{rmSync(d,{recursive:true,force:true});}
});
test('shell collector permits fixed read-only calls, discards private data and errors',()=>{
 const d=mkdtempSync(join(tmpdir(),'rr-network-fixture-'));
 try{
   const script=readFileSync(new URL('./collect.sh',import.meta.url),'utf8').replace('PATH=/usr/sbin:/usr/bin:/sbin:/bin','PATH='+d);
   writeFileSync(join(d,'collect.sh'),script);
   copyFileSync(parser,join(d,'status.uc'));
   for(const cmd of ['dirname','mktemp','rm','wc','timeout']){
     const r=spawnSync('/bin/sh',['-c','command -v '+cmd],{encoding:'utf8'});
     assert.equal(r.status,0);symlinkSync(r.stdout.trim(),join(d,cmd));
   }
   symlinkSync(ucode,join(d,'ucode'));
   const ubus=join(d,'ubus'),ts=join(d,'tailscale');
   writeFileSync(ubus,[
     '#!/bin/sh','[ "$#" -eq 5 ] && [ "$1 $2 $3 $5" = "-t 2 call status" ] || exit 98',
     'case "$4" in',
     'network.interface.wan) printf \'%s\\n\' \'{"up":true,"pending":false,"available":true,"dns-server":["SECRET_FIXTURE"],"data":{"password":"SECRET_FIXTURE"}}\' ;;',
     'network.interface.wan6) printf \'%s\\n\' \'{"up":true,"pending":false,"available":true}\' ; exit 4 ;;',
     '*) exit 99;;','esac'
   ].join('\n')+'\n');
   writeFileSync(ts,[
     '#!/bin/sh','[ "$#" -eq 3 ] && [ "$*" = "status --json --peers=false" ] || exit 99',
     'printf \'%s\\n\' \'{"BackendState":"Running","Self":{"HostName":"SECRET_FIXTURE"},"User":{"x":"SECRET_FIXTURE"}}\''
   ].join('\n')+'\n');
   chmodSync(ubus,0o700);chmodSync(ts,0o700);
   const run=()=>spawnSync('/bin/sh',[join(d,'collect.sh')],{encoding:'utf8',timeout:18000});
   let r=run();assert.equal(r.status,0,r.stderr);
   const expected={v:1,wan:'up',wan6:'not_visible',tailscale_backend:'running',dns:'not_tested',internet:'not_tested',tailnet_peer:'not_tested',client_vpn:'not_tested'};
   assert.deepEqual(JSON.parse(r.stdout),expected);assert.ok(validateNetwork(JSON.parse(r.stdout)));
   assert.ok(!r.stdout.includes('SECRET_FIXTURE'));
   writeFileSync(ts,'#!/bin/sh\nprintf "%s\\n" \'{"BackendState":"Running"}\'\nexit 1\n');
   r=run();assert.equal(r.status,0,r.stderr);assert.deepEqual(JSON.parse(r.stdout),{...expected,tailscale_backend:'unknown'});
   writeFileSync(ubus,'#!/bin/sh\nexit 6\n');
   r=run();assert.equal(r.status,0,r.stderr);
   assert.deepEqual(JSON.parse(r.stdout),{...expected,wan:'denied',wan6:'denied',tailscale_backend:'unknown'});
   for(const bad of [{...expected,raw:'SECRET_FIXTURE'},{...expected,dns:'ok'},{...expected,client_vpn:'vpn'},{...expected,wan:true}])assert.equal(validateNetwork(bad),false);
 }finally{rmSync(d,{recursive:true,force:true});}
});
