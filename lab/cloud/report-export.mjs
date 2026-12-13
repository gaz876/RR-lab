// Offline-only report handoff: a single consistent D1 read, never a network call.
import {summarize,windowFor} from './report.mjs';

// Sentinel and sparse rows come from one statement. A lost/truncated response
// cannot silently look like missing telemetry, including a lost empty result.
export const SELECT_ARCHIVE=`WITH filtered AS (
 SELECT minute,payload FROM rr_v3_minute_ring WHERE minute>=?1 AND minute<?2
)
SELECT 0 AS kind, ?1 AS minute, NULL AS payload, COUNT(*) AS observed, ?2 AS end_minute
 FROM filtered
UNION ALL
SELECT 1, minute, payload, NULL, NULL FROM filtered
ORDER BY kind, minute`;

const exact=(x,k)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===k.length&&k.every(n=>Object.hasOwn(x,n));
const fields=['kind','minute','payload','observed','end_minute'];

export function retrievalPlan(end){
 const window=windowFor(end,'week');
 return {sql:SELECT_ARCHIVE,params:[String(window.start),String(window.end)]};
}

// Accept documented single-query D1 REST results (no partial batches). The
// analyst obtains the response separately using owner-approved read-only access.
export function archiveFromResponse(response,end){
 const window=windowFor(end,'week');
 const queries=response?.result;
 if(response?.success!==true||!Array.isArray(response.errors)||response.errors.length!==0||
    !Array.isArray(queries)||queries.length!==1||queries[0]?.success!==true||
    !Array.isArray(queries[0].results))throw Error('d1_result');
 const [header,...raw]=queries[0].results.length<=window.expected+1?queries[0].results:[];
 if(!exact(header,fields)||header.kind!==0||
    (header.minute!==window.start&&header.minute!==String(window.start))||
    (header.end_minute!==window.end&&header.end_minute!==String(window.end))||
    header.payload!==null||header.observed!==raw.length)throw Error('result_incomplete');
 const rows=raw.map(x=>{
  if(!exact(x,fields)||x.kind!==1||x.observed!==null||x.end_minute!==null)throw Error('unexpected_row');
  return {minute:x.minute,payload:x.payload};
 });
 const reports={};
 for(const span of ['week','day','hour']){
  // Validate ALL rows with the week bound; a malformed row can never be hidden
  // merely by its position outside the narrower report windows.
  const start=windowFor(end,span).start;
  const {latest,...summary}=summarize(span==='week'?rows:rows.filter(r=>r.minute>=start),end,span);
  reports[span]=summary;
 }
 // Archive only aggregates. Inventory, individual snapshots, transport
 // metadata and private infrastructure identifiers never enter this envelope.
 return {v:1,kind:'rr-lab-aggregate-report',end_minute_exclusive:end,reports};
}
