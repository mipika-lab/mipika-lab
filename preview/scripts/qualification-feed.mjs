import {qualification} from "./qualification.mjs";
import {provisionalBorder} from "./qualification-standings.mjs";
// Validated feed contract; the source collector is a separate component.
export function readQualificationFeed(d,date,now=Date.now()){
 if(!d||d.schema_version!==1||d.date!==date||!Number.isInteger(d.venue)||d.venue<1||d.venue>24||d.source!=="official_standings"||d.complete!==true||d.rules_verified!==true)throw Error("unverified feed");
 const observed=Date.parse(d.observed_at),midnight=Date.parse(date+"T00:00:00+09:00");
 if(!Number.isFinite(observed)||!Number.isFinite(midnight)||now<midnight||now>=midnight+86400000||observed<midnight||observed>now||now-observed>300000)throw Error("stale feed");
 const b=provisionalBorder(d.rows,d.slots);
 if(!b||!b.favorite)throw Error("standings unavailable");
 const f=b.favorite;
 const remaining=d.favorite_remaining;
 if(!Number.isInteger(remaining)||remaining<0||remaining>4||!Array.isArray(d.favorite_score_tables)||b.border_rate<0||b.border_rate>99)throw Error("rules unavailable");
 const q=qualification({points:f.points,starts:f.starts,remaining,threshold:b.border_rate.toFixed(2),scoreTables:d.favorite_score_tables,exactBorder:{points:b.border_points,starts:b.border_starts}});
 return {date,meeting_id:typeof d.meeting_id==="string"&&d.meeting_id.trim()?d.meeting_id:null,q,remaining,rank:f.rank,slots:b.slots,tie:b.cutoff_tie,observed_at:d.observed_at,venue:d.venue,border_rate:b.border_rate,points:f.points,starts:f.starts};
}
