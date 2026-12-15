// Records the live-product beat on the deployed site (pinned DNS); writes marks-live.json
const {chromium}=require(process.env.PWC);const fs=require('fs');const D=__dirname;const OV=fs.readFileSync(D+'/overlay.js','utf8');
const H=process.env.HOST,IP=process.env.IP;
(async()=>{
 const b=await chromium.launch({executablePath:process.env.CHROME,args:['--no-sandbox','--host-resolver-rules=MAP '+H+' '+IP]});
 const ctx=await b.newContext({viewport:{width:1440,height:900},recordVideo:{dir:D+'/raw-live',size:{width:1440,height:900}}});
 await ctx.addCookies([{name:'gl_inv',value:process.env.INV,domain:H,path:'/'},{name:'gl_ws',value:process.env.WS,domain:H,path:'/'}]);
 const T0=Date.now();const t=()=>Date.now()-T0;const p=await ctx.newPage();const errs=[];p.on('pageerror',x=>errs.push(x.message));
 const cap=c=>p.evaluate(c=>__ov.cap(c),c);
 await p.goto('https://'+H+'/app');await p.waitForTimeout(3500);await p.evaluate(OV);
 const marks=[];
 // 1. live thread
 await p.evaluate(()=>{__ov.card('Live prototype','This part is real: Claude runs on a simulated company’s data.','Real SQL warehouse · real tool calls · fake company');});
 await p.waitForTimeout(700);let s=t();await p.waitForTimeout(3500);marks.push({name:'live-card',s,e:t()});
 await p.evaluate(()=>__ov.card());await p.waitForTimeout(500);
 await p.evaluate(()=>document.querySelector('[data-lvop="open"]').click());await p.waitForTimeout(1500);
 await cap('A goal in the live product: real spec, real plan, real weekly status.');s=t();
 await p.evaluate(()=>{const sc=document.querySelector('#panel .p-body, #panel [class*=scroll]')||document.querySelector('#panel');});
 await p.waitForTimeout(3500);
 // 2. ask a question
 await cap('Ask in the thread. Claude answers live, from the warehouse.');
 const ta=await p.$('#panel textarea');await ta.click();await ta.type('@Claude which flaky tests are still failing, and why?',{delay:35});
 await p.waitForTimeout(400);await ta.press('Enter');
 const w0=t();
 for(let k=0;k<120;k++){await p.waitForTimeout(500);const done=await p.evaluate(()=>{const ms=[...document.querySelectorAll('#panel .msg')];const last=ms[ms.length-1];return last&&/Claude/.test(last.textContent)&&!last.querySelector('.thinking')&&!/which flaky tests/.test(last.textContent);});if(done)break;}
 const w1=t();await p.waitForTimeout(4500);marks.push({name:'live-thread',s,e:t(),fast:[w0+1200,w1-300]});
 // 3. Claude Goals -> goal -> project
 await p.evaluate(()=>{const x=document.querySelector('[data-act="close-panel"]');x&&x.click();});await p.waitForTimeout(500);
 await p.evaluate(()=>{const tb=[...document.querySelectorAll('#main button,#main [role=tab]')].find(b=>/^\s*Goals/.test(b.textContent));tb&&tb.click();});await p.waitForTimeout(1000);
 await p.evaluate(()=>document.querySelector('[data-act="open-goals"]').click());await p.waitForTimeout(800);await p.evaluate(OV);
 await p.evaluate(()=>document.querySelector('#goals .gl2-r').click());await p.waitForTimeout(1200);
 await cap('In Claude Goals: one metric, its guardrails, and the projects that move it.');s=t();await p.waitForTimeout(4000);
 await p.evaluate(()=>document.querySelector('#goals [data-gact="openproj"]').click());await p.waitForTimeout(2200);
 await cap('Each project is a Claude Project: every query and tool call is inspectable.');
 await p.evaluate(()=>{const sc=document.querySelector('#lvp-scroll');if(sc)sc.scrollTop=0;const ds=[...document.querySelectorAll('#goals .lvp-tool')];ds.slice(0,2).forEach(d=>d.open=true);});
 await p.waitForTimeout(3000);
 for(let k=0;k<6;k++){await p.evaluate(()=>{const sc=document.querySelector('#lvp-scroll');if(sc)sc.scrollBy({top:160,behavior:'smooth'});});await p.waitForTimeout(700);}
 await p.waitForTimeout(1500);marks.push({name:'live-goals',s,e:t()});
 fs.writeFileSync(D+'/marks-live.json',JSON.stringify(marks,null,1));console.log(JSON.stringify(marks),'errors',JSON.stringify(errs));
 await ctx.close();await b.close();
})();
