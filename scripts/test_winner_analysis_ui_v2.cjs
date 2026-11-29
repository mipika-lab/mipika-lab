const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const test=require('node:test');
const code=fs.readFileSync('v2-winner-analysis.js','utf8');
const keys=['1','2','3','4','5','6'];
function fixture(){
 const courses=Object.fromEntries(keys.map(c=>[c,{starts:0,normal_starts:0,special:0,wins:0,losses:0,win_methods:{},winner_courses:Object.fromEntries(keys.map(k=>[k,0])),loss_by_course_method:Object.fromEntries(keys.map(k=>[k,{}]))}]));
 Object.assign(courses['1'],{starts:2,normal_starts:2,wins:1,losses:1,win_methods:{'1':1}});
 courses['1'].winner_courses['2']=1;courses['1'].loss_by_course_method['2']={'2':1};
 Object.assign(courses['2'],{starts:6,normal_starts:5,special:1,wins:1,losses:4,win_methods:{'2':1}});
 courses['2'].winner_courses['1']=1;courses['2'].winner_courses['3']=3;
 courses['2'].loss_by_course_method['1']={'1':1};courses['2'].loss_by_course_method['3']={'3':2,'4':1};
 return {schema_version:2,total:8,courses};
}
function node(tag){return {tag,textContent:'',children:[],dataset:{},attrs:{},append(e){this.children.push(e)},replaceChildren(){this.children=[];this.textContent=''},setAttribute(k,v){this.attrs[k]=v},addEventListener(k,f){this[k]=f}}}
const flatten=n=>[n,...n.children.flatMap(flatten)];
async function run(data=fixture(),ok=true){
 const root=node('root');
 vm.runInNewContext(code,{document:{getElementById:()=>root,createElement:node},fetch:async(url,opts)=>{assert.equal(url,'./data/winner-course-analysis-v2.json');assert.equal(opts.cache,'no-cache');return {ok,json:async()=>data}}});
 await new Promise(r=>setImmediate(r));
 const buttons=flatten(root).filter(n=>n.tag==='button');
 return {buttons,text:()=>flatten(root).map(n=>n.textContent).join(' ')};
}
test('six course controls and escape rate',async()=>{const r=await run();assert.equal(r.buttons.length,6);assert.ok(r.buttons.every(b=>!b.disabled));assert.match(r.text(),/逃げ率 50\.0%（1回）/);assert.equal(r.buttons[0].attrs['aria-pressed'],'true')});
test('second course escape allowed and cross-method percentages',async()=>{const r=await run();r.buttons[1].click();assert.match(r.text(),/逃し率 20\.0%（1回）/);assert.match(r.text(),/通常 5走／特殊着順 1走/);assert.match(r.text(),/差し：20\.0%（1回）/);assert.match(r.text(),/まくり 40\.0%（2回）/);assert.match(r.text(),/まくり差し 20\.0%（1回）/);assert.equal(r.buttons[1].attrs['aria-pressed'],'true');assert.equal(r.buttons[0].attrs['aria-pressed'],'false')});
test('empty course uses dash',async()=>{const r=await run();r.buttons[2].click();assert.match(r.text(),/逃し率 —/);assert.doesNotMatch(r.text(),/NaN|Infinity/)});
for(const [name,mutate] of Object.entries({wrongSchema:d=>d.schema_version=1,wrongTotal:d=>d.total=9,badCount:d=>d.courses['2'].wins=-1,unknownMethod:d=>d.courses['2'].win_methods={'99':1},badCross:d=>d.courses['2'].loss_by_course_method['3']={'3':1},missingCourse:d=>delete d.courses['6']})){
 test(name,async()=>{const d=fixture();mutate(d);const r=await run(d);assert.match(r.text(),/未公開、または確認できません/);assert.ok(r.buttons.every(b=>b.disabled))});
}
test('fetch failure',async()=>{const r=await run(fixture(),false);assert.match(r.text(),/未公開、または確認できません/);assert.ok(r.buttons.every(b=>b.disabled))});
