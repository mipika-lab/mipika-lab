// Derive a provisional qualification threshold from a validated standings snapshot.
// Do not use rounded published rates to establish final qualification.
export function provisionalBorder(rows,slots){
 if(!Array.isArray(rows)||!Number.isInteger(slots)||slots<1)throw Error("invalid standings");
 if(rows.some(r=>!r||typeof r.excluded!=="boolean"||!Number.isInteger(r.registration)||r.registration<1000||r.registration>9999)||new Set(rows.map(r=>r.registration)).size!==rows.length)throw Error("invalid identities");
 const eligible=rows.filter(r=>!r.excluded);
 if(eligible.length<slots||eligible.some(r=>!Number.isSafeInteger(r.points)||!Number.isInteger(r.starts)||r.starts<1||r.starts>30||Math.abs(r.points)>1000))return null;
 const sorted=[...eligible].sort((a,b)=>b.points*a.starts-a.points*b.starts);
 const edge=sorted[slots-1];
 const tied=sorted.filter(r=>r.points*edge.starts===edge.points*r.starts).length;
 const above=sorted.filter(r=>r.points*edge.starts>edge.points*r.starts).length;
 const favorite=sorted.find(r=>r.registration===5264);
 return {status:"provisional",slots,border_points:edge.points,border_starts:edge.starts,border_rate:edge.points/edge.starts,cutoff_tie:above+tied>slots, favorite:favorite?{registration:5264,points:favorite.points,starts:favorite.starts,rank:1+sorted.filter(r=>r.points*favorite.starts>favorite.points*r.starts).length,rate:favorite.points/favorite.starts}:null};
}
