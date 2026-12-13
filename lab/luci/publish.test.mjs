import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,readFileSync,mkdirSync,chmodSync,symlinkSync,unlinkSync,linkSync,rmSync,statSync,readdirSync,copyFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
const base=new URL('./',import.meta.url);
const snapshot={v:3,telemetry:{v:1,uptime_s:123,mem_total_kib:524288,mem_available_kib:250000,load1_milli:250},inventory:null,services:null,network:{v:1,wan:'up',wan6:'unknown',tailscale_backend:'running',dns_listener:'tcp_udp',proxy_listener:'tcp_only',dns:'not_tested',internet:'not_tested',tailnet_peer:'not_tested',client_vpn:'not_tested'}};
test('atomic cache publication accepts only bounded valid passive and active v3 and preserves previous snapshot on failure',()=>{
 const d=mkdtempSync(join(tmpdir(),'rr-publish-'));
 try{
   const dir=join(d,'cache'),bin=join(d,'bin');mkdirSync(dir,{mode:0o700});mkdirSync(bin);
   symlinkSync(process.env.RR_UCODE,join(bin,'ucode'));
   const script=join(d,'publish.sh'),dst=join(dir,'snapshot.json');
   writeFileSync(script,readFileSync(new URL('publish.sh',base),'utf8').replace('PATH=/usr/sbin:/usr/bin:/sbin:/bin','PATH='+bin+':/usr/sbin:/usr/bin:/sbin:/bin').replace('owner=0','owner='+process.getuid()).replace('dir=/tmp/rr-diagnostics-view','dir='+dir)
     .replace(/^\[ ! -L \/tmp \].*$/m,
              `[ ! -L "${d}" ] && [ "$(stat -c '%u:%a' "${d}")" = "${process.getuid()}:700" ] || exit 3`));
   copyFileSync(new URL('publish.uc',base),join(d,'publish.uc'));
   const run=(x,args=['--publish'])=>spawnSync('/bin/sh',[script,...args],{input:typeof x==='string'?x:JSON.stringify(x),encoding:'utf8',timeout:6000});
   assert.equal(run(snapshot,[]).status,2);assert.deepEqual(readdirSync(dir),[]);
   let r=run(snapshot);assert.equal(r.status,0,r.stderr);assert.deepEqual(JSON.parse(readFileSync(dst,'utf8')),snapshot);assert.equal(statSync(dst).mode&0o777,0o600);
   const previous=readFileSync(dst,'utf8'),inode=statSync(dst).ino;
   for(const bad of [{...snapshot,raw:'SECRET_FIXTURE'},{...snapshot,network:{...snapshot.network,dns:'resolved'}},'x'.repeat(2050),'{','']){
     r=run(bad);assert.equal(r.status,3,r.stderr);assert.equal(readFileSync(dst,'utf8'),previous);assert.equal(statSync(dst).ino,inode);assert.deepEqual(readdirSync(dir),['snapshot.json']);
   }
   const next={...snapshot,telemetry:{...snapshot.telemetry,uptime_s:124},
      network:{...snapshot.network,v:2,dns:'resolved',internet:'tls_failure'}};
   for(const network of [{...next.network,internet:'not_tested'},{...next.network,client_vpn:'up'},{...next.network,raw:'SECRET_FIXTURE'}]){
     assert.equal(run({...next,network}).status,3);assert.equal(readFileSync(dst,'utf8'),previous);
   }
   assert.equal(run(next).status,0);assert.notEqual(statSync(dst).ino,inode);assert.deepEqual(JSON.parse(readFileSync(dst,'utf8')),next);
   chmodSync(dir,0o755);assert.equal(run(snapshot).status,3);chmodSync(dir,0o700);
   chmodSync(dst,0o644);assert.equal(run(snapshot).status,3);chmodSync(dst,0o600);
   const outside=join(d,'outside');writeFileSync(outside,'UNCHANGED',{mode:0o600});
   unlinkSync(dst);symlinkSync(outside,dst);assert.equal(run(snapshot).status,3);assert.equal(readFileSync(outside,'utf8'),'UNCHANGED');
   unlinkSync(dst);linkSync(outside,dst);assert.equal(run(snapshot).status,3);assert.equal(readFileSync(outside,'utf8'),'UNCHANGED');
 }finally{rmSync(d,{recursive:true,force:true});}
});
