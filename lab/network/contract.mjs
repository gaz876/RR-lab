// Strict candidate, not yet integrated into any snapshot or cloud sender.
const wan=new Set(['unknown','up','down','pending','unavailable','not_visible','denied','invalid_reply','timed_out','object_visible']);
const ts=new Set(['unknown','running','starting','needs_login','needs_approval','stopped','no_state']);
const fields=['v','wan','wan6','tailscale_backend','dns','internet','tailnet_peer','client_vpn'];
export function validateNetwork(x){
  return x!==null&&typeof x==='object'&&Object.getPrototypeOf(x)===Object.prototype&&
    Object.keys(x).length===fields.length&&fields.every(k=>Object.hasOwn(x,k))&&
    x.v===1&&wan.has(x.wan)&&wan.has(x.wan6)&&ts.has(x.tailscale_backend)&&
    ['dns','internet','tailnet_peer','client_vpn'].every(k=>x[k]==='not_tested');
}
