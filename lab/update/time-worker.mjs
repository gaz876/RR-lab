// Inactive Workers-compatible reference signer. No deployment configuration.
// Dedicated online time key only. Never use a package release signing key.
const headers={'Content-Type':'text/plain; charset=utf-8','Cache-Control':'no-store, max-age=0','X-Content-Type-Options':'nosniff'};
const reply=(body,status)=>new Response(body,{status,headers});
const enc=new TextEncoder();
function exactHex(s,n){return typeof s==='string'&&s.length===n&&/^[0-9a-f]+$/.test(s);}
function base64(bytes){return btoa(String.fromCharCode(...bytes));}
export default {
 async fetch(request,env){
  const url=new URL(request.url);
  if(request.method!=='GET')return reply('method not allowed\n',405);
  const match=/^\/v1\/time\/([0-9a-f]{64})$/.exec(url.pathname);
  if(!match||url.search||url.hash)return reply('not found\n',404);
  try{
   // Supplied only as a Worker secret. Exact key ID is public provisioning metadata.
   const secret=env.RR_TIME_SIGNING_JWK,id=env.RR_TIME_KEY_ID;
   if(typeof secret!=='string'||secret.length>1024||!exactHex(id,16))throw Error();
   const jwk=JSON.parse(secret);
   if(jwk===null||jwk.kty!=='OKP'||jwk.crv!=='Ed25519'||
      typeof jwk.d!=='string'||! /^[A-Za-z0-9_-]{43}$/.test(jwk.d)||
      typeof jwk.x!=='string'||! /^[A-Za-z0-9_-]{43}$/.test(jwk.x))throw Error();
   const key=await crypto.subtle.importKey('jwk',{kty:'OKP',crv:'Ed25519',d:jwk.d,x:jwk.x},
       {name:'Ed25519'},false,['sign']);
   const epoch=Math.floor(Date.now()/1000);
   if(!Number.isSafeInteger(epoch)||epoch<1700000000||epoch>4102444800)throw Error();
   const record='rr-time-v1 '+match[1]+' '+epoch+'\n';
   const sig=new Uint8Array(await crypto.subtle.sign({name:'Ed25519'},key,enc.encode(record)));
   if(sig.length!==64)throw Error();
   // usign wire format: Ed, eight-byte key ID, 64-byte Ed25519 signature.
   const wire=new Uint8Array(74);wire.set([69,100]);
   for(let i=0;i<8;i++)wire[2+i]=parseInt(id.slice(i*2,i*2+2),16);
   wire.set(sig,10);
   return reply(record+'untrusted comment: rr-time-v1\n'+base64(wire)+'\n',200);
  }catch{
   // No key, exception, nonce, or internal details in response or application logs.
   return reply('unavailable\n',503);
  }
 }
};
