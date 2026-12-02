const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const s=fs.readFileSync("race-conditions.js","utf8").split('(()=>{"use strict";')[0],ctx={};vm.createContext(ctx);vm.runInContext(s,ctx);
for(let i=1;i<=16;i++)assert.equal(ctx.officialWindAngle("is-wind"+i,3),((i-1)*22.5+180)%360);
for(const code of [null,"is-wind0","is-wind17","is-wind18","is-wind01","bad"])assert.equal(ctx.officialWindAngle(code,3),null);
assert.equal(ctx.officialWindAngle("is-wind1",0),null);
assert.equal(ctx.officialWindAngle("is-wind1",NaN),null);
console.log("PASS 16 directions, calm and unknown");
