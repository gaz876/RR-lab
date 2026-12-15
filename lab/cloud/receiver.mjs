// Inactive receiver candidate for the existing v3 HTTPS client.
const packages1=['apk-tools','opkg','busybox','curl','procd','podkop','luci-app-podkop','sing-box','tailscale','dnsmasq','dnsmasq-full','firewall4'];
const packages2=[...packages1,...['apk-mbedtls','zeroblock','zapret2','sing-box-rr','xray-core','tailscale-lite']];
const services1=['podkop','sing-box','tailscale','dnsmasq'];
const services2=[...services1,...['zeroblock','zapret2','xray']];
const serviceStates=['unknown','not_registered','no_instances','running','stopped','partial'];
const listeners=['unknown','not_observed','tcp_only','udp_only','tcp_udp'];
const wan=['unknown','up','down','pending','unavailable','not_visible','denied','invalid_reply','timed_out','object_visible'];
const tail=['unknown','running','starting','needs_login','needs_approval','stopped','no_state'];
const exact=(o,k)=>o!==null&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).length===k.length&&k.every(x=>Object.hasOwn(o,x));
const integer=(n,min,max)=>Number.isSafeInteger(n)&&n>=min&&n<=max;
function metrics(x){
 return exact(x,['v','uptime_s','mem_total_kib','mem_available_kib','load1_milli'])&&x.v===1&&
 integer(x.uptime_s,0,4294967295)&&integer(x.mem_total_kib,1,16777216)&&integer(x.mem_available_kib,0,x.mem_total_kib)&&integer(x.load1_milli,0,1000000);
}
function inventory(x){
 if(!exact(x,['v','manager','packages'])||(x.v!==1&&x.v!==2)||!['apk','opkg','unknown','ambiguous'].includes(x.manager))return false;
 const packages=x.v===1?packages1:packages2;
 if(!exact(x.packages,packages))return false;
 const known=['apk','opkg'].includes(x.manager);
 return packages.every(n=>{
  const p=x.packages[n];
  if(exact(p,['state'])&&p.state==='unknown')return true;
  if(!known)return false;
  if(exact(p,['state'])&&(p.state==='absent'||(x.v===2&&p.state==='installed')))return true;
  return exact(p,['state','version'])&&p.state==='installed'&&typeof p.version==='string'&&p.version.length<=(x.v===2?18:48)&&/^[0-9][0-9A-Za-z.+~_-]*$/.test(p.version)&&!/[\r\n]/.test(p.version);
 });
}
function service(x){
 if(x?.v===3)return exact(x,['v','services','observed'])&&integer(x.observed,0,31)&&
  exact(x.services,services2)&&services2.every(n=>x.services[n]==='unknown');
 if(!exact(x,['v','services'])||(x.v!==1&&x.v!==2))return false;
 const services=x.v===1?services1:services2;
 const states=x.v===1?serviceStates:[...serviceStates,'denied','invalid_reply'];
 return exact(x.services,services)&&services.every(n=>states.includes(x.services[n]));
}
function network(x){
 return exact(x,['v','wan','wan6','tailscale_backend','dns_listener','proxy_listener','dns','internet','tailnet_peer','client_vpn'])&&
 (x.v===1||x.v===2)&&wan.includes(x.wan)&&wan.includes(x.wan6)&&tail.includes(x.tailscale_backend)&&listeners.includes(x.dns_listener)&&listeners.includes(x.proxy_listener)&&
 ((x.v===1&&x.dns==='not_tested'&&x.internet==='not_tested')||(x.v===2&&['unknown','resolved','nxdomain','timeout','server_failure','refused','no_address'].includes(x.dns)&&['unknown','http_ok','http_response','dns_failure','connect_failure','timeout','tls_failure'].includes(x.internet)))&&['tailnet_peer','client_vpn'].every(n=>x[n]==='not_tested');
}
export function valid(x){
 return exact(x,['v','telemetry','inventory','services','network'])&&x.v===3&&metrics(x.telemetry)&&
 (x.inventory===null||inventory(x.inventory))&&(x.services===null||service(x.services))&&(x.network===null||network(x.network));
}
const encoder=new TextEncoder();
const cap=2048;
async function boundedBody(req){
 const len=req.headers.get('content-length');
 if(len!==null&&(!/^[0-9]{1,4}$/.test(len)||Number(len)>cap))return null;
 if(!req.body)return null;
 const buf=new Uint8Array(cap);
 let n=0;
 const r=req.body.getReader();
 try{
  for(;;){
   const {done,value}=await r.read();
   if(done)break;
   if(value.byteLength>cap-n){await r.cancel();return null;}
   buf.set(value,n);n+=value.byteLength;
  }
  if(n===0||(len!==null&&Number(len)!==n))return null;
  return new TextDecoder('utf-8',{fatal:true}).decode(buf.subarray(0,n));
 }finally{r.releaseLock();}
}
const reply=(status)=>new Response(null,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
const hex64=s=>typeof s==='string'&&s.length===64&&/^[a-f0-9]{64}$/.test(s)&&s!=='0'.repeat(64);
// Single device, bounded ring. Server clock, one accepted snapshot per minute.
// An older or same-minute request never overwrites a newer slot.
// Only validated projected JSON is persisted, not headers/IP/credentials.
export const INSERT="INSERT INTO rr_v3_minute_ring(slot,minute,payload) VALUES(?,?,?) ON CONFLICT(slot) DO UPDATE SET minute=excluded.minute,payload=excluded.payload WHERE excluded.minute>rr_v3_minute_ring.minute";
export function handler(compare=(a,b)=>crypto.subtle.timingSafeEqual(a,b),now=()=>Date.now()){
 return {async fetch(req,env){
  const u=new URL(req.url);
  if(u.pathname!=='/v3/telemetry'||u.search||req.method!=='POST')return reply(404);
  if(env.RR_V3_ENABLED!=='1'||!hex64(env.RR_V3_TOKEN)||!env.DB)return reply(503);
  const auth=req.headers.get('authorization')||'';
  if(auth.length!==71||!auth.startsWith('Bearer ')||!hex64(auth.slice(7)))return reply(401);
  try{if(!compare(encoder.encode(auth.slice(7)),encoder.encode(env.RR_V3_TOKEN)))return reply(403);}catch{return reply(503);}
  if(req.headers.get('content-type')!=='application/json'||req.headers.has('content-encoding'))return reply(415);
  let x;
  try{const raw=await boundedBody(req);if(raw===null)return reply(413);x=JSON.parse(raw);}catch{return reply(400);}
  if(!valid(x))return reply(400);
  const payload=JSON.stringify(x);
  if(encoder.encode(payload).byteLength>cap)return reply(413);
  const minute=Math.floor(now()/60000);
  if(!integer(minute,1,100000000))return reply(503);
  try{
   const result=await env.DB.prepare(INSERT).bind(minute%10080,minute,payload).run();
   if(result?.success!==true||!integer(result?.meta?.changes,0,1))return reply(503);
   // Already occupied minute is acknowledged but not stored again. Client
   // receives 200, compatible with r4; no long cooldown for harmless duplicates.
   return reply(200);
  }catch{return reply(503);}
 }};
}
export default handler();
