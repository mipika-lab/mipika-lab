const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const code=fs.readFileSync('v2-course-history.js','utf8');
function node(){return {children:[],dataset:{},textContent:'',append(x){this.children.push(x)},replaceChildren(){this.children=[]},setAttribute(k,v){this[k]=v},addEventListener(k,v){this[k]=v},querySelectorAll(){return this.children.filter(x=>x.dataset.course||x.dataset.scope)}}}
const buttons=node(),out=node();
const root={querySelector:s=>s.includes('buttons')?buttons:out};
const records=[];
function add(course,finish,date,race){records.push({dataset:{course:String(course),finish:String(finish),place:'尼崎',search:date+' 尼崎 '+race+'R ST .18'}});}
for(let i=1;i<=12;i++)add(3,(i-1)%6+1,'2026-11-29',i);
add(3,'中止','2026-11-30',1);add(3,'欠場','2026-11-30',2);add(3,'F','2026-11-30',3);
add(1,1,'2026-11-28',1);
for(const c of [2,4,5,6])add(c,2,'2026-11-28',c);
vm.runInNewContext(code,{document:{getElementById:()=>root,querySelectorAll:()=>records,createElement:node}});
assert.equal(buttons.children.length,8);
assert.match(out.children[0].textContent,/登録 1走・直近1走/);
buttons.children[2].click();
assert.match(out.children[0].textContent,/登録 13走・直近10走/);
assert.equal(out.children.length,12);
assert.match(out.children[1].textContent,/1着 1回｜2着 1回｜3着 1回｜4着 2回｜5着 2回｜6着 2回｜その他 1回/);
assert.equal(out.children[2].children[3].textContent,'F');
assert.equal(out.children[3].children[1].textContent,'尼崎 12R');
assert.equal(buttons.children[2]['aria-pressed'],'true');
buttons.children[5].click();assert.match(out.children[0].textContent,/登録 1走・直近1走/);assert.equal(out.children.length,3);
for(let c=1;c<=6;c++){
  buttons.children[c-1].click();
  for(const row of out.children.slice(2)){
    const nav=row.children[4];
    assert.equal(nav.children[0].href,'https://boatcast.jp/');
    assert.equal(nav.children[0].target,'_blank');
    assert.equal(nav.children[0].rel,'noopener noreferrer');
    assert.match(nav.children[1].textContent,/公開状況未確認/);
  }
}
console.log('PASS: course history sorting, ten-start limit, finish counts, exclusions, course switching and empty state');

buttons.children[2].click();
const recentSummary=out.children[1].textContent;
buttons.children[6].click();
assert.match(out.children[0].textContent,/全期間13走/);
assert.equal(out.children.length,15);
assert.equal(out.children[1].textContent,recentSummary);
assert.equal(out.children[14].children[4].children[0].href,'https://boatcast.jp/');
buttons.children[0].click();
assert.match(out.children[0].textContent,/全期間1走/);
buttons.children[2].click();
buttons.children[6].click();
assert.equal(out.children.length,12);
assert.match(out.children[0].textContent,/直近10走/);
const filters=buttons.children[7];
const [finishFilter,venueFilter,methodFilter]=filters.children.map(x=>x.children[0]);
buttons.children[2].click();
buttons.children[6].click();
finishFilter.value='1';finishFilter.change();
assert.match(out.children[2].textContent,/絞り込み結果：2走/);
assert.equal(out.children.length,5);
assert.equal(out.children[1].textContent,recentSummary);
venueFilter.value='尼崎';venueFilter.change();
assert.equal(out.children.length,5);
methodFilter.value='逃げ';methodFilter.change();
assert.match(out.children[2].textContent,/絞り込み結果：0走/);
assert.equal(out.children.length,3);
methodFilter.value='';methodFilter.change();
finishFilter.value='';finishFilter.change();
venueFilter.value='';venueFilter.change();
assert.equal(out.children.length,15);
records.length=0;
buttons.replaceChildren();out.replaceChildren();
vm.runInNewContext(code,{document:{getElementById:()=>root,querySelectorAll:()=>records,createElement:node}});
buttons.children[5].click();assert.match(out.children[0].textContent,/登録 0走・直近0走/);assert.equal(out.children.length,2);
