// Lab only: strict local allowlist before any network transport.
import { readfile } from 'fs';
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
function load(path,check,limit) {
    try {
        let raw=readfile(path,limit+1);
        if(type(raw)!='string'||length(raw)>limit) return null;
        let x=json(raw);
        return check(x)?x:null;
    } catch(e) {return null;}
}
if(length(ARGV)!=3) exit(2);
let t=load(ARGV[0],metric,1024);
if(t===null) exit(3);
let i=load(ARGV[1],inventory,2048);
let s=load(ARGV[2],service,1024);
let result=sprintf('%J',{v:2,telemetry:t,inventory:i,services:s});
if(length(result)>2048) exit(3);
printf('%s\n',result);
