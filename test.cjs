// node test.cjs: scoring, cache age, offline and midnight, run on the real page script with a fake DOM.
const fs=require('fs'),vm=require('vm'),assert=require('assert'),dir=__dirname;
const src=fs.readFileSync(dir+'/index.html','utf8').match(/<script>([\s\S]*)<\/script>/)[1].replace(/^\s*\{/,'').replace(/\}\s*$/,'')+'\n;globalThis.X={score,today,fmtH,get D(){return D},get R(){return R}};';
const file=f=>JSON.parse(fs.readFileSync(dir+'/'+f,'utf8'));
async function run({cache,net,now,lifts={}}){
  const els={},el=i=>els[i]??={innerHTML:'',textContent:'',value:'',checked:false,addEventListener(){}},store={...(cache?{'pp-wx':JSON.stringify(cache)}:{})};let calls=0;
  class DT extends Date{constructor(...a){a.length?super(...a):super(now)}static now(){return +new Date(now)}}
  const ctx={console,Intl,Date:DT,setTimeout,clearTimeout,AbortController,navigator:{},addEventListener(){},document:{getElementById:el,addEventListener(){}},
   localStorage:{getItem:k=>store[k]??null,setItem(k,v){store[k]=v}},
   fetch:async u=>{if(!u.startsWith('http'))return{ok:true,json:async()=>u==='lifts.json'?lifts:file(u)};calls++;if(!net)throw Error('offline');return{ok:true,json:async()=>file('resorts.json').map(()=>net)}}};
  vm.runInNewContext(src,ctx);await new Promise(r=>setTimeout(r,60));return{X:ctx.X,els,calls};
}
const days=n=>Array.from({length:10},(_,i)=>new Date(Date.UTC(2026,11,n+i)).toISOString().slice(0,10));
const net=(d)=>({daily:{time:d,snowfall_sum:[10,10,10,4,0,0,0,0,0,0],sunshine_duration:Array(10).fill(7*3600/2),wind_gusts_10m_max:Array(10).fill(50)}});
const wx=(d,at)=>({at:+new Date(at),days:d,weather:Object.fromEntries(file('resorts.json').map(r=>[r.id,{snow:[10,10,10,4,0,0,0,0,0,0],sun:Array(10).fill(3.5),gust:Array(10).fill(50)}]))});
const now='2026-12-20T18:00:00Z';
(async()=>{
  let r=await run({net:net(days(17)),now}); // no lift data: p .7, sun .5, lifts .5, wind .5 -> 31.5+12.5+10+5=59
  assert.equal(r.X.score(r.X.R[0],3).v,59);assert.equal(r.calls,1);assert.equal(r.X.fmtH(1.999),'2h00');
  r=await run({cache:wx(days(17),'2026-12-20T17:30:00Z'),now});assert.equal(r.calls,0);
  r=await run({cache:wx(days(16),'2026-12-19T17:30:00Z'),now});assert.equal(r.calls,1);assert.match(r.els.status.textContent,/saved data/);assert.equal((r.els.cal.innerHTML.match(/class="day /g)).length,6);
  r=await run({cache:wx(days(1),'2026-12-04T10:00:00Z'),now});assert.equal(r.els.cal.innerHTML,'');assert.match(r.els.status.textContent,/Could not load/);
  r=await run({now});assert.match(r.els.status.textContent,/Could not load/);
  r=await run({net:net(days(18)),now:'2026-12-20T23:30:00Z'});assert.equal(r.X.today(),3);
  const b=wx(days(17),'2026-12-20T17:30:00Z');b.weather.limone.gust[3]=null;r=await run({cache:b,now});assert.equal(r.X.score(r.X.R[0],3),null);
  const L=(l,at='2026-12-20T08:00:00Z')=>({at,r:{limone:l}});  // day 3 = Sun 20 Dec, day 4 = Mon
  r=await run({net:net(days(17)),now,lifts:L([20,20,1,'2026-12-01'])});assert.equal(r.X.score(r.X.R[0],3).v,69);
  r=await run({net:net(days(17)),now,lifts:L([20,20,1,'2026-12-01'],'2026-12-17T08:00:00Z')});assert.equal(r.X.score(r.X.R[0],3).v,59);
  r=await run({net:net(days(17)),now,lifts:L([0,20,2,'2026-12-01'])});assert.equal(r.X.score(r.X.R[0],3),null);
  r=await run({net:net(days(17)),now,lifts:L([0,20,2,'2026-12-22'])});assert.equal(r.X.score(r.X.R[0],3),null);assert.equal(r.X.score(r.X.R[0],5).v,36); // opens 22 Dec: day 5 counted, lifts unknown
  r=await run({net:net(days(17)),now,lifts:L([15,20,4,'2026-12-01'])});assert.equal(r.X.score(r.X.R[0],3).v,64);assert.equal(r.X.score(r.X.R[0],4),null);
  assert.match(r.els.tb.innerHTML,/15\/20/);
  console.log('all logic checks passed');
})().catch(e=>{console.error(e);process.exit(1)});
