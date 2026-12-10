'use strict';
'require view';
'require rpc';
var getPolicy=rpc.declare({object:'rr.diagnostics.cloud',method:'status',expect:{'':{}},reject:true});
var setPolicy=rpc.declare({object:'rr.diagnostics.cloud',method:'set',params:['enabled'],expect:{'':{}},reject:true});
function label(x){
 switch(x){case 'enabled':return _('Cloud upload permitted');case 'disabled':return _('Cloud upload disabled');
 case 'local_disabled':return _('Cloud consent saved; local collection disabled');case 'legacy_conflict':return _('Older diagnostic service configured');case 'review_required':return _('Local owner review required');
 default:return _('Policy unavailable');}
}
return view.extend({
 load:function(){return getPolicy().catch(function(){return {};});},
 render:function(d){
  var writable=L.hasViewPermission(),busy=false;
  var status=E('p',{},[label(d&&d.state)]),notice=E('p',{},[]);
  var enable=E('button',{'class':'btn cbi-button-positive','disabled':!writable||!d||d.state!=='disabled'||null},[_('Enable cloud upload')]);
  var disable=E('button',{'class':'btn cbi-button-negative','disabled':!writable||!d||(d.state!=='enabled'&&d.state!=='local_disabled')||null},[_('Disable cloud upload')]);
  function apply(s){status.textContent=label(s);enable.disabled=!writable||busy||s!=='disabled';disable.disabled=!writable||busy||(s!=='enabled'&&s!=='local_disabled');}
  function change(want){
   if(!writable||busy||!window.confirm(want?_('Permit sending sanitized diagnostic snapshots to the configured cloud endpoint?'):_('Disable future cloud uploads?')))return;
   busy=true;enable.disabled=true;disable.disabled=true;
   return setPolicy(want).then(function(r){notice.textContent=r&&r.ok===true?_('Policy updated.'):_('Policy update not confirmed.');},
    function(){notice.textContent=_('Policy update failed.');}).then(function(){return getPolicy();}).then(function(r){busy=false;apply(r&&r.state);},
    function(){busy=false;apply(null);});
  }
  enable.addEventListener('click',function(){change(true);});
  disable.addEventListener('click',function(){change(false);});
  return E('div',{},[E('h2',{},[_('Cloud diagnostics')]),status,enable,' ',disable,notice,
   E('p',{},[_('Separate cloud consent. Both local and cloud switches must be enabled. Local disable pauses uploads; cloud consent remains saved and uploads may resume when local collection is enabled again.')]),
   E('p',{},[_('An already started request may complete. Disabling cloud does not delete previously stored data.')])]);
 },handleSave:null,handleSaveApply:null,handleReset:null
});
