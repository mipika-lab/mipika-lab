// Exhibition entry classification only; never infer actual race entry.
export const classifyEntry=(order,slow)=>{if(!Array.isArray(order)||order.length!==6||!order.every(n=>Number.isInteger(n)&&n>=1&&n<=6)||new Set(order).size!==6||(slow!==null&&(!Number.isInteger(slow)||slow<0||slow>6)))throw Error("invalid entry");const tags=[];if(slow===0)tags.push("all_dash");else if(slow===6)tags.push("all_slow");else if(slow!==null&&slow!==3)tags.push(`${slow+1}_kado`);if(order.some((n,i)=>n!==i+1))tags.push("non_frame");if(order.some((n,i)=>n>i+1))tags.push("forward_entry");return tags;};
export function entryEvent(snapshot) {
 const {date,venue,race,order,slow_count,source}=snapshot;
 if(source!=="official_exhibition"||!/^\d{4}-\d{2}-\d{2}$/.test(date)||!Number.isInteger(venue)||venue<1||venue>24||!Number.isInteger(race)||race<1||race>12)throw Error("invalid exhibition identity");
 const tags=classifyEntry(order,slow_count);
 if(!tags.length)return null;
 return {key:[date,venue,race,order.join(""),slow_count===null?"unknown":slow_count].join(":"),date,venue,race,tags,order:order.slice(),slow_count,stage:"exhibition"};
}
export function pendingAlerts(event, enabled, deliveredKeys) {
 if(!event||deliveredKeys.has(event.key))return [];
 return event.tags.filter(tag=>enabled.has(tag));
}
// Caller must persist event.key only after successful delivery.
