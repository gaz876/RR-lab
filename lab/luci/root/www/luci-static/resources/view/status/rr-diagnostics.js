'use strict';
'require view';
'require rpc';
var getStatus=rpc.declare({object:'rr.diagnostics',method:'status',expect:{'':{}},reject:true});
var getHistory=rpc.declare({object:'rr.diagnostics',method:'history',expect:{'':{}},reject:true});
var labels={
 unknown:_('Unknown'),up:_('Up'),down:_('Down'),pending:_('Pending'),unavailable:_('Unavailable'),
 running:_('Running'),starting:_('Starting'),needs_login:_('Needs login'),needs_approval:_('Needs approval'),
 stopped:_('Stopped'),no_state:_('No state'),not_registered:_('Not registered'),no_instances:_('No instances'),
 object_visible:_('Object visible; state unverified'),timed_out:_('Timed out'),observed:_('Name observed'),
 not_visible:_('Not visible'),denied:_('Access denied'),invalid_reply:_('Invalid reply'),
 installed:_('Installed'),absent:_('Not installed'),
 partial:_('Partial'),not_observed:_('Not observed'),tcp_only:_('TCP only'),udp_only:_('UDP only'),
 tcp_udp:_('TCP and UDP'),not_tested:_('Not tested'),
 resolved:_('Resolved'),nxdomain:_('Name does not exist'),timeout:_('Timed out'),
 server_failure:_('DNS server failure'),refused:_('DNS query refused'),no_address:_('No IPv4 answer'),
 http_ok:_('HTTP success'),http_response:_('Other HTTP response'),dns_failure:_('DNS resolution failed'),
 connect_failure:_('Could not connect'),tls_failure:_('TLS verification or negotiation failed')
};
var vendorServices=[['ZeroBlock','zeroblock'],['Zapret2','zapret2'],['Xray','xray']];
var vendorPackages=[['apk-mbedtls','apk-mbedtls','apk_mbedtls'],['ZeroBlock','zeroblock','zeroblock_pkg'],['Zapret2','zapret2','zapret2_pkg'],['sing-box-rr','sing-box-rr','sing_box_rr'],['xray-core','xray-core','xray_core'],['Tailscale-lite','tailscale-lite','tailscale_lite']];
var processNames=['dnsmasq','nfqws2','sing-box','tailscaled','xray'];
function proc(mask,i){return Number.isSafeInteger(mask)&&mask>=0&&mask<=31&&(mask&(1<<i))?labels.observed:labels.unknown;}
var pkgStates=['unknown','installed','absent'];
function packageLabel(p){
 if(!p)return labels.unknown;
 return state(p.state,pkgStates);
}
var dns=['not_tested','unknown','resolved','nxdomain','timeout','server_failure','refused','no_address'];
var https=['not_tested','unknown','http_ok','http_response','dns_failure','connect_failure','timeout','tls_failure'];
function state(v,allowed){
 return typeof v==='string'&&allowed.indexOf(v)>=0&&Object.prototype.hasOwnProperty.call(labels,v)?labels[v]:labels.unknown;
}
function number(v,max){
 return Number.isSafeInteger(v)&&v>=0&&v<=max?String(v):labels.unknown;
}
function table(rows){
 return E('table',{'class':'table'},rows.map(function(r){
  return E('tr',{'class':'tr'},[E('td',{'class':'td'},[r[0]]),E('td',{'class':'td'},[r[1]])]);
 }));
}
function historyView(h){
 var out=[E('h3',{},[_('Local history')]),E('p',{},[_('Last 60 samples in collection order. Router clock is unverified; gaps and reboot are possible. No cloud access.')])];
 if(!h||h.state!=='available'||h.clock!=='unverified'||!Array.isArray(h.samples)||h.samples.length>60){
  out.push(E('p',{},[h&&h.state==='disabled'?_('Local history disabled.'):_('No valid local history available.')]));return out;
 }
 var svc=['unknown','not_registered','no_instances','running','stopped','partial','denied','invalid_reply'];
 var wan=['unknown','up','down','pending','unavailable','not_visible','denied','invalid_reply','timed_out','object_visible'];
 var ts=['unknown','running','starting','needs_login','needs_approval','stopped','no_state'];
 var listen=['unknown','not_observed','tcp_only','udp_only','tcp_udp'];
 var rows=[[_('Router time (UTC)'),_('Uptime (s)'),_('Free memory (KiB)'),_('Load x1000'),'WAN','WAN6','Podkop','sing-box','Tailscale',_('DNS listener'),_('Proxy listener'),_('Router DNS A'),_('Router HTTPS')].concat(vendorServices.map(function(p){return p[0];}),vendorPackages.map(function(p){return p[0]+' '+_('package');}), processNames.map(function(n){return n+' '+_('process name');}))];
 h.samples.forEach(function(r){
  r=r||{};
  var stamp=Number.isSafeInteger(r.observed_wall_s)&&r.observed_wall_s>=0&&r.observed_wall_s<=4102444800?
    new Date(r.observed_wall_s*1000).toISOString().replace('T',' ').slice(0,19):labels.unknown;
  rows.push([stamp,number(r.uptime_s,4294967295),number(r.mem_available_kib,16777216),number(r.load1_milli,1000000),
   state(r.wan,wan),state(r.wan6,wan),state(r.podkop,svc),state(r.sing_box,svc),state(r.tailscale,ts),state(r.dns_listener,listen),state(r.proxy_listener,listen),state(r.dns,dns),state(r.internet,https)].concat(vendorServices.map(function(p){return state(r[p[1]],svc);}),vendorPackages.map(function(p){return state(r[p[2]],pkgStates);}),processNames.map(function(n,i){return proc(r.observed,i);})));
 });
 out.push(E('div',{'style':'overflow-x:auto'},[E('table',{'class':'table'},rows.map(function(r,i){
  return E('tr',{'class':'tr'},r.map(function(x){return E(i===0?'th':'td',{'class':i===0?'th':'td'},[x]);}));
 }))]));
 return out;
}
return view.extend({
 load:function(){return Promise.all([getStatus().catch(function(){return {}; }),getHistory().catch(function(){return {}; })]);},
 render:function(data){
  var d=Array.isArray(data)?data[0]:{},h=Array.isArray(data)?data[1]:{};
  var out=[E('h2',{},[_('Router diagnostics')]),E('p',{},[_('Read-only local snapshot. Opening this page does not run probes or upload data.')])];
  if(!d||d.state!=='fresh'||!Number.isSafeInteger(d.age_s)||d.age_s<0||d.age_s>180){
   out.push(E('p',{},[d&&d.state==='stale'?_('Snapshot is stale. No current status available.'):_('No valid local snapshot available.')]));
   return E('div',{},out.concat(historyView(h)));
  }
  var t=d.telemetry||{},s=(d.services||{}).services||{},n=d.network||{};
  var wan=['unknown','up','down','pending','unavailable','not_visible','denied','invalid_reply','timed_out','object_visible'],svc=['unknown','not_registered','no_instances','running','stopped','partial','denied','invalid_reply'];
  var ts=['unknown','running','starting','needs_login','needs_approval','stopped','no_state'],listen=['unknown','not_observed','tcp_only','udp_only','tcp_udp'];
  out.push(table([[_('Snapshot age (s)'),number(d.age_s,180)],[_('Uptime (s)'),number(t.uptime_s,4294967295)],[_('Memory total (KiB)'),number(t.mem_total_kib,16777216)],[_('Memory available (KiB)'),number(t.mem_available_kib,16777216)],[_('Load x1000'),number(t.load1_milli,1000000)]]));
  out.push(table([['WAN',state(n.wan,wan)],['WAN6',state(n.wan6,wan)],['Tailscale backend',state(n.tailscale_backend,ts)],['Podkop',state(s.podkop,svc)],['sing-box',state(s['sing-box'],svc)],['dnsmasq',state(s.dnsmasq,svc)],[_('DNS listener'),state(n.dns_listener,listen)],[_('Proxy listener'),state(n.proxy_listener,listen)],[_('Router DNS A'),state(n.dns,dns)],[_('Router HTTPS'),state(n.internet,https)],[_('Tailnet peer'),state(n.tailnet_peer,['not_tested'])],[_('Client VPN routing'),state(n.client_vpn,['not_tested'])]]));
  if((d.services||{}).v>=2)out.push(table(vendorServices.map(function(p){return [p[0],state(s[p[1]],svc)];})));
  if((d.services||{}).v===3){
   out.push(E('h3',{},[_('Process names (not service health)')]));
   out.push(table(processNames.map(function(n,i){return [n,proc(d.services.observed,i)];})));
  }
  if((d.inventory||{}).v===2){
   out.push(E('h3',{},[_('Vendor packages')]));
   out.push(table(vendorPackages.map(function(p){return [p[0],packageLabel((d.inventory.packages||{})[p[1]])];})));
  }
  out.push(E('p',{},[_('The DNS and HTTPS probes test one fixed destination from the router. They do not prove client VPN routing.')]));
  return E('div',{},out.concat(historyView(h)));
 },
 handleSave:null,handleSaveApply:null,handleReset:null
});
