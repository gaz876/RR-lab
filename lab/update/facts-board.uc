// Local ubus system board result. No shell eval and no raw data returned.
import { stdin } from 'fs';
if(length(ARGV)!=3)exit(3);
try{
    let raw=stdin.read(4097);
    if(type(raw)!='string'||length(raw)>4096)exit(3);
    let b=json(raw);
    if(type(b)!='object'||b.board_name!==ARGV[0]||type(b.release)!='object'||
       b.release.revision!==ARGV[1]||b.release.version!==ARGV[2]||
       b.release.target!=='mediatek/filogic')exit(3);
}catch(e){exit(3);}
