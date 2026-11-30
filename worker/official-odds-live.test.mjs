import fs from 'node:fs';
import assert from 'node:assert/strict';
import {parseRows,parseDeadline,classify} from './official-odds-parser.mjs';
const fixtures=JSON.parse(fs.readFileSync('/tmp/official-odds-fixtures.json','utf8'));
let total=0;
for(const f of fixtures){if(f.page==='racelist'){assert.equal(parseDeadline(f.rows,1).time,f.deadline);continue;}
const actual=parseRows(f.rows,f.page);assert.deepEqual(Object.keys(actual).sort(),Object.keys(f.observed).sort());for(const [kind,values] of Object.entries(f.observed)){assert.deepEqual(Object.keys(actual[kind]).sort(),Object.keys(values).sort());for(const [key,raw] of Object.entries(values)){assert.deepEqual(actual[kind][key],classify(raw,['place','quinella_place'].includes(kind)));total++;}console.log(kind,Object.keys(values).length,'PASS');}}
assert.equal(total,212);console.log('Official rows comparison PASS',total);
