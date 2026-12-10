// Lab only: bounded synthetic log input, fixed aggregate output. No live log access.
// Messages can be misleading or forged; categories are observations, not root causes.
import { stdin } from 'fs';
if(length(ARGV)!=0)exit(2);
const MAX=65536,MAX_LINES=300;
const counters={dependency_missing:0,version_mismatch:0,outbound_missing:0,dns_config_conflict:0,
    rule_download_error:0,dns_exchange_error:0,fakeip_record_missing:0,tls_verification_error:0,
    connection_timeout:0,connection_refused:0,other_podkop:0,other_sing_box:0};
function classify(line){
    // Accept only OpenWrt logread-style complete single-line records for fixed tags.
    // No continuation or message-derived component names. Ignore all other services.
    let m=match(line,/^[A-Za-z]{3} [A-Za-z]{3} [ 0-9][0-9] [0-9]{2}:[0-9]{2}:[0-9]{2} [0-9]{4} (daemon|user)\.(err|warn|crit|alert|emerg) (podkop|sing-box)(\[[0-9]{1,10}\])?: (.*)$/);
    if(m===null)return null;
    let service=m[3],msg=m[5];
    if(service==='podkop'){
        if(match(msg,/^Package '(sing-box|jq|coreutils-base64)' is not installed\./)||match(msg,/^Service 'sing-box' is missing\./))return 'dependency_missing';
        if(match(msg,/^Package '(sing-box|jq|coreutils-base64)' version .* is lower than the required minimum /))return 'version_mismatch';
        if(match(msg,/^Outbound section not found\./))return 'outbound_missing';
        if(match(msg,/^Detected https-dns-proxy in DHCP config\./))return 'dns_config_conflict';
        if(match(msg,/^Download .+ list failed$/))return 'rule_download_error';
        return 'other_podkop';
    }
    // Known log patterns, not proof of cause. DNS errors can be benign.
    if(match(msg,/^ERROR.*router: missing fakeip record/))return 'fakeip_record_missing';
    if(match(msg,/^ERROR.*dns: exchange failed/))return 'dns_exchange_error';
    if(match(msg,/^(ERROR|FATAL).*(certificate verify failed|certificate verification failed|x509:|reality verification failed)/))return 'tls_verification_error';
    if(match(msg,/^(ERROR|FATAL).*(i\/o timeout|context deadline exceeded|connection timed out)/))return 'connection_timeout';
    if(match(msg,/^(ERROR|FATAL).*connection refused/))return 'connection_refused';
    return 'other_sing_box';
}
try{
    let raw=stdin.read(MAX+1);
    if(raw===null)raw='';
    if(type(raw)!='string'||length(raw)>MAX)exit(3);
    let lines=split(raw,'\n');
    if(length(lines)>MAX_LINES+1||(length(lines)===MAX_LINES+1&&lines[MAX_LINES]!==''))exit(3);
    let observed=0;
    for(let line in lines){
        if(length(line)>2048)exit(3);
        let c=classify(line);
        if(c!==null){counters[c]++;observed++;}
    }
    printf('%J\n',{v:1,state:'observed_patterns',matched_lines:observed,counts:counters});
}catch(e){exit(3);}
