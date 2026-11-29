const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('odds.html','utf8');
const start=html.indexOf('const savedKey=');
assert.ok(start>=0);
const code=html.slice(start,html.indexOf('</script>',start));
const elements={};
const $=id=>elements[id]??= {value:'',textContent:'',disabled:false,children:[],replaceChildren(){this.children=[];if(id==='results')rows=[];},append(x){this.children.push(x);if(this.children.length===1)this.value=x.value;}};
let rows=[],stored=null,requests=[];
const row=(bet,group,odd='')=>{const select={value:group},input={value:odd};return {dataset:{bet},querySelector:k=>k==='select'?select:input};};
const context=vm.createContext({$,venues:['尼崎'],types:['3連単','3連複','2連単','2連複','拡連複','単勝','複勝'],localStorage:{getItem:()=>stored,setItem:(_,v)=>stored=v},document:{createElement:()=>({}),querySelectorAll:()=>rows},tokyoDate:()=> '2026-11-30',busyToday:false,imported:false,tickets:[],setup(){},changeMethod(){},resetOddsDelta(){},generate:()=>$('bets').value.split(','),render(){rows=$('bets').value.split(',').map(b=>row(b,'main'));},calculate(){},fetchToday(){requests.push('today');},fetchPast(){requests.push('past');}});
vm.runInContext(code,context);
Object.assign($('venue'),{value:'尼崎'});$('race').value='8R';$('type').value='3連単';$('budget').value='3000';$('mode').value='return';
rows=[row('1-2-3','main','24.5'),row('3-1-2','cover','100')];
$('saveTicket').onclick();
let saved=JSON.parse(stored);
assert.equal(saved.length,1);assert.equal(saved[0].budget,3000);assert.deepEqual(saved[0].bets,[{bet:'1-2-3',group:'main'},{bet:'3-1-2',group:'cover'}]);assert.ok(!stored.includes('24.5'));
$('budget').value='5000';$('race').value='9R';
$('loadTicket').onclick();
assert.equal($('race').value,'8R');assert.equal($('budget').value,'3000');assert.equal(rows[1].querySelector('select').value,'cover');assert.equal(rows[0].querySelector('input').value,'');assert.deepEqual(requests,['today']);
$('deleteTicket').onclick();assert.equal(JSON.parse(stored).length,0);
$('budget').value='101';$('saveTicket').onclick();assert.equal(JSON.parse(stored).length,0);
$('budget').value='3000';for(let i=0;i<22;i++)$('saveTicket').onclick();assert.equal(JSON.parse(stored).length,20);
const base=JSON.parse(stored)[0];
for(const [type,bet] of [['3連単','3-2-1'],['3連複','1-2-3'],['2連単','2-1'],['2連複','1-2'],['拡連複','1-2'],['単勝','1'],['複勝','1']]){
 context.sample={...base,type,bets:[{bet,group:'main'}]};assert.equal(vm.runInContext('validSaved(sample)',context),true);
}
for(const patch of [{venue:'unknown'},{race:'13R'},{budget:99},{bets:[{bet:'1-1-2',group:'main'}]},{bets:[{bet:'1-2-3',group:'bad'}]}]){
 context.sample={...base,...patch};assert.equal(vm.runInContext('validSaved(sample)',context),false);
}
stored='broken';$('saveTicket').onclick();assert.match($('savedStatus').textContent,/保存操作ができません/);
console.log('PASS: saved ticket storage, restore, deletion, limits, seven types and invalid data');
