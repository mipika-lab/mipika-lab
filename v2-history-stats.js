(function(){
'use strict';
function records(doc){
return Array.from(doc.querySelectorAll('#log article.entry')).map(el=>{
 const d=el.dataset,detail=el.querySelector('.muted')?.textContent||'',m=(d.search||'').match(/(\d{4}-\d{2}-\d{2}).*?(\d{1,2})R/),st=detail.match(/ST\s*(\.\d{2})/),method=detail.match(/決まり手\s*([^／\s（]+)/);
 return {date:m?.[1],race:Number(m?.[2]),venue:d.place,course:Number(d.course),finish:d.finish,st:d.finish!=='F'&&st?Number(st[1]):null,method:d.finish==='1'&&method?method[1]:null};
}).filter(r=>r.date&&r.course>=1&&r.course<=6&&!['中止','欠場','不成立'].includes(r.finish));
}
function stats(rows){
 const n=rows.length,w=rows.filter(r=>r.finish==='1').length,top2=rows.filter(r=>['1','2'].includes(r.finish)).length,top3=rows.filter(r=>['1','2','3'].includes(r.finish)).length,s=rows.filter(r=>r.st!==null),f=rows.filter(r=>/^[1-6]$/.test(r.finish));
 return {n,w,top2,top3,st:s.length?s.reduce((a,r)=>a+r.st,0)/s.length:null,stCount:s.length,finish:f.length?f.reduce((a,r)=>a+Number(r.finish),0)/f.length:null,fCount:rows.filter(r=>r.finish==='F').length};
}
const pct=(a,b)=>b?(a/b*100).toFixed(1)+'%':'—';
const fmt=(v,d)=>v===null?'—':v.toFixed(d);
function group(rows,key){const out=new Map();for(const r of rows){const k=key(r);if(!out.has(k))out.set(k,[]);out.get(k).push(r);}return out;}
function period(date){const y=Number(date.slice(0,4)),m=Number(date.slice(5,7));return m>=11?[y+'-11-01',(y+1)+'-04-30']:m>=5?[y+'-05-01',y+'-10-31']:[(y-1)+'-11-01',y+'-04-30'];}
function stPhases(rows){
 const sorted=rows.slice().sort((a,b)=>a.date.localeCompare(b.date)||a.race-b.race),phases=[{label:'1回目F前',rows:[]}],events=[];
 for(const r of sorted){if(r.finish==='F'){events.push(r);const n=events.length;phases.push({label:n+'回目F後',rows:[]});}else phases.at(-1).rows.push(r);}
 return {events,phases:phases.map((p,i)=>({...p,label:i>0&&i<events.length?i+'回目F後〜'+(i+1)+'回目F前':p.label,stats:stats(p.rows)}))};
}
async function loadFHold(doc,box){
 try{
 const response=await fetch('./data/f-hold-evidence-v2.json',{cache:'no-store'});
 if(!response.ok)return;
 const e=await response.json(),today=new Date(Date.now()+9*3600000).toISOString().slice(0,10);
 if(!Number.isInteger(e.f_hold)||e.f_hold<0||!/^\d{4}-\d{2}-\d{2}$/.test(e.observed_date)||e.observed_date>today||!Number.isInteger(e.venue)||e.venue<1||e.venue>24||!Number.isInteger(e.race)||e.race<1||e.race>12)return;
 const expected='https://www.boatrace.jp/owpc/pc/race/racelist?hd='+e.observed_date.replace(/-/g,'')+'&jcd='+String(e.venue).padStart(2,'0')+'&rno='+e.race;
 if(e.source_url!==expected)return;
 const cell=Array.from(box.querySelectorAll('.v2-kpis > div')).find(d=>d.firstChild?.textContent==='F持ち数');
 if(!cell)return;
 cell.querySelector('strong').textContent='確認中';
 const note=doc.createElement('small');note.textContent='出走表記録：F'+e.f_hold+'（'+e.observed_date+'）';cell.append(note);
 }catch(_){/* No verified evidence: keep unknown. */}
}
async function loadRatingReference(doc,box,rows,start,end){
 try{
 const response=await fetch('./data/rating-reference-v2.json',{cache:'no-store'});
 if(!response.ok)return;
 const e=await response.json(),today=new Date(Date.now()+9*3600000).toISOString().slice(0,10);
 if(e.official_verified!==false||e.period_start!==start||e.period_end!==end||e.as_of>today||e.as_of<e.last_race||e.starts!==rows.length||!rows.length||rows.map(r=>r.date).sort().at(-1)!==e.last_race)return;
 if(!Number.isFinite(e.accident_rate)||e.accident_rate<0||!Number.isInteger(e.accident_points_inferred)||e.accident_points_inferred<0||Math.abs(e.accident_points_inferred/e.starts-e.accident_rate)>0.005||!Number.isFinite(e.win_rate)||e.win_rate<0)return;
 const url=new URL(e.source_url);if(url.protocol!=='https:'||url.hostname!=='kyoteidb.com'||url.pathname!=='/racer/rank/next/border')return;
 const note=doc.createElement('p');note.className='legend';note.id='v2-rating-reference';note.textContent='外部参考値（'+e.as_of+'時点）：勝率 '+e.win_rate.toFixed(2)+'／事故率 '+e.accident_rate.toFixed(2)+'／事故点 '+e.accident_points_inferred+'点（逆算）。公式確定値ではありません。';
 const a=doc.createElement('a');a.href=url.href;a.target='_blank';a.rel='noopener noreferrer';a.textContent=' 出典：競艇DB';note.append(a);box.append(note);
 }catch(_){/* Missing or invalid evidence: never show reference values. */}
}

async function careerHistory(doc){
 const log=doc.getElementById('log');if(!log||doc.getElementById('career-history'))return;
 const section=doc.createElement('section');section.id='career-history';section.className='card';
 const h=doc.createElement('h2');h.textContent='デビューからの年度別成績';section.append(h);
 const note=doc.createElement('p');note.className='legend';note.textContent='過去データを読み込み中';section.append(note);const menu=doc.querySelector('.race-data-groups');if(menu)menu.before(section);else log.before(section);
 try{
 const years=[2022,2023,2024,2025],datasets=await Promise.all(years.map(async y=>{const res=await fetch('./data/history-'+y+'-provisional.json');if(!res.ok)throw Error(y);return (await res.json()).records;}));
 const past=datasets.flat().filter(r=>r.course>=1&&r.course<=6&&r.finish!=null&&r.finish!==''&&!['中止','欠場','不成立'].includes(r.finish)).map(r=>({...r,finish:String(r.finish),st:r.finish==='F'||!Number.isFinite(r.st)?null:r.st,method:r.winningMethod}));
 const all=[...past,...records(doc)];const unique=[...new Map(all.map(r=>[r.date+'|'+r.venue+'|'+r.race,r])).values()];
 const select=doc.createElement('select');select.setAttribute('aria-label','集計年度');for(const y of ['通算',...years,2026]){const o=doc.createElement('option');o.value=y;o.textContent=y==='通算'?y:y+'年';select.append(o);}section.append(select);
 const wrap=doc.createElement('div');wrap.style.overflowX='auto';section.append(wrap);
 function draw(){const rows=unique.filter(r=>select.value==='通算'||r.date.startsWith(select.value+'-'));const t=doc.createElement('table');t.className='v2-dynamic-stats';const head=t.createTHead().insertRow();for(const x of ['区分','出走','1着','1着率','2連対率','3連対率','平均ST','平均着順']){const th=doc.createElement('th');th.textContent=x;head.append(th);}const body=t.createTBody();for(const [label,a] of [['全体',rows],...[1,2,3,4,5,6].map(c=>[c+'コース',rows.filter(r=>r.course===c)])]){const m=stats(a),tr=body.insertRow();for(const x of [label,m.n,m.w,pct(m.w,m.n),pct(m.top2,m.n),pct(m.top3,m.n),fmt(m.st,3),fmt(m.finish,2)])tr.insertCell().textContent=x;}wrap.replaceChildren(t);}
 select.addEventListener('change',draw);draw();const extra=doc.createElement('div');section.append(extra);
 function details(){const rows=unique.filter(r=>select.value==='通算'||r.date.startsWith(select.value+'-'));extra.replaceChildren();
 for(const [title,key] of [['開催場別',r=>r.venue],['スタート・コース別',r=>r.course+'コース'],['決まり手別（1着のみ）',r=>r.method||'未確認']]){
 const fold=doc.createElement('details'),summary=doc.createElement('summary');summary.textContent=title;fold.append(summary);const table=doc.createElement('table');table.className='v2-dynamic-stats';const head=table.createTHead().insertRow();for(const label of ['区分','出走','1着','2連対率','3連対率','平均ST']){const th=doc.createElement('th');th.textContent=label;head.append(th);}for(const [label,a] of group(title.startsWith('決まり手')?rows.filter(r=>r.finish==='1'):rows,key)){const m=stats(a),tr=table.createTBody().insertRow();for(const v of [label,m.n,m.w,title.startsWith('決まり手')?'—':pct(m.top2,m.n),title.startsWith('決まり手')?'—':pct(m.top3,m.n),fmt(m.st,3)])tr.insertCell().textContent=v;}const scroll=doc.createElement('div');scroll.style.overflowX='auto';scroll.append(table);fold.append(scroll);extra.append(fold);}
 const fold=doc.createElement('details'),summary=doc.createElement('summary');summary.textContent='年度別レース履歴（'+rows.length+'走）';fold.append(summary);const list=doc.createElement('div');fold.append(list);const sorted=rows.slice().sort((a,b)=>b.date.localeCompare(a.date)||b.race-a.race);let offset=0;const more=doc.createElement('button');more.type='button';more.textContent='さらに表示';function next(){for(const r of sorted.slice(offset,offset+30)){const p=doc.createElement('p');p.textContent=r.date+' '+r.venue+' '+r.race+'R｜'+r.course+'コース｜'+r.finish+(/^[1-6]$/.test(r.finish)?'着':'')+'｜ST '+fmt(r.st,2);list.append(p);}offset+=30;more.hidden=offset>=sorted.length;}more.addEventListener('click',next);fold.append(more);next();extra.append(fold);}
 select.addEventListener('change',details);details();for(const id of ['venue-race-stats','course-detail-2026','kimarite-analysis']){const old=doc.getElementById(id)?.closest('details');if(old)old.hidden=true;}note.textContent='登録済み '+unique.length+'走。2022〜2025年は提供データを採用（公式との全件照合なし）。結果空欄は出走集計から除外。FのST・特殊着順は各平均から除外。';
 }catch(e){note.textContent='過去データの読み込みに失敗しました。既存の成績は変更していません。';}
}

function render(doc){
 careerHistory(doc);
 const rows=records(doc);if(!rows.length)return;
 const n=rows.length,dates=rows.map(r=>r.date).sort(),latest=dates.at(-1);
 function table(id,key,sort){
 const root=doc.getElementById(id);if(!root)return;
 const g=group(rows,key),keys=Array.from(g.keys()).sort(sort);
 const table=doc.createElement('table');table.className='v2-dynamic-stats';
 const head=table.createTHead().insertRow();
 for(const v of ['区分','出走','1着','1着率','2連対率','3連対率','平均ST','平均着順']){const th=doc.createElement('th');th.textContent=v;head.append(th);}
 const body=table.createTBody();
 for(const k of keys){const m=stats(g.get(k)),tr=body.insertRow();for(const v of [k,m.n,m.w,pct(m.w,m.n),pct(m.top2,m.n),pct(m.top3,m.n),fmt(m.st,3),fmt(m.finish,2)])tr.insertCell().textContent=v;}
 const note=doc.createElement('p');note.className='legend';note.textContent='登録済み '+n+'走から自動集計。FのSTと特殊着順の平均着順は除外。';
 const wrap=doc.createElement('div');wrap.style.overflowX='auto';wrap.append(table);root.replaceChildren(note,wrap);
 const summary=root.closest('details')?.querySelector('summary');if(summary)summary.textContent=summary.textContent.split('｜')[0]+'｜登録済み'+n+'走';
 }
 table('venue-race-stats',r=>r.venue);
 table('monthly-race-stats',r=>r.date.slice(0,7));
 table('half-race-analysis',r=>r.race<=6?'前半（1〜6R）':'後半（7〜12R）');
 table('course-detail-2026',r=>r.course+'コース');
 table('meeting-summary',r=>r.date.slice(0,7)+' '+r.venue,(a,b)=>b.localeCompare(a));
 for(const box of doc.querySelectorAll('.v2-period')){const [start,end]=period(new Date(Date.now()+9*3600000).toISOString().slice(0,10)),m=stats(rows.filter(r=>r.date>=start&&r.date<=end));box.querySelector('.v2-period-head small').textContent=start+'〜'+end;const k=box.querySelector('.v2-kpis');k.replaceChildren();for(const [label,value] of [['出走数',m.n+'走'],['平均ST',fmt(m.st,3)],['2連対率',pct(m.top2,m.n)],['今期F',m.fCount+'件'],['勝率（素点）',m.n?(rows.filter(r=>r.date>=start&&r.date<=end).reduce((sum,r)=>sum+({'1':10,'2':8,'3':6,'4':4,'5':2,'6':1}[r.finish]||0),0)/m.n).toFixed(2):'—']]){const div=doc.createElement('div'),strong=doc.createElement('strong');div.textContent=label;strong.textContent=value;div.append(strong);k.append(div);}box.lastElementChild.textContent='登録済み結果から集計。今期Fは審査期内の発生件数で、現在のF持ち数とは異なります。勝率（素点）は登録済み出走の着順点平均（加点・責任区分未反映）。未確認の事故関連指標は非表示です。';loadFHold(doc,box); }
 const logNote=doc.querySelector('#log .subline');if(logNote)logNote.textContent=dates[0]+'〜'+latest+'・出走'+n+'走を収録（中止・欠場・不成立は除外）。検索して必要なレースだけ確認できます。';
 const condition=doc.querySelector('#cond-list')?.nextElementSibling;if(condition&&condition.textContent.includes('179走'))condition.textContent='登録済み出走を対象とした参考集計。サンプルが少ない条件に注意してください。';
 const km=doc.getElementById('kimarite-analysis');if(km){const wins=rows.filter(r=>r.finish==='1'),groups=group(wins,r=>r.method||'未確認'),list=doc.createElement('table');list.className='v2-dynamic-stats';const head=list.createTHead().insertRow();for(const x of ['決まり手','1着数','1着内割合']){const th=doc.createElement('th');th.textContent=x;head.append(th);}for(const [k,v] of groups){const tr=list.createTBody().insertRow();for(const x of [k,v.length,pct(v.length,wins.length)])tr.insertCell().textContent=x;}km.replaceChildren(list);const summary=km.closest('details')?.querySelector('summary');if(summary)summary.textContent='🏁 決まり手分析｜登録済み'+n+'走';}
 table('start-analysis',r=>r.course+'コース');
 const startRoot=doc.getElementById('start-analysis');if(startRoot){const {events,phases}=stPhases(rows),section=doc.createElement('section');section.className='st-period-section';const heading=doc.createElement('h3');heading.textContent='2026年のF前後のスタート変化';section.append(heading);const grid=doc.createElement('div');grid.className='st-period-grid';const total=stats(rows);const overall=doc.createElement('p');overall.textContent='全体平均ST '+fmt(total.st,3)+'｜出走 '+total.n+'走・有効ST '+total.stCount+'走';section.append(overall);for(const p of phases){const card=doc.createElement('article');card.className='st-period-card';const h=doc.createElement('h4');h.textContent=p.label;const v=doc.createElement('strong');v.className='st-number';v.textContent=fmt(p.stats.st,3);const note=doc.createElement('small');note.textContent=p.stats.n+'走 / 有効ST '+p.stats.stCount+'走';card.append(h,v,note);grid.append(card);}section.append(grid);const changes=doc.createElement('p');changes.textContent=phases.slice(1).map((p,i)=>{const a=phases[i].stats.st,b=p.stats.st;return p.label+'：'+(a===null||b===null?'—':(b-a>=0?'+':'')+(b-a).toFixed(3));}).join(' ／ ');section.append(changes);const note=doc.createElement('p');note.className='legend';note.textContent='F発生：'+(events.map(r=>r.date+' '+r.venue+' '+r.race+'R').join('、')||'なし')+'。Fの走は区分の平均から除外。同日はレース番号順。変化量は因果関係を示しません。';section.append(note);startRoot.prepend(section);}

 const counter=doc.getElementById('race-count');if(counter)counter.textContent=n+'件の出走を収録';
}
if(typeof module!=='undefined')module.exports={stats,period,group,records,stPhases};
if(typeof document!=='undefined'){if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>render(document));else render(document);}
})();
