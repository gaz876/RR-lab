// Read-only netifd / tailscale parser. Raw reply never leaves the local machine.
import { readfile } from 'fs';
function wan(o) {
    if(type(o)!='object'||type(o.up)!='bool'||type(o.pending)!='bool'||type(o.available)!='bool') return 'unknown';
    if(o.up && (o.pending||!o.available)) return 'unknown';
    if(o.up) return 'up';
    if(o.pending) return 'pending';
    return o.available?'down':'unavailable';
}
function tailscale(o) {
    if(type(o)!='object'||type(o.BackendState)!='string') return 'unknown';
    switch(o.BackendState) {
      case 'Running': return 'running';
      case 'Starting': return 'starting';
      case 'NeedsLogin': return 'needs_login';
      case 'NeedsMachineAuth': return 'needs_approval';
      case 'Stopped': return 'stopped';
      case 'NoState': return 'no_state';
      default: return 'unknown';
    }
}
let result='unknown';
if(length(ARGV)==2 && index(['wan','tailscale'],ARGV[0])>=0) {
    try {
        let raw=readfile(ARGV[1],65537);
        if(type(raw)=='string'&&length(raw)<=65536) {
            let o=json(raw);
            result=ARGV[0]=='wan'?wan(o):tailscale(o);
        }
    } catch(e) {result='unknown';}
    if(ARGV[0]==='wan'&&result==='unknown')result='invalid_reply';
}
printf('%s\n',result);
