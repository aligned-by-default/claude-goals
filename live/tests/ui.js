const {chromium}=require(process.env.PWC||'playwright-core');
const B=process.env.BASE||'http://127.0.0.1:8090';const OUT=process.env.OUT||'/tmp/ui';
(async()=>{const fs=require('fs');fs.mkdirSync(OUT,{recursive:true});
const b=await chromium.launch({executablePath:process.env.CHROME,args:['--no-sandbox'].concat(process.env.RESOLVE?['--host-resolver-rules=MAP '+process.env.RESOLVE]:[])});
const p=await b.newPage({viewport:{width:1440,height:900}});const errs=[];p.on('pageerror',x=>errs.push(x.message));p.on('console',m=>{if(m.type()==='error')errs.push(m.text())});
const shot=async n=>{await p.screenshot({path:`${OUT}/${n}.png`});console.log('shot',n);};
const until=async(fn,ms=240000,arg)=>{const t=Date.now();while(Date.now()-t<ms){if(await p.evaluate(fn,arg).catch(()=>false))return true;await p.waitForTimeout(1500);}console.log('TIMEOUT',String(fn).slice(0,80));return false;};
await p.goto(B+'/?invite='+(process.env.INV||'t1'));await shot('01-landing');
await p.click('.goal button');await p.fill('#name','Alex Kim');await p.click('#go');
await p.waitForURL(/\/app(\.html)?$/);await p.waitForTimeout(2500);await shot('02-app');
// send prefilled ask
const ta=await p.$('#main textarea');console.log('prefill:',await ta.inputValue());
await ta.press('Enter');await p.waitForTimeout(1500);
await until(()=>!!document.querySelector('[data-lvop="freeze"]'));await p.waitForTimeout(1000);
await p.evaluate(()=>{const m=[...document.querySelectorAll('#msgs .msg')].pop();});
// open thread
await shot('03-asked');
await shot('04-spec');
await p.click('[data-lvop="freeze"]');
await until(()=>!!document.querySelector('[data-lvop="access"]'),300000);await p.waitForTimeout(800);await shot('05-plan');
// approve all, decline last with feedback
let n=await p.$$eval('[data-lvop="access"][data-ok="1"]',x=>x.length);console.log('access rows',n);
for(let i=0;i<n;i++){const bs=await p.$$('[data-lvop="access"][data-ok="1"]');if(!bs.length)break;await bs[0].click();await p.waitForTimeout(1200);}
await until(()=>!!document.querySelector('[data-lvop="week"]'),60000);await shot('06-approved');
await p.click('[data-lvop="week"]');
await until(()=>[...document.querySelectorAll('.msg')].some(m=>/Week 1\b/.test(m.textContent)&&/target/.test(m.textContent)),600000);await p.waitForTimeout(1500);
await shot('07-week1');
// approve any pending per-action approvals
const ap=await p.$$('[data-lvop="approval"][data-ok="1"]');console.log('pending approvals',ap.length);for(const a of ap){await a.click().catch(()=>{});await p.waitForTimeout(800);}
await p.evaluate(()=>{const x=document.querySelector('#panel .close, [data-act="close-panel"]');x&&x.click();});await p.waitForTimeout(500);await p.evaluate(()=>{const t=[...document.querySelectorAll('#main button, #main [role=tab]')].find(b=>/^\s*Goals/.test(b.textContent));t&&t.click();});await p.waitForTimeout(1200);await shot('07b-board');await p.click('[data-act="open-goals"]');await p.waitForTimeout(1500);await shot('08-goals-list');
await p.evaluate(()=>document.querySelector('#goals .gl2-r').click());await p.waitForTimeout(1500);await shot('09-goal-detail');
await p.evaluate(()=>document.querySelector('#goals [data-gact="openproj"]').click());await p.waitForTimeout(2500);
await p.evaluate(()=>document.querySelectorAll('#goals .lvp-tool').forEach((d,i)=>{if(i<2)d.open=true;}));await shot('10-project');
console.log('errors',JSON.stringify(errs.slice(0,10)));await b.close();})();
