// Isolated local parser. Input is a bounded local procd reply, not cloud data.
import { stdin } from 'fs';
const names=['podkop','sing-box','tailscale','dnsmasq'];
function classify(name, response) {
    if (type(response) != 'object') return 'unknown';
    const k=keys(response);
    if (!length(k)) return 'not_registered';
    if (length(k)!=1 || !exists(response,name) || type(response[name])!='object') return 'unknown';
    const svc=response[name];
    if (!exists(svc,'instances')) return 'no_instances';
    if (type(svc.instances)!='object') return 'unknown';
    const instances=keys(svc.instances);
    const n=length(instances);
    if (!n) return 'no_instances';
    if (n>32) return 'unknown';
    let running=0;
    for (let key in instances) {
        const inst=svc.instances[key];
        if (type(inst)!='object' || !exists(inst,'running') || type(inst.running)!='bool') return 'unknown';
        if (inst.running) running++;
    }
    return running==n?'running':running==0?'stopped':'partial';
}
let state='unknown';
if (length(ARGV)==1 && index(names,ARGV[0])>=0) {
    try {
        state=classify(ARGV[0],json(stdin));
    } catch (e) {
        state='unknown';
    }
}
printf('%s\n',state);
