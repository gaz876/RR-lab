import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdtempSync,mkdirSync,readFileSync,readdirSync,rmSync,statSync,symlinkSync,unlinkSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import test from 'node:test';
import {fileURLToPath} from 'node:url';
import {archiveFromResponse,retrievalPlan} from './report-export.mjs';

const end=30000000,start=end-10080;
const passive={v:3,telemetry:{v:1,uptime_s:123,mem_total_kib:524288,mem_available_kib:200000,load1_milli:250},
 inventory:null,services:null,network:{v:1,wan:'up',wan6:'unknown',tailscale_backend:'running',dns_listener:'udp_only',
 proxy_listener:'unknown',dns:'not_tested',internet:'not_tested',tailnet_peer:'not_tested',client_vpn:'not_tested'}};
const active={...passive,network:{...passive.network,v:2,dns:'resolved',internet:'http_ok'}};
const reply=results=>({success:true,errors:[],result:[{success:true,results,meta:{secret_fixture:'not exported'}}]});
const header=(observed,minute=String(start),end_minute=String(end))=>({kind:0,minute,payload:null,observed,end_minute});
const row=(minute,payload=passive)=>({kind:1,minute,payload:JSON.stringify(payload),observed:null,end_minute:null});
const schema=readFileSync(new URL('./schema.sql',import.meta.url),'utf8');

