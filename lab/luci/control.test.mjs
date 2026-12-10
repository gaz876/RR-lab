import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const read=p=>readFileSync(new URL('./root/'+p,import.meta.url),'utf8');
test('separate LuCI control ACL and explicit confirmation',async()=>{
 const acl=JSON.parse(read('usr/share/rpcd/acl.d/luci-app-rr-diagnostics-control.json'));
 assert.deepEqual(acl['luci-app-rr-diagnostics-control'].read,{ubus:{'rr.diagnostics.control':['status']}});
 assert.deepEqual(acl['luci-app-rr-diagnostics-control'].write,{ubus:{'rr.diagnostics.control':['set']}});
 let writes=0,confirm=false,allowed=true;
 const rpc={declare(d){assert.equal(d.object,'rr.diagnostics.control');return d.method==='status'?async()=>({state:'disabled'}):async(v)=>{assert.equal(v,true);writes++;return {ok:true,state:'enabled'};};}};
 const ui=new Function('view','rpc','E','_','L','window',read('www/luci-static/resources/view/status/rr-diagnostics-control.js'))({extend:x=>x},rpc,(tag,attrs,children)=>({tag,attrs,children,addEventListener(k,fn){this.click=fn;}}),x=>x,{hasViewPermission:()=>allowed},{confirm:()=>confirm});
 let page=ui.render(await ui.load());
 const button=page.children[2];
 button.click();assert.equal(writes,0);confirm=true;button.click();assert.equal(writes,1);
 allowed=false;page=ui.render(await ui.load());page.children[2].click();assert.equal(writes,1);
 assert.equal(ui.handleSave,null);
});
