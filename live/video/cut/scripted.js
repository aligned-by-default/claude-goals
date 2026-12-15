// Records the chosen beats of the scripted Q2 demo; writes marks.json with [start,end] ms per beat.
const {chromium}=require(process.env.PWC);const fs=require('fs');const path=require('path');
const D=__dirname;const OV=fs.readFileSync(D+'/overlay.js','utf8');
const CHS=[[1,0,3],[2,4,36],[3,37,40],[4,41,49],[5,50,50],[6,51,55],[7,56,57],[8,58,67],[9,68,70],[10,71,73],[11,74,77]];
const chOf=g=>CHS.find(c=>g>=c[1]&&g<=c[2]);
// beats: {name, from:g-1 jump target, steps:[{g, cap, dwell}]}
const BEATS=[
 {name:'title',card:['Claude Goals','Give Claude an outcome for the quarter, not a task.','Claude owns the work, asks before risky steps, and reports back in Slack.'],at:20,hold:5000},
 {name:'spec',from:20,steps:[
   {g:21,cap:'A team lead gives @Claude an outcome for the quarter.',dwell:2200},
   {g:22,cap:'Claude turns it into one number, with a cost estimate and guardrails.',dwell:4500},
   {g:23,cap:'The owner adjusts the spec in plain words.',dwell:2500},
   {g:24,cap:'Claude updates it; the owner accepts.',dwell:2200},
   {g:25,cap:'Frozen. Claude can’t redefine success mid-quarter.',dwell:3200}]},
 {name:'approvals',from:40,steps:[
   {g:41,cap:'Claude plans the work, then asks for access in one batched request.',dwell:3200},
   {g:46,jump:true,cap:'Owners approve their rows. Priya declines one, with a reason.',dwell:3000},
   {g:47,cap:'Claude reworks the plan instead of stalling.',dwell:3000},
   {g:49,jump:true,cap:'The cloud plan re-orders around her constraint.',dwell:2800}]},
 {name:'status',from:57,steps:[
   {g:58,cap:'Weeks pass. Status comes from the forecast, not from self-reporting.',dwell:3000},
   {g:59,cap:'At the current pace this goal misses, so it drops to yellow.',dwell:3200},
   {g:66,jump:true,cap:'Claude finds a better lever, and the goal climbs back to green.',dwell:3500}]},
 {name:'checker',from:67,steps:[
   {g:68,cap:'A shortcut would hit the number without fixing the problem.',dwell:3200},
   {g:69,cap:'The Integrity Checker blocks it, citing the team’s values.',dwell:3500}]},
 {name:'score',from:74,steps:[
   {g:75,cap:'Quarter close: the scorecard, with what carries into Q3.',dwell:2500},
   {g:76,cap:'5 of 6 goals hit. Zero guardrail breaches.',dwell:3500}]},
];
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME,args:['--no-sandbox']});
 const ctx=await b.newContext({viewport:{width:1440,height:900},recordVideo:{dir:D+'/raw-scripted',size:{width:1440,height:900}}});
 const T0=Date.now();const p=await ctx.newPage();const errs=[];p.on('pageerror',x=>errs.push(x.message));
 const t=()=>Date.now()-T0;
 await p.goto('file://'+process.env.REC);await p.fill('#arr-name','Alex Kim');await p.click('#arr-go');await p.waitForTimeout(1500);
 await p.evaluate(OV);await p.addStyleTag({content:'#vcap{display:none!important}'});
 const caps=[];const setCap=async c=>{caps.push({t:t(),c:c||null});await p.evaluate(c=>__ov.cap(c),c||null);};
 const st=()=>p.evaluate(()=>{const R=window.__RUN;return R?{cur:R.cur,w:R.waiting,a:R.active}:null;});
 const waitAt=async g=>{for(let k=0;k<900;k++){const s=await st();if(s&&s.cur===g&&s.w)return true;await p.waitForTimeout(100);}console.log('TIMEOUT at',g);return false;};
 const jump=async g=>{let s=await st();if(!s||!s.a){await p.evaluate(()=>document.querySelector('#q2-strip [data-q2nav="next"]').click());await waitAt(0);s=await st();}
   const c=chOf(g),cc=chOf(s.cur);if(c[0]!==cc[0]||s.cur>g){await p.evaluate(ch=>document.querySelector(`[data-q2ch="${ch}"]`).click(),c[0]);await waitAt(c[1]);}
   if((await st()).cur!==g){await p.evaluate(g=>document.querySelector(`#q2-strip [data-q2sec="${g}"]`).click(),g);await waitAt(g);}
   await p.waitForTimeout(400);};
 const next=async g=>{await p.evaluate(()=>document.querySelector('#q2-strip [data-q2nav="next"]').click());await waitAt(g);};
 const marks=[];
 for(const B of BEATS){
   if(B.card){await jump(B.at);await p.evaluate(c=>__ov.card(...c),B.card);await p.waitForTimeout(700);const s0=t();await p.waitForTimeout(B.hold);marks.push({name:B.name,s:s0,e:t()});await p.evaluate(()=>__ov.card());await p.waitForTimeout(600);continue;}
   await setCap(null);await jump(B.from);
   const parts=[];let s0=null;
   for(const S of B.steps){
     if(S.jump){if(s0!=null)parts.push({s:s0,e:t()});await setCap(null);await jump(S.g-1);s0=null;}
     if(s0==null){await setCap(S.cap);await p.waitForTimeout(500);s0=t();}else await setCap(S.cap);
     await next(S.g);await setCap(S.cap);await p.waitForTimeout(S.dwell);
   }
   parts.push({s:s0,e:t()});marks.push({name:B.name,parts});console.log(B.name,JSON.stringify(parts));
 }
 await setCap(null);await p.evaluate(()=>{__ov.card('Claude Goals','Outcomes in, results out, with people in control.','Metric specs you freeze · batched approvals · status from forecasts · an independent integrity check');});
 await p.waitForTimeout(800);const e0=t();await p.waitForTimeout(5000);marks.push({name:'end',s:e0,e:t()});
 fs.writeFileSync(D+'/marks-scripted.json',JSON.stringify(marks,null,1));fs.writeFileSync(D+'/caps-scripted.json',JSON.stringify(caps,null,1));
 console.log('errors',JSON.stringify(errs));await ctx.close();await b.close();
})();
