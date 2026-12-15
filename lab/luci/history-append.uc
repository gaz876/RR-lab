// Bounded stdin validator for trusted local publisher. No filesystem writes.
import { stdin, lstat, readfile } from 'fs';
const packages1=['apk-tools','opkg','busybox','curl','procd','podkop','luci-app-podkop','sing-box','tailscale','dnsmasq','dnsmasq-full','firewall4'];
const packages2=['apk-tools','opkg','busybox','curl','procd','podkop','luci-app-podkop','sing-box','tailscale','dnsmasq','dnsmasq-full','firewall4','apk-mbedtls','zeroblock','zapret2','sing-box-rr','xray-core','tailscale-lite'];
const services1=['podkop','sing-box','tailscale','dnsmasq'];
const services2=['podkop','sing-box','tailscale','dnsmasq','zeroblock','zapret2','xray'];
function exact(o,k) {
    if(type(o)!='object'||length(keys(o))!=length(k)) return false;
    for(let n in k) if(!exists(o,n)) return false;
    return true;
}
function bounded(x,lo,hi) {return type(x)=='int'&&x>=lo&&x<=hi;}
function metric(x) {
    return exact(x,['v','uptime_s','mem_total_kib','mem_available_kib','load1_milli'])&&x.v===1&&
        bounded(x.uptime_s,0,4294967295)&&bounded(x.mem_total_kib,1,16777216)&&
        bounded(x.mem_available_kib,0,x.mem_total_kib)&&bounded(x.load1_milli,0,1000000);
}
function inventory(x) {
    if(!exact(x,['v','manager','packages'])||(x.v!==1&&x.v!==2)||
        index(['apk','opkg','unknown','ambiguous'],x.manager)<0) return false;
    const packages=x.v===1?packages1:packages2;
    if(!exact(x.packages,packages))return false;
    let known=x.manager=='apk'||x.manager=='opkg';
    for(let n in packages) {
        let p=x.packages[n];
        if(exact(p,['state'])&&p.state==='unknown') continue;
        if(!known) return false;
        if(exact(p,['state'])&&(p.state==='absent'||(x.v===2&&p.state==='installed'))) continue;
        if(!exact(p,['state','version'])||p.state!=='installed'||type(p.version)!='string'||
            length(p.version)<1||length(p.version)>(x.v===2?18:48)||!match(p.version,/^[0-9]/)||
            match(p.version,/[^0-9A-Za-z.+~_-]/)) return false;
    }
    return true;
}
function service(x) {
    if(type(x)==='object'&&x.v===3) {
        if(!exact(x,['v','services','observed'])||!bounded(x.observed,0,31)||
           !exact(x.services,services2))return false;
        for(let n in services2)if(x.services[n]!=='unknown')return false;
        return true;
    }
    if(!exact(x,['v','services'])||(x.v!==1&&x.v!==2)) return false;
    const services=x.v===1?services1:services2;
    const states=['unknown','not_registered','no_instances','running','stopped','partial'];
    if(x.v===2){push(states,'denied'); push(states,'invalid_reply');}
    if(!exact(x.services,services)) return false;
    for(let n in services) {
        if(index(states,x.services[n])<0) return false;
    }
    return true;
}

function network(x){
    return exact(x,['v','wan','wan6','tailscale_backend','dns_listener','proxy_listener','dns','internet','tailnet_peer','client_vpn'])&&
      index(['unknown','up','down','pending','unavailable','not_visible','denied','invalid_reply','timed_out','object_visible'],x.wan)>=0&&
      index(['unknown','up','down','pending','unavailable','not_visible','denied','invalid_reply','timed_out','object_visible'],x.wan6)>=0&&
      index(['unknown','running','starting','needs_login','needs_approval','stopped','no_state'],x.tailscale_backend)>=0&&
      index(['unknown','not_observed','tcp_only','udp_only','tcp_udp'],x.dns_listener)>=0&&
      index(['unknown','not_observed','tcp_only','udp_only','tcp_udp'],x.proxy_listener)>=0&&
      ((x.v===1&&x.dns==='not_tested'&&x.internet==='not_tested')||
       (x.v===2&&index(['unknown','resolved','nxdomain','timeout','server_failure','refused','no_address'],x.dns)>=0&&
        index(['unknown','http_ok','http_response','dns_failure','connect_failure','timeout','tls_failure'],x.internet)>=0))&&x.tailnet_peer==='not_tested'&&x.client_vpn==='not_tested';
}
function valid(x){
    return exact(x,['v','telemetry','inventory','services','network'])&&x.v===3&&
      metric(x.telemetry)&&(x.inventory===null||inventory(x.inventory))&&
      (x.services===null||service(x.services))&&(x.network===null||network(x.network));
}

// Trusted root-only bounded history writer, stdout only. No raw logs or network.
const path='/tmp/rr-diagnostics-view/history.json';
const CAP=60,LIMIT=132000;
function entry(x){
    return exact(x,['observed_wall_s','snapshot'])&&bounded(x.observed_wall_s,0,4102444800)&&valid(x.snapshot);
}
if(length(ARGV)!=0)exit(2);
try{
    let rows=[];
    let s=lstat(path);
    if(s!==null){
        if(s.type!=='file'||s.uid!==0||s.mode!==384||s.nlink!==1||!bounded(s.size,1,LIMIT))exit(3);
        let raw=readfile(path,LIMIT+1);
        if(type(raw)!='string'||length(raw)!==s.size)exit(3);
        let doc=json(raw);
        if(!exact(doc,['v','samples'])||doc.v!==1||type(doc.samples)!='array'||length(doc.samples)>CAP)exit(3);
        rows=doc.samples;
        for(let r in rows)if(!entry(r))exit(3);
    }
    let raw=stdin.read(2050);
    if(type(raw)!='string'||length(raw)<1||length(raw)>2049)exit(3);
    let sample={observed_wall_s:time(),snapshot:json(raw)};
    if(!entry(sample))exit(3);
    let next=[];
    for(let i=length(rows)>=CAP?1:0;i<length(rows);i++)push(next,rows[i]);
    push(next,sample);
    let out=sprintf('%J',{v:1,samples:next});
    if(length(out)+1>LIMIT)exit(3);
    printf('%s\n',out);
}catch(e){exit(3);}
