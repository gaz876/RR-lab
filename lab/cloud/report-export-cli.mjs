// Host-only CLI. Never reads credentials, opens a socket or publishes an archive.
import {createHash} from 'node:crypto';
import {link,lstat,mkdtemp,rm,writeFile} from 'node:fs/promises';
import {join} from 'node:path';
import {archiveFromResponse,retrievalPlan} from './report-export.mjs';

const INPUT_CAP=48*1024*1024;
async function stdinJson(){
 const chunks=[];
 let n=0;
 for await(const chunk of process.stdin){
  n+=chunk.length;
  if(n>INPUT_CAP)throw Error('input_limit');
  chunks.push(chunk);
 }
 return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(chunks,n)));
}
async function publishLocal(dir,name,bytes){
 const info=await lstat(dir);
 if(!info.isDirectory()||info.uid!==process.getuid()||(info.mode&0o077)!==0)
  throw Error('private_directory_required');
 const tmp=await mkdtemp(join(dir,'.rr-report-'));
 try{
  const path=join(tmp,name);
  await writeFile(path,bytes,{flag:'wx',mode:0o600});
  await link(path,join(dir,name)); // Atomic and no overwrite, even for an existing symlink.
 } finally {await rm(tmp,{recursive:true,force:true});}
}

try{
 const [action,value,dir,...extra]=process.argv.slice(2);
 if(!/^[1-9][0-9]{0,8}$/.test(value??'')||extra.length)throw Error('usage');
 const end=Number(value);
 if(action==='plan'&&dir===undefined){
  process.stdout.write(JSON.stringify(retrievalPlan(end))+'\n');
 }else if(action==='prepare'&&typeof dir==='string'&&dir.length>0){
  retrievalPlan(end);
  const bytes=Buffer.from(JSON.stringify(archiveFromResponse(await stdinJson(),end),null,2)+'\n');
  const name='rr-aggregate-'+end+'.json';
  await publishLocal(dir,name,bytes);
  process.stdout.write(createHash('sha256').update(bytes).digest('hex')+'  '+name+'\n');
 }else throw Error('usage');
}catch{
 process.stderr.write('Report export refused: check the command, complete D1 response and unused private destination.\n');
 process.exitCode=1;
}
