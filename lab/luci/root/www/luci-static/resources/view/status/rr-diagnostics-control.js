'use strict';
'require view';
'require rpc';
var getPolicy=rpc.declare({object:'rr.diagnostics.control',method:'status',expect:{'':{}},reject:true});
var setPolicy=rpc.declare({object:'rr.diagnostics.control',method:'set',params:['enabled'],expect:{'':{}},reject:true});
function label(x){
 switch(x){case 'enabled':return _('Local collection permitted');case 'disabled':return _('Local collection disabled');
 case 'legacy_conflict':return _('Older diagnostic service configured');case 'review_required':return _('Local owner review required');
 default:return _('Policy unavailable');}
}
return view.extend({
 load:function(){return getPolicy().catch(function(){return {};});},
 render:function(d){
  var writable=L.hasViewPermission(),busy=false;
  var status=E('p',{},[label(d&&d.state)]),notice=E('p',{},[]);
  var enable=E('button',{'class':'btn cbi-button-positive','disabled':!writable||!d||d.state!=='disabled'||null},[_('Enable local diagnostics')]);
  var disable=E('button',{'class':'btn cbi-button-negative','disabled':!writable||!d||d.state!=='enabled'||null},[_('Disable local diagnostics')]);
  function apply(s){status.textContent=label(s);enable.disabled=!writable||busy||s!=='disabled';disable.disabled=!writable||busy||s!=='enabled';}
  function change(want){
   if(!writable||busy||!window.confirm(want?_('Permit local diagnostic collection?'):_('Disable future local diagnostic collection?')))return;
   busy=true;enable.disabled=true;disable.disabled=true;
   return setPolicy(want).then(function(r){notice.textContent=r&&r.ok===true?_('Policy updated.'):_('Policy update not confirmed.');},
    function(){notice.textContent=_('Policy update failed.');}).then(function(){return getPolicy();}).then(function(r){busy=false;apply(r&&r.state);},
    function(){busy=false;apply(null);});
  }
  enable.addEventListener('click',function(){change(true);});
  disable.addEventListener('click',function(){change(false);});
  return E('div',{},[E('h2',{},[_('Diagnostics control')]),status,enable,' ',disable,notice,
   E('p',{},[_('This controls permission for local collection only. It does not start a service, change VPN or Internet settings, or enable cloud upload.')]),
   E('p',{},[_('An in-progress collection may finish. Existing cached data can remain until stale.')])]);
 },handleSave:null,handleSaveApply:null,handleReset:null
});
