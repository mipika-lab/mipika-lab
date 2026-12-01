// Qualification threshold calculator. Scores and threshold must be supplied per meeting.
// Integer arithmetic avoids rounding the required points down.
export function qualification({points,starts,remaining,threshold,scoreTables,excluded=false,exactBorder=null}){
 if(excluded)return {status:"excluded"};
 if(!Number.isSafeInteger(points)||!Number.isInteger(starts)||starts<0||!Number.isInteger(remaining)||remaining<0||remaining>4||starts+remaining===0||!Array.isArray(scoreTables)||scoreTables.length!==remaining||!scoreTables.every(t=>Array.isArray(t)&&t.length===6&&t.every(n=>Number.isSafeInteger(n)&&n>=0)))throw Error("invalid scoring inputs");
 if(typeof threshold!=="string"||!/^\d{1,2}(\.\d{1,2})?$/.test(threshold))throw Error("invalid threshold");
 const [whole,fraction=""]=threshold.split(".");
 const hundredths=Number(whole)*100+Number(fraction.padEnd(2,"0"));
 if(exactBorder!==null&&(!Number.isSafeInteger(exactBorder.points)||!Number.isInteger(exactBorder.starts)||exactBorder.starts<1||exactBorder.starts>30||Math.abs(exactBorder.points)>1000))throw Error("invalid exact border");
 const required=Math.max(0,Math.ceil(exactBorder===null?hundredths*(starts+remaining)/100:exactBorder.points*(starts+remaining)/exactBorder.starts)-points);
 const combinations=[];
 function visit(round,finishes,total){
  if(round===remaining){if(total>=required)combinations.push({finishes,points:total});return;}
  scoreTables[round].forEach((score,i)=>visit(round+1,[...finishes,i+1],total+score));
 }
 visit(0,[],0);
 const max=scoreTables.reduce((a,t)=>a+Math.max(...t),0);
 return {status:required>max?"unreachable":required===0?"threshold_met":"conditional",required_points:required,max_remaining_points:max,current_rate:starts?points/starts:null,combinations,threshold,projected_starts:starts+remaining};
}
