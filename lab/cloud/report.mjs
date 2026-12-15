// Read-only report model for trusted D1 query results, no external requests.
import {valid} from './receiver.mjs';
export const SELECT="SELECT minute,payload FROM rr_v3_minute_ring WHERE minute>=? AND minute<? ORDER BY minute ASC LIMIT 10080";
const exact=(x,k)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===k.length&&k.every(n=>Object.hasOwn(x,n));
const int=(x,l,h)=>Number.isSafeInteger(x)&&x>=l&&x<=h;
const spans={hour:60,day:1440,week:10080};
const vendorServices=['zeroblock','zapret2','xray'];
const vendorPackages={'apk_mbedtls':'apk-mbedtls',zeroblock_pkg:'zeroblock',zapret2_pkg:'zapret2',sing_box_rr:'sing-box-rr',xray_core:'xray-core',tailscale_lite:'tailscale-lite'};
const processNames=['dnsmasq','nfqws2','sing_box','tailscaled','xray'];
const processDimensions=processNames.map(n=>'proc_'+n);
const dimensions=['wan','wan6','podkop','sing_box','dnsmasq','tailscale','dns_listener','proxy_listener','dns_a','https',...vendorServices,...Object.keys(vendorPackages),...processDimensions];
const unknownStates=['unknown','not_tested','not_visible','denied','invalid_reply','timed_out','object_visible'];
const allowedSpan=x=>typeof x==='string'&&Object.hasOwn(spans,x);
export function windowFor(end,span){
 if(!allowedSpan(span)||!int(end,10081,100000000))throw Error('invalid_window');
 return {start:end-spans[span],end,expected:spans[span]};
}
function observations(x){
 const s=x.services?.services,n=x.network,p=x.inventory?.packages;
 const vendor=Object.fromEntries(vendorServices.map(k=>[k,s?.[k]??'unknown']));
 for(const [bit,key] of processDimensions.entries())
  vendor[key]=x.services?.v===3&&(x.services.observed&(1<<bit))?'observed':'unknown';
 for(const [k,name] of Object.entries(vendorPackages))vendor[k]=p?.[name]?.state??'unknown';
 return {...vendor,wan:n?.wan??'unknown',wan6:n?.wan6??'unknown',podkop:s?.podkop??'unknown',sing_box:s?.['sing-box']??'unknown',dnsmasq:s?.dnsmasq??'unknown',tailscale:n?.tailscale_backend??'unknown',dns_listener:n?.dns_listener??'unknown',proxy_listener:n?.proxy_listener??'unknown',dns_a:n?.dns??'not_tested',https:n?.internet??'not_tested'};
}
export function summarize(rows,end,span){
 const w=windowFor(end,span);
 if(!Array.isArray(rows)||rows.length>w.expected)throw Error('invalid_rows');
 const counts=Object.fromEntries(dimensions.map(k=>[k,Object.create(null)]));
 const transitions=Object.fromEntries(dimensions.map(k=>[k,0]));
 let last=null,first=null,prior=null,uptimeDecreases=0;
 let minMem=null,maxLoad=null,missingRun=0,longestGap=0,memSum=0;
 for(const row of rows){
  if(!exact(row,['minute','payload'])||!int(row.minute,w.start,w.end-1)||typeof row.payload!=='string'||new TextEncoder().encode(row.payload).byteLength>2048||(last!==null&&row.minute<=last))throw Error('invalid_row');
  let x=JSON.parse(row.payload);
  if(!valid(x))throw Error('invalid_snapshot');
  const current=observations(x),t=x.telemetry;
  if(first===null)first=row.minute;
  missingRun=row.minute-(last===null?w.start-1:last)-1;
  longestGap=Math.max(longestGap,missingRun);
  for(const k of dimensions){
   const state=current[k];counts[k][state]=(counts[k][state]??0)+1;
   if(last!==null&&row.minute===last+1&&!unknownStates.includes(prior.states[k])&&!unknownStates.includes(state)&&state!==prior.states[k])transitions[k]++;
  }
  if(last!==null&&row.minute===last+1&&t.uptime_s<prior.uptime)uptimeDecreases++;
  minMem=minMem===null?t.mem_available_kib:Math.min(minMem,t.mem_available_kib);
  maxLoad=maxLoad===null?t.load1_milli:Math.max(maxLoad,t.load1_milli);
  memSum+=t.mem_available_kib;
  last=row.minute;prior={states:current,uptime:t.uptime_s,snapshot:x};
 }
 longestGap=Math.max(longestGap,w.end-1-(last===null?w.start-1:last));
 return {v:1,span,window:{start_minute:w.start,end_minute_exclusive:w.end,expected_slots:w.expected},
  samples:rows.length,missing_slots:w.expected-rows.length,longest_missing_run:longestGap,
  coverage_pct:Math.round(rows.length*10000/w.expected)/100,
  first_received_minute:first,last_received_minute:last,
  latest_age_minutes:last===null?null:end-last,
  mem_available_min_kib:minMem,mem_available_mean_kib:rows.length?Math.round(memSum/rows.length):null,
  load1_max_milli:maxLoad,uptime_decreases_consecutive:uptimeDecreases,
  states:counts,consecutive_state_changes:transitions,
  latest:prior?.snapshot??null,
  limitations:['missing_slots_do_not_prove_outage','uptime_decrease_is_not_reboot_proof','router_probes_single_target_tailnet_client_vpn_not_tested','server_receipt_minutes_not_device_clock']};
}
