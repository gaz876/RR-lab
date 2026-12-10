// Read-only bounded procd response classifier; never sends ubus requests.
// Registered-but-stopped or unexpected service is NOT quiescent.
import { stdin } from 'fs';
if(length(ARGV)!=1)exit(3);
let name=ARGV[0], command;
switch(name){
case 'rr-update':
    command='/usr/libexec/rr-diagnostics-v3/lab/update/update-loop.sh';
    break;
case 'rr-diagnostics-v3':
    command='/usr/libexec/rr-diagnostics-v3/lab/luci/unified-loop.sh';
    break;
default:exit(3);
}
try{
    let raw=stdin.read(8193);
    if(type(raw)!='string'||length(raw)>8192)exit(3);
    let doc=json(raw);
    if(type(doc)!='object')exit(3);
    if(length(keys(doc))==0){print('absent\n');exit(0);}
    if(length(keys(doc))!=1||type(doc[name])!='object')exit(3);
    let instances=doc[name].instances;
    if(type(instances)!='object'||length(keys(instances))!=1)exit(3);
    let i=instances.instance1;
    if(type(i)!='object'||type(i.running)!='bool'||type(i.command)!='array'||
       length(i.command)!=2||i.command[0]!='/bin/sh'||i.command[1]!=command)exit(3);
    if(i.running===true){
        if(type(i.pid)!='int'||i.pid<=1)exit(3);
        print('running\n');exit(0);
    }
    // A nonrunning registered instance might restart; do not treat as absent.
    print('registered\n');exit(0);
}catch(e){exit(3);}
