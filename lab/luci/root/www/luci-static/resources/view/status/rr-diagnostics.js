'use strict';
'require view';
'require rpc';
var getStatus=rpc.declare({object:'rr.diagnostics',method:'status',expect:{'':{}},reject:true});
var labels={
 unknown:_('Unknown'),up:_('Up'),down:_('Down'),pending:_('Pending'),unavailable:_('Unavailable'),
 running:_('Running'),starting:_('Starting'),needs_login:_('Needs login'),needs_approval:_('Needs approval'),
 stopped:_('Stopped'),no_state:_('No state'),not_registered:_('Not registered'),no_instances:_('No instances'),
 partial:_('Partial'),not_observed:_('Not observed'),tcp_only:_('TCP only'),udp_only:_('UDP only'),
 tcp_udp:_('TCP and UDP'),not_tested:_('Not tested')
};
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
return view.extend({
 load:function(){return getStatus().catch(function(){return {};});},
 render:function(d){
  var out=[E('h2',{},[_('Router diagnostics')]),E('p',{},[_('Read-only local snapshot. Opening this page does not run probes or upload data.')])];
  if(!d||d.state!=='fresh'||!Number.isSafeInteger(d.age_s)||d.age_s<0||d.age_s>180){
   out.push(E('p',{},[d&&d.state==='stale'?_('Snapshot is stale. No current status available.'):_('No valid local snapshot available.')]));
   return E('div',{},out);
  }
  var t=d.telemetry||{},s=(d.services||{}).services||{},n=d.network||{};
  var wan=['unknown','up','down','pending','unavailable'],svc=['unknown','not_registered','no_instances','running','stopped','partial'];
  var ts=['unknown','running','starting','needs_login','needs_approval','stopped','no_state'],listen=['unknown','not_observed','tcp_only','udp_only','tcp_udp'];
  out.push(table([[_('Snapshot age (s)'),number(d.age_s,180)],[_('Uptime (s)'),number(t.uptime_s,4294967295)],[_('Memory total (KiB)'),number(t.mem_total_kib,16777216)],[_('Memory available (KiB)'),number(t.mem_available_kib,16777216)],[_('Load x1000'),number(t.load1_milli,1000000)]]));
  out.push(table([['WAN',state(n.wan,wan)],['WAN6',state(n.wan6,wan)],['Tailscale backend',state(n.tailscale_backend,ts)],['Podkop',state(s.podkop,svc)],['sing-box',state(s['sing-box'],svc)],['dnsmasq',state(s.dnsmasq,svc)],[_('DNS listener'),state(n.dns_listener,listen)],[_('Proxy listener'),state(n.proxy_listener,listen)],[_('DNS resolution'),state(n.dns,['not_tested'])],[_('Internet reachability'),state(n.internet,['not_tested'])],[_('Tailnet peer'),state(n.tailnet_peer,['not_tested'])],[_('Client VPN routing'),state(n.client_vpn,['not_tested'])]]));
  out.push(E('p',{},[_('Interface and listener states do not prove Internet access or client VPN routing.')]));
  return E('div',{},out);
 },
 handleSave:null,handleSaveApply:null,handleReset:null
});
