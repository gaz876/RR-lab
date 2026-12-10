import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read=p=>readFileSync(new URL('./luci/root/'+p,import.meta.url),'utf8');
test('narrow update ACL and consent confirmation',async()=>{
 const acl=JSON.parse(read('usr/share/rpcd/acl.d/luci-app-rr-update-control.json'));
 assert.deepEqual(acl['luci-app-rr-update-control'].read,{ubus:{'rr.update.control':['status']}});
 assert.deepEqual(acl['luci-app-rr-update-control'].write,{ubus:{'rr.update.control':['set']}});
 let writes=0,confirm=false,allowed=true;
 const rpc={declare(d){assert.equal(d.object,'rr.update.control');return d.method==='status'?async()=>({policy:'disabled',storage:'empty',clock:'anchor_missing'}):async(v)=>{assert.equal(v,true);writes++;return {ok:true,state:'enabled'};};}};
 const ui=new Function('view','rpc','E','_','L','window',read('www/luci-static/resources/view/status/rr-update-control.js'))({extend:x=>x},rpc,(tag,attrs,children)=>({tag,attrs,children,addEventListener(k,fn){this.click=fn;}}),x=>x,{hasViewPermission:()=>allowed},{confirm:()=>confirm});
 let page=ui.render(await ui.load());
 page.children[4].click();assert.equal(writes,0);confirm=true;page.children[4].click();assert.equal(writes,1);
 allowed=false;page=ui.render(await ui.load());page.children[4].click();assert.equal(writes,1);
 assert.equal(ui.handleSave,null);
});
