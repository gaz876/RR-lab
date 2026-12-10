// Advisory GitHub metadata only. Authorization remains signed manifest + floor.
import { stdin } from 'fs';
function number(x,lo,hi){return type(x)=='int'&&x>=lo&&x<=hi;}
function full(s,r){if(type(s)!='string')return null;let m=match(s,r);return m!==null&&m[0]===s?m:null;}
function exact(x,k){if(type(x)!='object'||length(keys(x))!=length(k))return false;for(let n in k)if(!exists(x,n))return false;return true;}
const fw=ARGV[1];
if(length(ARGV)<2||index(['3.12.4','4.6.4'],fw)<0)exit(2);
try{
    if(ARGV[0]==='--plan'&&length(ARGV)===3){
        if(!full(ARGV[2],/^(0|[1-9][0-9]{0,9})$/))exit(3);
        let floor=int(ARGV[2]);if(!number(floor,0,2147483647))exit(3);
        let raw=stdin.read(65537);
        if(type(raw)!='string'||length(raw)<1||length(raw)>65536)exit(3);
        let r=json(raw);
        if(type(r)!='object'||r.draft!==false||r.prerelease!==false||r.immutable!==true||!number(r.id,1,9007199254740991))exit(3);
        let t=full(r.tag_name,/^rr-diagnostics-stable-([1-9][0-9]{0,9})$/);
        if(t===null)exit(3);
        let seq=int(t[1]);if(!number(seq,1,2147483647)||seq<=floor)exit(3);
        if(type(r.assets)!='array'||length(r.assets)!==6)exit(3);
        let ids=[],names=[],rows={};
        for(let a in r.assets){
            if(type(a)!='object'||!number(a.id,1,9007199254740991)||!number(a.size,1,2097152)||
                a.state!=='uploaded'||!full(a.name,/^[A-Za-z0-9._-]{1,128}$/)||index(ids,a.id)>=0||index(names,a.name)>=0)exit(3);
            // Restrict object keys to expected asset grammar, never arbitrary keys.
            if(!full(a.name,/^manifest-(3\.12\.4|4\.6\.4)\.txt(\.sig)?$/)&&
                !full(a.name,/^rr-diagnostics-v3-[0-9.]+-[0-9]+-(3\.12\.4-aarch64_cortex-a53\.ipk|4\.6\.4-aarch64_cortex-a53\.apk)$/))exit(3);
            push(ids,a.id);push(names,a.name);rows[a.name]=a;
        }
        let packages={};
        for(let profile in ['3.12.4','4.6.4']){
            let name='manifest-'+profile+'.txt',m=rows[name],s=rows[name+'.sig'];
            if(type(m)!='object'||type(s)!='object'||m.size>2048||s.size>512)exit(3);
            let re=profile==='3.12.4'?/^rr-diagnostics-v3-[0-9.]+-[0-9]+-3\.12\.4-aarch64_cortex-a53\.ipk$/:/^rr-diagnostics-v3-[0-9.]+-[0-9]+-4\.6\.4-aarch64_cortex-a53\.apk$/;
            let found=[];
            for(let n in names)if(full(n,re))push(found,n);
            if(length(found)!==1)exit(3);
            packages[profile]=rows[found[0]];
        }
        let m=rows['manifest-'+fw+'.txt'],s=rows['manifest-'+fw+'.txt.sig'],p=packages[fw];
        printf('%d %d %d %d %d %d %d %s\n',seq,m.id,m.size,s.id,s.size,p.id,p.size,p.name);
    }else if(ARGV[0]==='--bind'&&length(ARGV)===5){
        // Selection stdout is from the successfully verified private manifest.
        let raw=stdin.read(1025);
        if(type(raw)!='string'||length(raw)<1||length(raw)>1024)exit(3);
        let v=json(raw);
        if(!exact(v,['asset','sequence','version','size','sha256'])||!number(v.sequence,1,2147483647)||
           !number(v.size,1,2097152)||v.sequence+''!==ARGV[2]||v.size+''!==ARGV[3]||v.asset!==ARGV[4]||
           !full(v.version,/^(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})-(0|[1-9][0-9]{0,3})$/)||
           !full(v.sha256,/^[a-f0-9]{64}$/))exit(3);
        printf('%s\n',v.sha256);
    }else exit(2);
}catch(e){exit(3);}
