import assert from 'node:assert/strict';
import {timingSafeEqual} from 'node:crypto';
import {handler,valid,INSERT} from './receiver.mjs';
let minute=30000000,calls=0;
const rows=new Map();
const DB={prepare(sql){assert.equal(sql,INSERT);return {bind(slot,m,payload){return {async run(){
 calls++;let old=rows.get(slot);if(!old||old.minute<m){rows.set(slot,{minute:m,payload});return {success:true,meta:{changes:1}};}
 return {success:true,meta:{changes:0}};
}};}};}};
const env={RR_V3_ENABLED:'1',RR_V3_TOKEN:'a'.repeat(64),DB};
const app=handler((a,b)=>timingSafeEqual(a,b),()=>minute*60000);
const snapshot={v:3,telemetry:{v:1,uptime_s:123,mem_total_kib:524288,mem_available_kib:200000,load1_milli:250},inventory:null,services:null,network:null};
async function send(status,body=JSON.stringify(snapshot),options={},e=env){
 const req=new Request(options.url||'https://example.invalid/v3/telemetry',{method:options.method||'POST',headers:{authorization:'Bearer '+env.RR_V3_TOKEN,'content-type':'application/json',...options.headers},body:options.method==='GET'?undefined:body});
 const r=await app.fetch(req,e);assert.equal(r.status,status);assert.equal(r.headers.get('cache-control'),'no-store');assert.equal(await r.text(),'');
}
assert(valid(snapshot));
await send(503,undefined,{}, {...env,RR_V3_ENABLED:'0'});
await send(404,undefined,{url:'https://example.invalid/v3/telemetry?x=1'});
await send(404,undefined,{method:'GET'});
await send(401,undefined,{headers:{authorization:'Bearer bad'}});
await send(403,undefined,{headers:{authorization:'Bearer '+'b'.repeat(64)}});
await send(415,undefined,{headers:{'content-type':'text/plain'}});
await send(413,'x'.repeat(2049));
await send(400,'{');
await send(400,JSON.stringify({...snapshot,secret:'synthetic'}));
await send(400,JSON.stringify({...snapshot,telemetry:{...snapshot.telemetry,mem_available_kib:524289}}));
await send(400,JSON.stringify({...snapshot,network:{v:1,wan:'up',wan6:'unknown',tailscale_backend:'unknown',dns_listener:'udp_only',proxy_listener:'unknown',dns:'ok',internet:'not_tested',tailnet_peer:'not_tested',client_vpn:'not_tested'}}));
assert.equal(calls,0);
await send(200);assert.equal(rows.size,1);
await send(200,JSON.stringify({...snapshot,telemetry:{...snapshot.telemetry,uptime_s:124}}));
assert.equal(JSON.parse(rows.get(minute%10080).payload).telemetry.uptime_s,123);
minute+=10080;await send(200);assert.equal(rows.size,1);
minute-=10080;await send(200);assert.equal(rows.get(minute%10080).minute,minute+10080);
await send(503,undefined,{}, {...env,DB:{prepare(){throw Error('fixture');}}});
console.log('RR v3 receiver: consent, authentication, strict schema, bounded payload and minute ring PASS');

const active={...snapshot,network:{v:2,wan:'up',wan6:'unknown',tailscale_backend:'unknown',dns_listener:'udp_only',proxy_listener:'unknown',dns:'resolved',internet:'http_ok',tailnet_peer:'not_tested',client_vpn:'not_tested'}};
assert(valid(active));
minute+=20000;
await send(200,JSON.stringify(active));
assert.equal(JSON.parse(rows.get(minute%10080).payload).network.dns,'resolved');
for(const patch of [{v:1},{dns:'not_tested'},{internet:'ok'},{client_vpn:'working'},{raw:'SECRET_FIXTURE'}]){
 await send(400,JSON.stringify({...active,network:{...active.network,...patch}}));
}
console.log('RR receiver backward-compatible network v2 DNS/HTTPS observations PASS');
