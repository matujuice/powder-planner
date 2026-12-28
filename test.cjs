// node test.cjs: scoring, cache age, offline and midnight, run on the real page script with a fake DOM.
const fs=require('fs'),vm=require('vm'),assert=require('assert'),dir=__dirname;
const src=fs.readFileSync(dir+'/index.html','utf8').match(/<script>\r?\n([\s\S]*)<\/script>/)[1].replace(/^\s*\{/,'').replace('WAIT=3e3','WAIT=0').replace(/\}\s*$/,'')+'\n;globalThis.X={upTo,real,info,size,six,score,split,today,fmtH,near,further,scored,drive,trips,ready,merge,why,crowd,okRow,list(k){st.max=5;renderTable(k);return[...$("tb").innerHTML.matchAll(/<li[^>]*data-id="([^"]+)"/g)].map(m=>m[1])},pins(rs,k){MV=null;map(rs);MV=k>1?inBox({x:BX.x,y:BX.y,w:BX.w/k}):null;const h=map(rs);MV=null;return{h,at:rs.map(x=>[MX(x.r.lon),MY(x.r.lat)])}},get D(){return D},get R(){return R}};';
const file=f=>JSON.parse(fs.readFileSync(dir+'/'+f,'utf8'));
let osrm,J=0;
async function run({cache,net,now,lifts={},km=150,pp}){
  const els={},el=i=>els[i]??={innerHTML:'',textContent:'',value:'',checked:false,style:{setProperty(k,v){this[k]=v}},dataset:{},parentNode:{style:{}},addEventListener(){},cloneNode(){return this}},store={...(cache?{'pp-wx':JSON.stringify(cache)}:{}),...(pp?{pp:JSON.stringify(pp)}:{})};let calls=0;
  class DT extends Date{constructor(...a){a.length?super(...a):super(now)}static now(){return +new Date(now)}}
  const ctx={console,Intl,Date:DT,setTimeout,clearTimeout,setInterval(){},AbortController,navigator:{},innerWidth:375,innerHeight:812,CSS:{escape:x=>x},matchMedia:()=>({matches:true}),addEventListener(){},document:{getElementById:el,querySelector:()=>null,addEventListener(){},querySelectorAll:()=>[]},
   localStorage:{getItem:k=>store[k]??null,setItem(k,v){store[k]=v}},
   fetch:async u=>{if(!u.startsWith('http'))return{ok:true,json:async()=>u==='lifts.json'?lifts:u==='resorts.json'?file(u).map((x,i)=>({...x,...(i?{}:{km,lf:km/4})})):file(u)};if(u.includes('osrm'))return{ok:true,json:async()=>osrm(u)};if(u.includes('google'))return{ok:true,text:async()=>''};calls++;if(!net)throw Error('offline');return{ok:true,json:async()=>file('resorts.json').map(()=>net)}}};
  vm.runInNewContext(src,ctx);await new Promise(r=>setTimeout(r,900));return{X:ctx.X,els,calls};
}
const days=n=>Array.from({length:10},(_,i)=>new Date(Date.UTC(2026,11,n+i)).toISOString().slice(0,10));
const net=(d)=>({daily:{time:d,snowfall_sum:[10,10,10,4,0,0,0,0,0,0],sunshine_duration:Array(10).fill(7*3600/2),wind_gusts_10m_max:Array(10).fill(50)}});
const wx=(d,at)=>({at:+new Date(at),days:d,weather:Object.fromEntries(file('resorts.json').map(r=>[r.id,{snow:[10,10,10,4,0,0,0,0,0,0],sun:Array(10).fill(3.5),gust:Array(10).fill(50)}])),av:{}});
const now='2026-12-20T18:00:00Z';
(async()=>{
  let r=await run({net:net(days(17)),now}); // a quarter more than the 10+10+10+4 forecast: over 30 cm = all 50 snow points, x0.8 with no base reported, x0.8 in half wind = 32, +12.5 sun +12.5 wind = 57
  assert.equal(r.X.score(r.X.R[0],3).v,57);assert.deepEqual(r.X.why(r.X.score(r.X.R[0],3)),['Powder day','+5 cm falling while you ski','Snowy and windy all day.']);assert.equal(r.X.why(r.X.score(r.X.R[0],3),[[4,4,0,20],[0,4,2,50]])[2],'Sunny morning, snowy and windy afternoon.');assert.equal(r.calls,6);{const m=r.X.merge([{d:'a',id:'x',rate:3},{fav:'x',on:1},{d:'a',id:'y',rate:5},{fav:'z',on:1},{fav:'x',on:0},{d:'b',id:'y',rate:2},{d:'b',id:'y',deleted:1}]);assert.deepEqual([JSON.stringify(m.rates),m.favs.join()],['[{"d":"a","id":"y","rate":5}]','z'])}assert.equal(r.X.fmtH(1.999),'2h');assert.equal(r.X.fmtH(2.25),'2h15');assert.ok(r.X.near(2.12)&&!r.X.near(2.13));
  r=await run({cache:wx(days(17),'2026-12-20T17:30:00Z'),now});assert.equal(r.calls,0);
  r=await run({cache:{...wx(days(17),'2026-12-20T17:30:00Z'),av:undefined},now});assert.equal(r.calls,8); // saved before the avalanche data: fetch again
  const h=Array(48).fill(0);h[9]=1;h[10]=2;h[17]=4;h[18]=8;h[33]=16;h[34]=32;const rs={top:2000,base:1000,elev:1500};assert.deepEqual(r.X.split({snowfall:h},rs),{am:[1,30],lift:[6,32]}); // 9am cut and 17h cut
  {const tp=Array(48).fill(-5);tp[10]=-1;tp[11]=-3;const o=r.X.split({snowfall:Array(48).fill(0),sunshine_duration:Array(48).fill(3600),wind_gusts_10m:Array(48).fill(20),temperature_2m:tp},rs);assert.deepEqual(o.hr[0][0],[1,0,20,-3,0]);assert.deepEqual(o.tr[0],[-5,-1])} // 9-11 block: full sun, mean temp; 9-17 range
  const rn=Array(48).fill(0);rn[12]=10;rn[30]=10;const fl=Array(48).fill(1000);fl[30]=2000;const g=Array(48).fill(10);g[3]=90;g[12]=40;
  assert.deepEqual(r.X.split({snowfall:Array(48).fill(0),rain:rn,freezing_level_height:fl,wind_gusts_10m:g},rs),{am:[0,9.1],lift:[7,0],rain:[0,10],rl:[[0,0],[10,0]],gust:[40,10],calm:[.97,1],hold:[0,0],sl:[700,700]}); // snow line 700: rain is snow; 1700: rain at mid, 30% of it snow on top; night gust ignored
  const m=wx(days(17),'2026-12-20T17:30:00Z');Object.assign(m.weather.limone,{am:[0,0,0,30,0,0,0,0,0,0],lift:[0,0,0,0,0,0,0,0,0,0]});r=await run({cache:m,now});assert.equal(r.X.score(r.X.R[0],3).v,57); // 30cm overnight = full snow points
  m.weather.limone.em=[0,0,0,1,0,0,0,0,0,0];m.weather.limone.es=[0,0,0,30,0,0,0,0,0,0];r=await run({cache:m,now});assert.ok(r.X.score(r.X.R[0],2).v<r.X.score(r.X.R[0],3).v);assert.equal(r.X.score(r.X.R[0],3).unsure,true); // big spread -> unsure
  m.weather.limone.em=Array(10).fill(null);r=await run({cache:m,now});assert.equal(r.X.score(r.X.R[0],3).v,57); // no ensemble day: no damping
  const c=wx(days(17),'2026-12-20T17:30:00Z');c.weather.limone.rain=[0,0,5,0,0,0,0,0,0,0];r=await run({cache:c,now});assert.ok(r.X.score(r.X.R[0],3).v<57); // rain yesterday: wet snow, older snow crusted
  r=await run({cache:wx(days(16),'2026-12-19T17:30:00Z'),now});assert.equal(r.calls,8);assert.match(r.els.status.textContent,/saved data/);assert.equal((r.els.cal.innerHTML.match(/class="day /g)).length,5);assert.doesNotMatch(r.els.cal.innerHTML,/>Today/);r=await run({cache:wx(days(16),'2026-12-19T17:30:00Z'),now:'2026-12-20T15:30:00Z'});assert.match(r.els.cal.innerHTML,/>Today/);assert.equal((r.els.cal.innerHTML.match(/class="day /g)).length,6); // after 17:00 in Italy the week starts tomorrow
  
  r=await run({cache:wx(days(1),'2026-12-04T10:00:00Z'),now});assert.equal(r.els.cal.innerHTML,'');assert.match(r.els.status.textContent,/Could not load/);
  r=await run({now});assert.match(r.els.status.textContent,/Could not load/);
  r=await run({net:net(days(18)),now:'2026-12-20T23:30:00Z'});assert.equal(r.X.today(),3);
  const b=wx(days(17),'2026-12-20T17:30:00Z');b.weather.limone.gust[3]=null;r=await run({cache:b,now});assert.equal(r.X.score(r.X.R[0],3),null);
  const L=(l,at='2026-12-20T08:00:00Z',s)=>({at,r:{limone:l},s:{limone:s}});  // day 3 = Sun; day 3 = Sun, day 4 = Mon
  r=await run({net:net(days(17)),now,lifts:L([0,20,'','2026-12-01'])});assert.equal(r.X.score(r.X.R[0],3),null); // closed: left out
  {const q=await run({net:net(days(17)),now,lifts:L(Object.assign(Array(13),[null,20,'','2026-12-22'],{12:'2026-12-24'}),'2026-12-10T08:00:00Z')});assert.deepStrictEqual([3,4,5,7,8].map(k=>q.X.score(q.X.R[0],k)?.lo),[undefined,undefined,null,null,undefined]);} // only the season is known, and an old report still knows it: shut before the 22nd and after the 24th
  r=await run({net:net(days(17)),now,lifts:L([15,20,1,'2026-12-01'],'2026-12-17T08:00:00Z')});assert.equal(r.X.score(r.X.R[0],3).lo,null);
  assert.match((await run({net:net(days(17)),now,pp:{max:5},lifts:L([15,20,1,'2026-12-01'])})).els.tb.innerHTML,/15\/20/);assert.doesNotMatch((await run({net:net(days(17)),now,pp:{max:1}})).els.tb.innerHTML,/data-id="limone"/); // All resorts hides resorts past max drive
  // station snow replaces the forecast when close by, counts half when far or when it missed most of the forecast; a thin base lowers the score
  const rp=(b,d24,good=1)=>L([15,20,'','2026-12-01',0,b],undefined,['2026-12-20T09:00',d24,d24,d24,b,1700,2,good,'X']);
  r=await run({net:net(days(17)),now,lifts:rp(110,30)});assert.equal(r.X.score(r.X.R[0],3).v,65);assert.equal(r.X.score(r.X.R[0],3).storm,42.5); // 30 overnight as measured; 0 on two days with 12.5 forecast may be wind: half of it
  r=await run({net:net(days(17)),now,lifts:rp(110,30,0)});assert.equal(r.X.score(r.X.R[0],3).storm,33.75);assert.equal(r.X.score(r.X.R[0],3).h24,21.25); // (30+12.5)/2, then half of 12.5 twice
  // the resort's own snowfall of that day lifts the figure halfway, another day's does not; the card shows it
  {const own=async(cm,d)=>{const l=rp(110,30);l.r.limone[6]=cm;l.r.limone[7]=d;const q=await run({net:net(days(17)),now,lifts:l});return[q.X.score(q.X.R[0],3).storm,/resort says, 20\/12/.test(q.X.info({r:q.X.R[0],d:{h:2}},q.X.score(q.X.R[0],3)))]};
   assert.deepEqual([await own(50,'2026-12-20'),(await own(20,'2026-12-20'))[0],(await own(200,'2026-12-20'))[0],(await own(50,'2026-12-10'))],[[52.5,true],42.5,57.5,[42.5,false]])}
  // near days: a quarter more than forecast; from 5 days out only 6 cm a day and what the ensemble confirms count in full, the rest a quarter; a station rise that no forecast saw hardly counts
  {const at=async(d,em,k,s)=>{const c=wx(days(17),'2026-12-20T17:30:00Z'),o=c.weather.limone;o.snow=Array(10).fill(0);o.snow[d]=26;if(em)o.em=o.snow.map(x=>x&&em);const q=await run({cache:c,now,lifts:s?rp(110,s):{}});return q.X.score(q.X.R[0],k).h24};
   assert.deepEqual([await at(4,0,5),await at(8,0,9),await at(8,16,9),await at(8,26,9),await at(6,0,3,5),await at(6,0,3,20)],[32.5,11,18.5,26,.75,8])}
  // thaw, then a night below -5: hard in the morning; 8 degrees after noon: slush
  {const tp=[...Array(24).fill(8),...Array(24).fill(-6)],o=r.X.split({snowfall:Array(48).fill(0),sunshine_duration:Array(48).fill(0),wind_gusts_10m:Array(48).fill(0),temperature_2m:tp},rs);assert.deepEqual([o.ice,o.slush],[[0,1],[1,0]]);
   const c=wx(days(17),'2026-12-20T17:30:00Z'),v=async(p)=>{Object.assign(c.weather.limone,{snow:Array(10).fill(0),ice:[],slush:[]},p);const q=await run({cache:c,now});return q.X.score(q.X.R[0],3)},a=await v({}),b=await v({ice:[0,0,0,1]});assert.ok(b.v<a.v&&(await v({slush:[0,0,0,1]})).v<a.v);assert.match(r.X.why(b)[1],/icy in the morning/)}
  // today's open lifts count for size, tomorrow halfway, later all of them; links to other areas add up to half
  {const q=await run({net:net(days(17)),now,km:40,lifts:L([2,10,'','2026-12-01'])}),b=q.X.R[0];assert.deepEqual([3,4,5].map(k=>+q.X.size(b,k,2).toFixed(1)),[2,6,10]);b.km=400;assert.equal(q.X.size(b,5,2),15);assert.equal(q.X.size({id:'x',km:12,lf:3},5,null),3)}
  // today's wind: a stronger gust measured close by pulls the forecast up halfway, a far one or a weaker one does not
  {const w=async g=>{const q=await run({net:net(days(17)),now,lifts:{...L([15,20,'','2026-12-01']),g:{limone:g}}});return q.X.score(q.X.R[0],3).g};assert.equal(await w([90,1700,2,'X']),70);assert.equal(await w([90,1700,12,'X']),50);assert.equal(await w([20,1700,2,'X']),50)}
  // size: a 10 km resort (~2 lifts) scores 60% of a 150 km one on a storm day, and loses more after dry days
  {const b=await run({net:net(days(17)),now}),s=await run({net:net(days(17)),now,km:10});assert.equal(s.X.score(s.X.R[0],3).v,34);assert.ok(s.X.score(s.X.R[0],5).v/b.X.score(b.X.R[0],5).v<0.6);}
  // get ready: leave time, lens by the light, skis by the snow, layers by the cold
  {const b={sl:2000,h24:0,snowDay:0,powder:0,g:20,tr:[-6,-2],hr:[[.9,0,20,-6,0],[.9,0,20,-4,0],[.8,0,20,-2,0],[.8,0,20,-3,0]],av:2},f=(o,d={h:2.85},now=null)=>Object.fromEntries(r.X.ready({...b,...o},d,now).map(x=>[x[0],x[1]]));
   assert.equal(JSON.stringify(f({})),JSON.stringify({clock:'Leave 05:35',coat:'Warm layer under the shell',gog:'Dark lens (S3)',ski:'Piste skis'}));
   assert.equal(f({},{h:2.5}).clock,'Leave 06:00');assert.equal(f({},{h:2,est:1}).clock,'Leave about 06:30');assert.equal(f({},{h:2},9).clock,'Leave now');assert.equal(f({},{h:2},12).clock,undefined);
   const p=f({powder:25,h24:20,sl:800,tr:[-14,-9],g:60,av:4,hr:[[0,3,60,-14,.6],[.1,2,60,-12,.5],[.9,0,20,-9,0],[.9,0,20,-9,0]]});assert.equal(p.ski,'Wide skis');assert.equal(p.gog,'Two lenses');assert.equal(p.car,'Snow on the road');assert.match(p.coat,/^Thick/);assert.ok(p.av);
   assert.equal(f({rain:true,tr:[1,6]}).coat,'Waterproof shell');assert.equal(f({hr:null,tr:null}).gog,undefined)}
  // typed address: from Monza's own spot, with OSRM's answer faked, the sum gives drive.json's Monza times back; a road over a shut pass goes round by a hub
  {const q=file('route.json'),nh=q.hubs,nr=q.ids.length,fake=f=>{let o=0;return u=>{const n=u.split('/').pop().split(';').length-1,a=Array.from({length:n},(_,k)=>f(o+k));o+=n;return{sources:[{distance:5}],durations:[[0,...a]]}}};
   const l=q.ids.indexOf('limone'),f=q.ids.indexOf('foppolo'),sm=q.pass.findIndex((p,k)=>Math.abs(q.p[nh+nr+k][0]-46.0475)<1e-6),x=q.pass[sm][nh+f];
   osrm=fake(i=>i<nh?1e6:i<nh+nr?6000:1e6);assert.ok(Math.abs((await r.X.trips(...q.at.Monza)).limone-6000*q.fix[l].Monza)<20);
   osrm=fake(i=>i<nh?3000:i===nh+f?x:i===nh+nr+sm?0:1e6);const got=(await r.X.trips(...q.at.Monza)).foppolo/q.fix[f].Monza,via=Math.min(...q.hub.map((h,k)=>q.pass[sm][k]<3060?1e9:3000+h[f]));assert.ok(x+600<via&&Math.abs(got-via)<20);
   {osrm=fake(i=>i<nh?3000:i===nh+f?x:i===nh+nr+sm?0:1e6);const v={};await r.X.trips(...q.at.Monza,v);assert.ok(v.foppolo?.length&&v.foppolo.every(k=>k<nh))}
   osrm=()=>({sources:[{distance:9000}],durations:[[0]]});await assert.rejects(r.X.trips(40,5),/road/);}
  // drive further: only one resort just past the 3h range got snow -> hint names it; map drawn, at most 10 ranked
  {const f=wx(days(17),'2026-12-20T17:30:00Z');for(const id in f.weather)f.weather[id].snow=Array(10).fill(0);
   let q=await run({cache:f,now});const i=q.X.R.findIndex((x,i)=>{const h=q.X.drive(i).h;return h>3.3&&h<3.6}),id=q.X.R[i].id;
   f.weather[id].am=[0,0,0,0,30,0,0,0,0,0];q=await run({cache:f,now});const u=q.X.further(q.X.scored(4,4.25));
   assert.equal(u.up.r.id,id);assert.match(q.els.max.style['--tr'],/^linear-gradient\(to right,var\(--g1\) -3\.125%.*var\(--g3\) 96\.875%/);assert.match(q.els.dm.innerHTML,/<svg/);assert.ok((q.els.dl.innerHTML.match(/class="rk"/g)||[]).length<=10);assert.match(q.els.marks.innerHTML,/>Score \d+ at ≈?\dh/);assert.doesNotMatch(q.els.marks.innerHTML,/➕/);assert.doesNotMatch(q.els.cal.innerHTML,/➕/);}
  r=await run({net:net(days(17)),now,lifts:rp(10,30)});assert.equal(r.X.score(r.X.R[0],3).v,49); // 10 cm base: 60% of the snow points only
  assert.deepEqual(r.X.split({snowfall:Array(48).fill(0),sunshine_duration:Array(48).fill(3600)},r.X.R[0]).sun,[8,8]); // sun 9-17 only
  {const z=Array(48).fill(0),c=Array(48).fill(100),sn=z.slice();for(let i=10;i<18;i++)sn[i]=2;const v=(h,e)=>r.X.split({snowfall:sn,cloud_cover_800hPa:c,...h},{top:2200,base:1600,elev:e}).fog;
   assert.deepEqual(v({},1900),[1,0.49]); // in cloud all day: whiteout while snowing, thick fog after
   assert.deepEqual(v({sunshine_duration:Array(48).fill(3600)},1900),[1,0.49]); // full cloud at every level: no sun is left of the model's
   assert.equal(v({},1500),undefined);} // 1500 m reads 850 hPa, not sent here
  for(const[d,l]of Object.entries({'2026-12-04':'Quiet','2026-12-08':'Packed','2026-12-12':'Busy','2026-12-21':'Quiet','2026-12-24':'Busy','2026-12-26':'Packed','2027-01-06':'Packed','2027-01-07':'Normal','2027-02-05':'Normal','2027-02-10':'Busy','2027-02-15':'Normal','2027-03-29':'Busy','2027-03-30':'Quiet','2027-03-20':'Busy','2028-04-17':'Busy'}))assert.equal(r.X.crowd(d)[0],l,d); // Easter 28 Mar 2027, 16 Apr 2028
  for(const[d,sun,snowDay,l]of[['2026-12-12',7,0,'Busy'],['2026-12-12',4,0,'Normal'],['2026-12-12',7,3,'Normal'],['2026-12-27',2,5,'Busy'],['2026-12-23',2,5,'Busy'],['2026-12-15',2,5,'Empty'],['2027-01-12',2,5,'Quiet']])assert.equal(r.X.crowd(d,{sun,snowDay})[0],l,d+' sun '+sun); // grey or snowy: one level down
  {const cr=async(rates,d='2026-12-12',id='livigno')=>(await run({cache:wx(days(17),'2026-12-20T17:30:00Z'),now,pp:{rates,out:[]}})).X.crowd(d,{sun:7,snowDay:0},id)[0],q=(crowd,d='2026-12-13',id='limone')=>({d,id,crowd,sun:7,sd:0});
   assert.equal(await cr([]),'Busy');assert.equal(await cr([q(3)]),'Busy');assert.equal(await cr([q(3),q(3,'2026-12-19')]),'Normal');assert.equal(await cr([q(1),q(1,'2026-12-19')]),'Packed'); // one near miss is not enough, two are
   assert.equal(await cr([q(5)]),'Normal');assert.equal(await cr([q(5)],'2026-12-15'),'Quiet');assert.equal(await cr([q(1,'2026-12-16'),q(1,'2026-12-17')],'2026-12-12'),'Busy'); // other resort, other kind of day: no effect
   assert.equal(await cr([q(1,'2026-12-16','livigno'),q(1,'2026-12-17','livigno')]),'Packed');assert.equal(await cr([{d:'2026-12-13',id:'livigno',rate:4}]),'Busy');} // same resort counts on any day; no crowd rating, no effect
  assert.match(r.els.cal.innerHTML,/Expected crowds: (Quiet|Empty), off-season weekday/);
  for(const[d,l]of Object.entries({'2026-12-07':'Packed','2026-12-09':'Quiet','2027-12-05':'Busy','2027-12-10':'Quiet','2028-12-09':'Packed','2028-12-10':'Packed'}))assert.equal(r.X.crowd(d)[0],l,d); // 8 December: Tuesday, Wednesday and Friday
  {const one=async(o,k=3)=>{const m=wx(days(17),'2026-12-20T17:30:00Z');Object.assign(m.weather.limone,o);const q=await run({cache:m,now});return q.X.score(q.X.R[0],k)},g=v=>Array(10).fill(v);
   assert.ok((await one({gust:g(180)})).v<=(await one({gust:g(60)})).v*.35); // a gale day is no ski day
   const dry={snow:g(0),am:g(0),lift:g(0),sun:g(7),gust:g(10)};assert.equal((await one({...dry,rain:g(9),rl:g([0,0])})).v,(await one({...dry,rain:g(0),rl:g([0,0])})).v); // rain only after 17: no effect
   assert.ok(Math.abs((await one({...dry,rl:g([.9,.9])})).v-(await one({...dry,rl:g([1.1,1.1])})).v)<=2); // no cliff at 1 mm
   const cold={am:[0,0,0,30,0,0,0,0,0,0],lift:g(0),tmax:g(0)};cold.tmax[2]=5;assert.ok((await one({...cold,amt:g(-8)})).v>(await one({...cold,amt:g(3)})).v); // cold powder after a warm afternoon stays powder
   const fut={am:[0,0,0,0,0,30,0,0,0,0],lift:g(0),snow:[0,0,0,0,30,1,0,0,0,0],em:[0,0,0,0,3,1,0,0,0,0]};assert.ok((await one(fut,5)).h24<23);} // one wet run is averaged with the ensemble over the 9-to-9 window
  r=await run({net:net(days(17)),now,lifts:L([0,20,1,'2026-12-01'])});assert.equal(r.X.score(r.X.R[0],3),null);assert.equal(r.X.score(r.X.R[0],4).lo,null); // 0 lifts today says nothing about tomorrow
  {const H={snowfall:Array(264).fill(1),temperature_2m:Array(264).fill(-2)},q=n=>Object.fromEntries(['time','a','b','c','d'].slice(0,n+1).map((k,i)=>[k,i?Array(264).fill(i===4?null:2):[]])),go=(n,o={})=>{const a={hourly:{...H,...o},daily:{snowfall_sum:Array(11).fill(9)}};r.X.six(a,q(n));return a},near=(x,y)=>assert.ok(Math.abs(x-y)<1e-9,x+' '+y);
   let a=go(4);near(a.hourly.snowfall[119],1.18);near(a.hourly.snowfall[120],1.36);near(a.daily.snowfall_sum[6],24*1.36); // 0.68 x 2 mm, half of it with the model's own up to tomorrow; a missing model is left out
   near(go(3,{temperature_2m:Array(264).fill(1)}).hourly.snowfall[200],.68);near(go(3,{temperature_2m:Array(264).fill(3)}).hourly.snowfall[200],0);near(go(3,{temperature_2m:Array(264).fill(-10)}).hourly.snowfall[200],1.904);assert.equal(go(2).hourly.snowfall[200],1)} // half at 1 degree, rain at 3, light at -10; two models are too few
  assert.equal(r.els.lst.hidden,true);r=await run({net:net(days(17)),now,lifts:L([15,20,1,'2026-12-01'],'2026-12-17T08:00:00Z')});assert.equal(r.els.lst.hidden,false);assert.match(r.els.lst.textContent,/Lift status unknown since 17 December/);
  r=await run({cache:wx(days(17),'2026-12-20T17:30:00Z'),now,pp:{rates:[null,{d:5,id:'livigno',rate:1}],out:{}}});assert.match(r.els.cal.innerHTML,/class="day /); // bad saved rows don't blank the page
  {const h=(...a)=>Array.from({length:24},(_,i)=>a[i-10]??10),sp=a=>r.X.split({snowfall:Array(24).fill(0),wind_gusts_10m:a},{top:2000,base:1000,elev:1650});assert.deepEqual(sp(h(120)).hold,[.13]);assert.deepEqual(sp(h(120,120,120,120,120,120,120,120)).hold,[1]);assert.deepEqual([20,50,100].map(r.X.real),[20,50,75]);assert.deepEqual([[8,1],[2,1],[8,0],[null,1]].map(q=>r.X.upTo(...q)),[17,0,0,0])} // one gusty hour is not a lost day, a full day is
  {const c=wx(days(17),'2026-12-20T17:30:00Z');Object.assign(c.weather.limone,{snow:Array(10).fill(0),sun:Array(10).fill(7),gust:Array(10).fill(80)});const q=await run({cache:c,now});assert.equal(q.X.why(q.X.score(q.X.R[0],3))[0],'Gusts 80 km/h');assert.equal(q.X.score(q.X.R.find(x=>x.shut),3),null);
   c.weather.limone.gust.fill(20);const z=await run({cache:c,now,lifts:rp(20,0)});assert.equal(z.X.score(z.X.R[0],3).v,50);assert.equal(z.X.why(z.X.score(z.X.R[0],3))[0],'Sunny groomers');} // calm sunny day, thin base: still 50, Good
  // map zoom: pins never cover each other, drift without jumping, and end on their true spots
  for(let g=0;g<r.X.R.length;g+=10){const rs=r.X.R.slice(g,g+10).map((r,n)=>({r,n,s:{v:50}}));let was,first,gap;
   for(let k=1;k<=12;k*=1.02){const{h,at}=r.X.pins(rs,k),z=+h.match(/viewBox="\S+ \S+ (\S+)/)[1]/600*(560/327),p=[...h.matchAll(/data-p="([^,]+),([^"]+)"/g)].map(m=>[+m[1],+m[2]]).reverse();assert.equal(p.length,rs.length);
    p.forEach((a,i)=>p.forEach((b,j)=>j>i&&assert.ok(Math.max(Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1]))>22*z,`pins ${i} ${j} overlap at ${k}`)));
    gap=p.reduce((s,a,i)=>s+Math.hypot(a[0]-at[i][0],a[1]-at[i][1]),0);first??=gap;if(was)p.forEach((a,i)=>{const d=Math.hypot(a[0]-was[i][0],a[1]-was[i][1])/z;J=Math.max(J,d)});was=p}
   assert.ok(gap<=first*.05+.1,`group ${g}: ${first} -> ${gap}`)}
  assert.ok(r.X.okRow({d:'2026-12-20',id:'limone',crowd:3})&&!r.X.okRow({d:'x',id:'limone'})&&!r.X.okRow({d:'2026-12-20',id:'limone',crowd:'a'})&&!r.X.okRow(null)); // a broken synced row must not break the page
  {const q=await run({cache:wx(days(17),'2026-12-20T17:30:00Z'),now}),l=q.X.list(3),top=q.X.scored(3,5).map(x=>x.r.id);assert.ok(l.length>20);assert.deepEqual(l.slice(0,10),top.slice(0,10))} // ties: same rank in All resorts as in Top resorts
  {const f=n=>Array(24).fill(n),sp=o=>r.X.split({snowfall:f(1),rain:f(2),freezing_level_height:f(1900),...o},{top:2000,base:1000,elev:1500});assert.equal(sp({six:1}).lift[0],8);assert.ok(sp({}).lift[0]>8); // six() already made snow of all of it: the rain is not added again
   assert.deepEqual([sp({wind_gusts_10m:f(null)}).gust[0],sp({sunshine_duration:f(null)}).sun[0]],[null,null]);const H=()=>({hourly:{snowfall:f(1),temperature_2m:f(-2)}});assert.equal(r.X.six(H(),{a:f(1),b:f(1),c:null}),false);assert.equal(r.X.six(H(),{a:f(1),b:f(1),c:f(1)}),true)}
  {const c=wx(days(17),'2026-12-20T09:30:00Z');Object.assign(c.weather.limone,{gust:Array(10).fill(80),hold:Array(10).fill(.13),calm:Array(10).fill(.8)});const e=r.X.R[0].elev,v=async g=>{const q=await run({cache:c,now:'2026-12-20T10:00:00Z',lifts:{at:'2026-12-20T09:00:00Z',r:{},g:{limone:[g,e,2,'x']}}});return q.X.score(q.X.R[0],3).v};assert.ok(Math.abs(await v(80)-await v(82))<=3)} // a gust a little over the forecast is a small change
  for(const[at,shut]of[['2027-04-20',0],['2027-07-15',1]]){const d=Array.from({length:10},(_,i)=>new Date(Date.parse(at)+(i-3)*864e5).toISOString().slice(0,10)),q=await run({cache:wx(d,at+'T09:30:00Z'),now:at+'T10:00:00Z',lifts:L([0,20,at,'2026-12-01'],at+'T08:00:00Z')});assert.equal(q.X.score(q.X.R[0],4)==null,!!shut,at)} // no last day given: shut in summer all the same
  {const s=(p,o={})=>r.X.ready({h24:0,snowDay:0,powder:p,storm:0,g:20,tr:[-2,6],...o},{h:2},null).map(x=>x[1]+x[2]).join();assert.match(s(7.6),/Leaving the pistes/);assert.doesNotMatch(s(0),/heavy|Leaving/);assert.match(s(0,{slush:.6}),/heavy/)}
  assert.ok(J<5,`a pin jumps ${J}px in one 2% step`);
  console.log('all logic checks passed');
})().catch(e=>{console.error(e);process.exit(1)});