function sqliteReply(input){
 const py=`
import json, sqlite3, sys
x=json.load(sys.stdin)
d=sqlite3.connect(':memory:')
d.row_factory=sqlite3.Row
d.executescript(x['schema'])
d.executemany('INSERT INTO rr_v3_minute_ring VALUES (? % 10080, ?, ?)',
  [(m,m,p) for m,p in x['rows']])
d.execute('PRAGMA query_only=ON')
q=x['plan']
results=[dict(r) for r in d.execute(q['sql'],q['params'])]
json.dump(results,sys.stdout)
`;
 const r=spawnSync('python3',['-c',py],{input:JSON.stringify({schema,plan:retrievalPlan(end),
  rows:input.map(([m,p])=>[m,JSON.stringify(p)])}),encoding:'utf8',maxBuffer:24*1024*1024,timeout:15000});
 assert.equal(r.status,0,r.stderr);
 return reply(JSON.parse(r.stdout));
}
test('real SQLite: fixed typed parameters, sparse ring, complete interval and nested report windows',()=>{
 const plan=retrievalPlan(end);
 assert.deepEqual(plan.params,[String(start),String(end)]);
 const incoming=sqliteReply([[start-2,passive],[start,passive],[end-1440,passive],[end-60,active],[end-1,active]]);
 const result=archiveFromResponse(incoming,end);
 assert.equal(result.kind,'rr-lab-aggregate-report');
 assert.equal(result.reports.week.first_received_minute,start);
 assert.equal(result.reports.week.samples,4);
 assert.equal(result.reports.day.samples,3);
 assert.equal(result.reports.hour.samples,2);
 assert.equal(result.reports.hour.missing_slots,58);
 assert.equal(result.reports.hour.states.dns_a.resolved,2);
 assert.deepEqual(archiveFromResponse(sqliteReply([[end,passive]]),end).reports.hour.states.dns_a,{__proto__:null});
 assert(!JSON.stringify(result).includes('secret_fixture')); assert(!JSON.stringify(result).includes('inventory'));
 assert(!Object.hasOwn(result.reports.week,'latest'));
});
test('true empty result, full 10080-row result, and repeatable output',()=>{
 const empty=archiveFromResponse(sqliteReply([]),end);
 assert.equal(empty.reports.week.samples,0);assert.equal(empty.reports.week.longest_missing_run,10080);
 const dense=sqliteReply(Array.from({length:10080},(_,i)=>[start+i,passive]));
 const result=archiveFromResponse(dense,end);
 assert.equal(result.reports.week.coverage_pct,100);assert.equal(result.reports.week.longest_missing_run,0);
 assert.equal(result.reports.day.samples,1440);assert.equal(result.reports.hour.samples,60);
 assert.deepEqual(archiveFromResponse(dense,end),result);
});
test('incomplete, failed, malformed, duplicate, stale and cross-window inputs refuse',()=>{
 const rows=[row(end-3),row(end-1,active)];
 for(const candidate of [reply([]),reply([header(2),rows[0]]),reply([header(3),...rows]),
  reply([header(2),...rows.reverse()]),reply([header(2),rows[0],rows[0]]),
  reply([header(1),row(end)]),reply([header(1),row(start-1)]),reply([header(1),row(start,{...passive,raw:'SECRET'})]),
  reply([header(1),{...row(end-1),extra:1}]),reply([header(0,start,end-1)]),
  {...reply([header(0)]),success:false},{...reply([header(0)]),errors:[{message:'SECRET'}]},
  {success:true,errors:[],result:[{success:false,results:[header(0)]}]}]){
   assert.throws(()=>archiveFromResponse(candidate,end));
 }
 for(const bad of [0,end+1.5,NaN,100000001,'30000000'])assert.throws(()=>retrievalPlan(bad));
});
test('CLI changes no existing files and exports only strict data into a private destination',()=>{
 const program=fileURLToPath(new URL('./report-export-cli.mjs',import.meta.url));
 const tmp=mkdtempSync(join(tmpdir(),'rr-report-test-'));
 const dir=join(tmp,'private'),shared=join(tmp,'shared'),outside=join(tmp,'outside');
 const name='rr-aggregate-'+end+'.json',target=join(dir,name);
 mkdirSync(dir,0o700);mkdirSync(shared,0o755);
 const run=(args,input)=>spawnSync(process.execPath,[program,...args],{encoding:'utf8',input,timeout:8000});
 const prep=(x=reply([header(1),row(end-1,active)]),d=dir)=>run(['prepare',String(end),d],JSON.stringify(x));
 try{
  assert.deepEqual(JSON.parse(run(['plan',String(end)]).stdout),retrievalPlan(end));
  assert.equal(prep(reply([header(1)])).status,1);assert.deepEqual(readdirSync(dir),[]);
  assert.equal(prep(undefined,shared).status,1);assert.deepEqual(readdirSync(shared),[]);
  const r=prep();assert.equal(r.status,0,r.stderr);assert.deepEqual(readdirSync(dir),[name]);
  assert.equal(statSync(target).mode&0o777,0o600);
  const bytes=readFileSync(target),digest=createHash('sha256').update(bytes).digest('hex');
  assert.equal(r.stdout,digest+'  '+name+'\n');
  assert.equal(JSON.parse(bytes).reports.hour.states.https.http_ok,1);
  // Rehearse a ZIP artifact restore without uploading any report to GitHub.
  // Read only the one expected member; compare to the digest from the CLI.
  const zip=join(tmp,'synthetic.zip');
  const restore=()=>{
   const p=spawnSync('python3',['-c',
    'import sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); assert z.namelist()==[sys.argv[2]]; sys.stdout.buffer.write(z.read(sys.argv[2]))',
    zip,name],{timeout:8000});
   assert.equal(p.status,0,p.stderr?.toString());
   return p.stdout;
  };
  const archive=(payload)=> {
   const p=spawnSync('python3',['-c',
    'import sys,zipfile; z=zipfile.ZipFile(sys.argv[1],"w",zipfile.ZIP_DEFLATED); z.writestr(sys.argv[2],sys.stdin.buffer.read()); z.close()',
    zip,name],{input:payload,timeout:8000});
   assert.equal(p.status,0,p.stderr?.toString());
  };
  archive(bytes);
  assert.deepEqual(restore(),bytes);
  assert.equal(createHash('sha256').update(restore()).digest('hex'),r.stdout.split('  ')[0]);
  archive(Buffer.concat([bytes,Buffer.from(' ')]));
  assert.notEqual(createHash('sha256').update(restore()).digest('hex'),r.stdout.split('  ')[0]);

  assert.equal(prep().status,1);assert.deepEqual(readFileSync(target),bytes);
  unlinkSync(target);writeFileSync(outside,'UNCHANGED');symlinkSync(outside,target);
  assert.equal(prep().status,1);assert.equal(readFileSync(outside,'utf8'),'UNCHANGED');
  const malformed=run(['prepare',String(end),dir],'{SECRET');
  assert.equal(malformed.status,1);assert.equal(malformed.stdout,'');assert(!malformed.stderr.includes('SECRET'));
 }finally{rmSync(tmp,{recursive:true,force:true});}
});
