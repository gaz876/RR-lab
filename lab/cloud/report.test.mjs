import assert from 'node:assert/strict';
import {summarize,windowFor,SELECT} from './report.mjs';
const end=30000000;
const x={v:3,telemetry:{v:1,uptime_s:123,mem_total_kib:524288,mem_available_kib:200000,load1_milli:250},inventory:null,services:null,network:{v:1,wan:'up',wan6:'unknown',tailscale_backend:'running',dns_listener:'udp_only',proxy_listener:'unknown',dns:'not_tested',internet:'not_tested',tailnet_peer:'not_tested',client_vpn:'not_tested'}};
const row=(minute,patch={})=>({minute,payload:JSON.stringify({...x,...patch})});
const rows=[row(end-60),row(end-59,{network:{...x.network,wan:'down'},telemetry:{...x.telemetry,uptime_s:1,mem_available_kib:100000,load1_milli:2000}}),row(end-1)];
let r=summarize(rows,end,'hour');
assert.equal(r.samples,3);assert.equal(r.missing_slots,57);assert.equal(r.longest_missing_run,57);assert.equal(r.coverage_pct,5);
assert.equal(r.states.wan.up,2);assert.equal(r.states.wan.down,1);assert.equal(r.consecutive_state_changes.wan,1);
assert.equal(r.uptime_decreases_consecutive,1);assert.equal(r.mem_available_min_kib,100000);assert.equal(r.load1_max_milli,2000);
assert.deepEqual(r.latest,x);assert.equal(r.latest_age_minutes,1);
for(const [span,n] of [['hour',60],['day',1440],['week',10080]]){
 const e=summarize([],end,span);assert.equal(e.missing_slots,n);assert.equal(e.longest_missing_run,n);assert.equal(e.latest,null);assert.equal(e.mem_available_mean_kib,null);
 assert.equal(windowFor(end,span).start,end-n);
}
for(const bad of [[row(end)],[row(end-61)],[rows[0],rows[0]],rows.slice().reverse(),[{minute:end-1,payload:'{"bad":1}'}],[{...rows[0],extra:'bad'}]]){
 assert.throws(()=>summarize(bad,end,'hour'));
}
assert.throws(()=>windowFor(end,'__proto__'));assert.throws(()=>windowFor(NaN,'hour'));
assert(SELECT.includes('minute>=? AND minute<? ORDER BY minute ASC LIMIT 10080'));
console.log('RR report: hour/day/week, gaps, observed transitions, latest and invalid data refusal PASS');

const active={...x.network,v:2,dns:'resolved',internet:'http_ok'};
const activeRows=[row(end-4,{network:active}),row(end-3,{network:{...active,dns:'timeout',internet:'dns_failure'}}),row(end-2),row(end-1,{network:active})];
const ar=summarize(activeRows,end,'hour');
assert.equal(ar.states.dns_a.resolved,2);
assert.equal(ar.states.dns_a.timeout,1);
assert.equal(ar.states.dns_a.not_tested,1);
assert.equal(ar.states.https.dns_failure,1);
assert.equal(ar.consecutive_state_changes.dns_a,1);
assert.equal(ar.consecutive_state_changes.https,1);
assert.equal(ar.latest.network.internet,'http_ok');
console.log('RR report preserves passive samples and counts only observed active transitions PASS');
