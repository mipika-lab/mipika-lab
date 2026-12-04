import assert from "node:assert/strict";
import {raceStandings} from "./qualification-race-table.mjs";
const date="2026-12-04", observed_at=date+"T12:00:00+09:00", now=Date.parse(observed_at)+1000;
const scoring=[10,8,6,4,2,1];
for(let venue=1;venue<=24;venue++){
 const d={schema_version:1,date,venue,meeting_id:"fixture",source:"official_standings",complete:true,rules_verified:true,observed_at,slots:1,qualification_final_day:true,remaining_schedule_verified:true,tie_rules_verified:true,rows:[{registration:5264,points:40,starts:4,excluded:false},{registration:5000,points:12,starts:4,excluded:false}],remaining_score_tables:{"5264":[scoring],"5000":[scoring]}};
 const ctx={date,venue,now,entries:[{lane:1,registration:5264},{lane:2,registration:5000}]};
 assert.equal(raceStandings(d,ctx).rows[0].condition,"6着OK");
 assert.match(raceStandings({...d,remaining_schedule_verified:false},ctx).rows[0].condition,/想定/);
 assert.equal(raceStandings({...d,qualification_final_day:false},ctx).rows[0].condition,null);
 assert.throws(()=>raceStandings(d,{...ctx,now:now+301000}));
 assert.equal(raceStandings(d,ctx).rows[0].rate,10);
}
console.log("24 venues: safe, provisional, final-day, stale and rate checks passed");

for(let venue=1;venue<=24;venue++){
 const d={schema_version:1,date,venue,meeting_id:"first-day",source:"official_standings",complete:true,rules_verified:true,observed_at,slots:2,rows:[{registration:5264,points:10,starts:1,excluded:false},{registration:5000,points:0,starts:0,excluded:false}]};
 const ctx={date,venue,now,entries:[{lane:1,registration:5264},{lane:2,registration:5000}]};
 const a=raceStandings(d,ctx);
 assert.equal(a.border,null);
 assert.equal(a.rows[0].rate,10);
 assert.equal(a.rows[1].rate,null);
 assert.equal(a.rows[1].starts,0);
}
console.log("24 venues: first-day zero-start and partial standings checks passed");
