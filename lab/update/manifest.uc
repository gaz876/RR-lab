// RR-11 strict target manifest selection. Only call after usign verification.
// The local arguments MUST come from a trusted independent caller; this parser
// does not prove device identity, installed version, time or persistent floor.
import { stdin } from 'fs';
const pkg='rr-diagnostics-v3',arch='aarch64_cortex-a53',target='mediatek/filogic',channel='rr-diagnostics-stable';
const fields=['schema','channel','package','version','sequence','issued','expires','firmware','openwrt','target','arch','manager','asset','size','sha256','commit'];
function full(s,pattern){
    if(type(s)!='string')return null;
    let m=match(s,pattern);
    return m!==null&&m[0]===s?m:null;
}
function decimal(s,lo,hi){
    if(!full(s,/^(0|[1-9][0-9]{0,15})$/))return null;
    let n=int(s);
    return type(n)=='int'&&n>=lo&&n<=hi?n:null;
}
function ver(s,apk){
    let m=full(s,apk?/^(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})-r(0|[1-9][0-9]{0,3})$/:/^(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})-(0|[1-9][0-9]{0,3})$/);
    return m===null?null:[int(m[1]),int(m[2]),int(m[3]),int(m[4])];
}
function newer(a,b){
    for(let i=0;i<4;i++){if(a[i]!=b[i])return a[i]>b[i];}
    return false;
}
if(length(ARGV)!=11)exit(2);
try{
    let fw=ARGV[0],ow=ARGV[1],manager=ARGV[4];
    let ext=fw==='3.12.4'&&ow==='24.10.8'&&manager==='opkg'?'ipk':
            fw==='4.6.4'&&ow==='25.12.6'&&manager==='apk'?'apk':null;
    if(ext===null||ARGV[2]!==target||ARGV[3]!==arch||ARGV[10]!=='trusted-clock')exit(3);
    let installed=ver(ARGV[5],manager==='apk'),floor=decimal(ARGV[6],0,2147483647),floorver=ver(ARGV[7],false),
        now=decimal(ARGV[8],1700000000,4102444800),release=decimal(ARGV[9],1,2147483647);
    if(installed===null||floor===null||floorver===null||now===null||release===null||release<=floor)exit(3);
    let raw=stdin.read(2049);
    if(type(raw)!='string'||length(raw)<1||length(raw)>2048)exit(3);
    let lines=split(raw,'\n'),m={};
    if(length(lines)!=length(fields)+1||lines[length(fields)]!==''||join('\n',lines)!==raw)exit(3);
    for(let i=0;i<length(fields);i++){
        let k=fields[i],prefix=k+'=',line=lines[i];
        if(substr(line,0,length(prefix))!==prefix)exit(3);
        let value=substr(line,length(prefix));
        if(!full(value,/^[A-Za-z0-9._\/-]+$/))exit(3);
        m[k]=value;
    }
    if(m.schema!=='1'||m.channel!==channel||m.package!==pkg||m.firmware!==fw||m.openwrt!==ow||
       m.target!==target||m.arch!==arch||m.manager!==manager)exit(3);
    let v=ver(m.version,false),seq=decimal(m.sequence,1,2147483647),
        issued=decimal(m.issued,1700000000,4102444800),expires=decimal(m.expires,1700000000,4102444800),
        size=decimal(m.size,1,2097152);
    if(v===null||!newer(v,installed)||!newer(v,floorver)||seq===null||seq!==release||
        issued===null||expires===null||expires<=issued||expires-issued>2592000||now<issued||now>=expires||size===null)exit(3);
    if(m.asset!==pkg+'-'+m.version+'-'+fw+'-'+arch+'.'+ext||
        !full(m.sha256,/^[a-f0-9]{64}$/)||!full(m.commit,/^[a-f0-9]{40}$/))exit(3);
    printf('%J\n',{asset:m.asset,sequence:seq,version:m.version,size:size,sha256:m.sha256});
}catch(e){exit(3);}
