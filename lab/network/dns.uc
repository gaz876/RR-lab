// Manual lab probe. No arbitrary target/server arguments.
import { query } from 'resolv';
const host='example.com';
let state='unknown';
if(length(ARGV)!=1||ARGV[0]!='--probe') exit(2);
try {
    const reply=query(host,{type:['A'],timeout:2000,retries:1,edns_maxsize:0});
    if(type(reply)=='object'&&length(keys(reply))==1&&type(reply[host])=='object'){
        const r=reply[host];
        if(exists(r,'rcode')){
            switch(r.rcode){
                case 'NXDOMAIN': state='nxdomain'; break;
                case 'TIMEOUT': state='timeout'; break;
                case 'SERVFAIL': state='server_failure'; break;
                case 'REFUSED': state='refused'; break;
                case 'NOERROR': state='no_address'; break;
            }
        } else if(type(r.A)=='array'&&length(r.A)>0&&length(r.A)<=64){
            let valid=true;
            for(let a in r.A){
                if(type(a)!='string'||!match(a,/^[0-9]{1,3}(\.[0-9]{1,3}){3}$/)){valid=false;break;}
                for(let octet in split(a,'.')) if(int(octet)>255){valid=false;break;}
            }
            if(valid)state='resolved';
        } else if(!exists(r,'A')||(type(r.A)=='array'&&length(r.A)==0))state='no_address';
    }
} catch(e) {state='unknown';}
printf('%s\n',state);
