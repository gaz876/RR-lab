// Isolated local parser. Input is a bounded local procd reply, not cloud data.
import { stdin } from 'fs';
const names=['podkop','sing-box','tailscale','dnsmasq','zeroblock','zapret2','xray'];
function classify(name, response) {
    if (type(response) != 'object') return 'invalid_reply';
    const k=keys(response);
    if (!length(k)) return 'not_registered';
    if (length(k)!=1 || !exists(response,name) || type(response[name])!='object') return 'invalid_reply';
    const svc=response[name];
    if (!exists(svc,'instances')) return 'no_instances';
    if (type(svc.instances)!='object') return 'invalid_reply';
    const instances=keys(svc.instances);
    const n=length(instances);
    if (!n) return 'no_instances';
    if (n>32) return 'invalid_reply';
    let running=0;
    for (let key in instances) {
        const inst=svc.instances[key];
        if (type(inst)!='object' || !exists(inst,'running') || type(inst.running)!='bool') return 'invalid_reply';
        if (inst.running) running++;
    }
    return running==n?'running':running==0?'stopped':'partial';
}
let state='invalid_reply';
if (length(ARGV)==1 && index(names,ARGV[0])>=0) {
    try {
        state=classify(ARGV[0],json(stdin));
    } catch (e) {
        state='invalid_reply';
    }
}
printf('%s\n',state);
