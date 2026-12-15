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
test('r7 object visibility: closed read-only calls, positive/negative statuses and invalid payload',()=>{
 const d=mkdtempSync(join(tmpdir(),'rr7-network-'));
 try{
   const script=readFileSync(new URL('./collect.sh',import.meta.url),'utf8').replace('PATH=/usr/sbin:/usr/bin:/sbin:/bin','PATH='+d);
   writeFileSync(join(d,'collect.sh'),script);
   for(const cmd of ['mktemp','rm','wc','timeout','cat']){
     const r=spawnSync('/bin/sh',['-c','command -v '+cmd],{encoding:'utf8'});
     assert.equal(r.status,0);symlinkSync(r.stdout.trim(),join(d,cmd));
   }
   const ubus=join(d,'ubus');
   for(const [rc,reply,want] of [[0,'network.interface.wan','object_visible'],[0,'','not_visible'],
          [0,'SECRET_FIXTURE','invalid_reply'],[4,'','not_visible'],[252,'','not_visible'],
          [6,'','denied'],[250,'','denied'],[7,'','timed_out'],[249,'','timed_out'],[124,'','timed_out'],[153,'','unknown']]){
     writeFileSync(ubus,`#!/bin/sh
[ "$#" -eq 5 ] && [ "$1 $2 $3 $4" = "-S -t 2 list" ] || exit 99
case "$5" in network.interface.wan6) exit 4 ;; network.interface.wan) ;; *) exit 99 ;; esac
${reply?`printf '%s\\n' '${reply}'`:':'}
exit ${rc}
`,{mode:0o700});
     const r=spawnSync('/bin/sh',[join(d,'collect.sh')],{encoding:'utf8',timeout:7000});
     assert.equal(r.status,0,r.stderr);
     const x=JSON.parse(r.stdout);
     assert.equal(x.wan,want);assert.equal(x.wan6,'not_visible');
     assert.equal(x.tailscale_backend,'unknown');
     assert.ok(validateNetwork(x));assert.ok(!r.stdout.includes('SECRET_FIXTURE'));
   }
 }finally{rmSync(d,{recursive:true,force:true});}
});
