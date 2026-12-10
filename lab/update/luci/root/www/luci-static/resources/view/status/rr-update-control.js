'use strict';
'require view';
'require rpc';
var getStatus=rpc.declare({object:'rr.update.control',method:'status',expect:{'':{}},reject:true});
var setPolicy=rpc.declare({object:'rr.update.control',method:'set',params:['enabled'],expect:{'':{}},reject:true});
function policy(x){
 switch(x){case 'enabled':return _('Automatic checks permitted');case 'disabled':return _('Automatic checks disabled');
 case 'review_required':return _('Owner review required');default:return _('Policy unavailable');}
}
function storage(x){
 switch(x){case 'empty':return _('No staged update');case 'pending_unverified':return _('Pending candidate, verification required');
 case 'staged_unverified':return _('Staged candidate, current validity not verified');
 case 'review_required':return _('Owner review required');default:return _('Storage unavailable');}
}
function clock(x){
 switch(x){case 'anchor_present':return _('Clock anchor present, trust not verified');
 case 'anchor_missing':return _('Clock anchor missing');default:return _('Clock state unknown');}
}
return view.extend({
 load:function(){return getStatus().catch(function(){return {};});},
 render:function(d){
  var writable=L.hasViewPermission(),busy=false;
  var p=E('p',{},[policy(d&&d.policy)]),s=E('p',{},[storage(d&&d.storage)]),c=E('p',{},[clock(d&&d.clock)]),notice=E('p',{},[]);
  var enable=E('button',{'class':'btn cbi-button-positive','disabled':!writable||!d||d.policy!=='disabled'||null},[_('Permit update checks')]);
  var disable=E('button',{'class':'btn cbi-button-negative','disabled':!writable||!d||d.policy!=='enabled'||null},[_('Disable update checks')]);
  var refresh=E('button',{'class':'btn'},[_('Refresh status')]);
  function apply(r){
   p.textContent=policy(r&&r.policy);s.textContent=storage(r&&r.storage);c.textContent=clock(r&&r.clock);
   enable.disabled=!writable||busy||!r||r.policy!=='disabled';
   disable.disabled=!writable||busy||!r||r.policy!=='enabled';refresh.disabled=busy;
  }
  function reload(){return getStatus().then(function(r){busy=false;apply(r);},function(){busy=false;apply(null);});}
  function change(want){
   if(!writable||busy||!window.confirm(want?_('Permit automatic signed update checks?'):_('Disable future update checks?')))return;
   busy=true;apply(null);
   return setPolicy(want).then(function(r){notice.textContent=r&&r.ok===true?_('Policy updated.'):_('Policy update not confirmed.');},
    function(){notice.textContent=_('Policy update failed.');}).then(reload);
  }
  enable.addEventListener('click',function(){change(true);});
  disable.addEventListener('click',function(){change(false);});
  refresh.addEventListener('click',function(){if(!busy){busy=true;apply(null);return reload();}});
  return E('div',{},[E('h2',{},[_('Package updates')]),p,s,c,enable,' ',disable,' ',refresh,notice,
   E('p',{},[_('Permission only. This page does not start the service, install packages, change firmware, or modify diagnostics, cloud or VPN settings.')]),
   E('p',{},[_('An in-progress network request may finish. The updater checks permission again before accepting a candidate. A staged file is not proof of a currently valid update.')])]);
 },handleSave:null,handleSaveApply:null,handleReset:null
});
