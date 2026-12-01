// Compare validated provisional snapshots from the same meeting; never declare qualification.
export function qualificationChange(previous,current){
 if(!previous||!current||previous.date!==current.date||previous.venue!==current.venue||previous.meeting_id!==current.meeting_id||!current.meeting_id)return null;
 const a=Date.parse(previous.observed_at),b=Date.parse(current.observed_at);
 if(!Number.isFinite(a)||!Number.isFinite(b)||b<=a)return null;
 if(previous.remaining!==current.remaining)return null; // Different number of remaining races is not a change in the same finish conditions.
 const combos=x=>new Set(x.q.combinations.map(c=>c.finishes.join("-")));
 const before=combos(previous),after=combos(current);
 const gained=[...after].filter(x=>!before.has(x)).length,lost=[...before].filter(x=>!after.has(x)).length;
 const rankDelta=previous.rank-current.rank,pointDelta=current.q.required_points-previous.q.required_points;
 const borderChanged=Number.isFinite(previous.border_rate)&&Number.isFinite(current.border_rate)&&Math.abs(previous.border_rate-current.border_rate)>1e-9;
 if(!gained&&!lost&&!rankDelta&&!pointDelta&&!borderChanged&&previous.tie===current.tie)return null;
 return {key:[current.meeting_id,current.date,current.venue,current.observed_at].join(":"),status:"provisional",rank_delta:rankDelta,required_points_delta:pointDelta,conditions:gained&&lost?"changed":gained?"eased":lost?"tightened":"unchanged",gained,lost,border_changed:borderChanged,tie:current.tie};
}
// Local decision only. A caller must supply confirmed result IDs and current source permissions.
export function shouldRefreshStandings({active,now,lastCheckedAt,lastResultKey,resultKey,intervalMs=60000}){
 if(!active||!Number.isFinite(now)||!Number.isFinite(intervalMs)||intervalMs<60000)return false;
 if(lastCheckedAt==null)return true;
 if(!Number.isFinite(lastCheckedAt)||now-lastCheckedAt<intervalMs)return false;
 return typeof resultKey==="string"&&resultKey.length>0&&resultKey!==lastResultKey;
}
