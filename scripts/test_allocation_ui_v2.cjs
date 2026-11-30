const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('odds.html','utf8');
const extract=(a,b)=>html.slice(html.indexOf(a),html.indexOf(b,html.indexOf(a)));
const elements={budget:{value:'3000'},mode:{value:'return'},type:{value:'3連単'},total:{},syntheticOdds:{children:[],replaceChildren(){this.children=[]},append(x){this.children.push(x)}}};
let rows=[];
function row(odd,group){const cells={input:{value:String(odd)},select:{value:group},'.stake':{textContent:'old'},'.profit':{textContent:'old'}};return {querySelector:k=>cells[k]};}
const ctx=vm.createContext({$:id=>elements[id],document:{querySelectorAll:()=>rows,createElement:()=>({})}});
vm.runInContext(extract('function calculate()','function render()')+extract('function updateSynthetic()','function clearOdds()'),ctx);
const calc=()=>vm.runInContext('calculate()',ctx);
const amounts=()=>rows.map(r=>Number(r.querySelector('.stake').textContent.replace(/[^0-9]/g,'')));
let tests=0;
for(const mode of ['return','equal','odds'])for(const budget of [300,400,3000,10000])for(const odds of [[2,10,1000],[5,5,5],[1.1,2.5,123.4]]){
 elements.mode.value=mode;elements.budget.value=String(budget);rows=odds.map((o,i)=>row(o,i===2?'cover':'main'));calc();
 const a=amounts();assert.equal(a.reduce((s,v)=>s+v,0),budget);assert.ok(a.every(v=>v>=100&&v%100===0));tests++;
}
elements.budget.value='3000';elements.mode.value='equal';rows=[row(4,'main'),row(4,'main'),row(10,'cover')];calc();
assert.match(elements.syntheticOdds.children[0].textContent,/2\.00倍/);assert.match(elements.syntheticOdds.children[1].textContent,/10\.00倍/);assert.match(elements.syntheticOdds.children[2].textContent,/1\.67倍/);tests++;
assert.deepEqual(amounts(),[1000,1000,1000]);tests++;
elements.type.value='複勝';calc();assert.match(elements.syntheticOdds.children[2].textContent,/単純合成参考/);tests++;
for(const budget of ['', '101','200','-100','NaN']){elements.budget.value=budget;calc();assert.ok(rows.every(r=>r.querySelector('.stake').textContent==='—'));tests++;}
elements.budget.value='3000';for(const odd of ['',0,-1,'NaN','Infinity']){rows=[row(4,'main'),row(odd,'cover')];calc();assert.ok(rows.every(r=>r.querySelector('.stake').textContent==='—'));assert.match(elements.syntheticOdds.children[2].textContent,/未確定/);tests++;}
console.log('PASS: '+tests+' allocation and synthetic-odds cases');
