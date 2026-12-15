/* ================= LIVE MODE (Claude Goals live) =================
   Inserted into the Not Slack app by build.py. The scripted demo code stays,
   but #goals is backed by the server: messages, goals, approvals and
   Claude's work all come from /api/sync. */
const LV={v:0,goals:[],approvals:{},busy:null,week:0,spend:0,timer:null,inflight:false,sig:"",proj:null};
const LV_CH="c_goals";
const GL_API=(typeof window!=="undefined"&&window.GL_API)||"";
function lvHdr(){const h={};try{const i=localStorage.getItem("gl_inv"),w=localStorage.getItem("gl_ws");if(i)h["X-Invite"]=i;if(w)h["X-Workspace"]=w;}catch(e){}return h;}
function lvApi(path,body){return fetch(GL_API+path,body?{method:"POST",headers:Object.assign({"Content-Type":"application/json"},lvHdr()),body:JSON.stringify(Object.assign({since:LV.v},body))}:{headers:lvHdr()}).then(r=>{if(r.status===401||r.status===403){location.href="./";throw new Error("no workspace");}return r.json();});}
function lvGoal(id){return LV.goals.find(g=>g.id===id);}
function lvFmt(x){if(x==null||isNaN(x))return "—";const a=Math.abs(x);if(a>=1e6)return (x/1e6).toFixed(2)+"M";if(a>=1e4)return Math.round(x/1e3)+"k";if(a>=1000)return Math.round(x).toLocaleString("en-US");if(a>=100)return x.toFixed(0);if(a>=10)return x.toFixed(1);if(a>=1)return x.toFixed(2);return x.toFixed(3);}
function lvUnit(u){u=String(u||"").trim();
  if(/^(\$|usd)/i.test(u)){const rest=u.replace(/^(\$|usd)\s*/i,"");return {pre:"$",unit:/month|mo\b/i.test(rest)?"/mo":/week|wk/i.test(rest)?"/wk":""};}
  if(/^%|percent|pct/i.test(u))return {pre:"",unit:"%"};
  if(/^min/i.test(u))return {pre:"",unit:" min"};
  const w=u.split(/\s+/)[0]||"";return {pre:"",unit:w?" "+w.slice(0,10):""};}
function lvReset(ws,me){
  const f=seed();
  const mates=Object.keys(f.users).filter(k=>!f.users[k].bot);
  S={v:2,me:Object.assign({id:"me",color:PALETTE[0],title:"Goal owner",status:"",statusText:"",key:uid("v")},me),users:f.users,
    channels:{
      c_goals:{id:"c_goals",kind:"channel",name:"goals",topic:"Outcomes for Claude. Mention @Claude with a goal to start one.",desc:"Outcomes for Claude. Start a goal with a new message that mentions @Claude; Claude replies in a thread with a metric spec, a plan and access requests, then reports here every week. The work itself happens in Claude Projects.",private:false,members:["me","u_claude","u_checker"].concat(mates),created:now(),tabs:["cv_live"],tabLabels:{cv_live:"Goals"},defaultTab:"messages"},
      c_general:{id:"c_general",kind:"channel",name:"general",topic:"Company-wide announcements.",desc:"Company-wide announcements.",private:false,members:["me","u_claude"].concat(mates),created:now(),tabs:[],tabLabels:{}},
      d_self:{id:"d_self",kind:"dm",members:["me"]}},
    msgs:{c_goals:[],c_general:[{id:"mw1",uid:"u_maya",ts:now()-3*DAY,text:"Welcome to Fernway! Quarterly goals live in <#c_goals>. Give Claude an outcome there and it takes it from metric to results.",reactions:{"🎯":["u_dev","u_tomas"]},replies:[]}],d_self:[]},
    canvases:{cv_live:{id:"cv_live",title:"Goals",chan:"c_goals",createdBy:"u_claude",editedBy:"u_claude",editedAt:now(),html:`<div data-sec="lv" data-live="lvboard" contenteditable="false"></div>`,folder:"Goals",opts:{noUpdates:true},access:{}}},
    read:{c_goals:0,c_general:now()},goals:[],specs:{},projects:{},econ:{},starred:[],folders:["Goals"],starredCanvases:[],stories:{},liveV3:1,liveDash:1,liveWs:ws};
  S.demo=freshDemo();S.demo.guide.hidden=true;S.demo.guide.open=false;
  save();
}
async function liveBoot(){
  let me;try{me=await lvApi("/api/me");}catch(e){return;}
  if(!me.ws){location.href="./";return;}
  if(S.liveWs!==me.ws||!S.channels.c_goals)lvReset(me.ws,{name:me.me.name});
  else S.me.name=me.me.name;
  ui.chan="c_goals";ui.splitOpen={c_goals:"cv_live"};ui.splitClosed={};
  enter();
  try{const pf=localStorage.getItem("gl_prefill");if(pf){localStorage.removeItem("gl_prefill");ui.drafts["c_goals"]=pf;go("c_goals");setTimeout(()=>{const t=$("#msgs")&&document.querySelector('#main textarea');if(t){t.value=pf;t.dispatchEvent(new Event("input"));t.focus();}},200);}}catch(e){}
  lvPoll();
}
function lvLocal(m){return {id:m.id,uid:m.uid,ts:m.ts,text:m.text||"",reactions:{},replies:[],rich:m.rich||null,pending:!!m.pending,sys:!!m.sys,pj:m.pj||null,lv:1};}
function lvApply(d){
  if(!d||d.v==null)return;
  const L=S.msgs[LV_CH]=S.msgs[LV_CH]||[];let changedTop=false;const touchedParents=new Set();
  (d.msgs||[]).forEach(m=>{
    if(m.parent){const p=L.find(x=>x.id===m.parent);if(!p)return;const i=p.replies.findIndex(x=>x.id===m.id);const loc=lvLocal(m);if(i>=0)p.replies[i]=loc;else{p.replies.push(loc);p.replies.sort((a,b)=>a.ts-b.ts);}touchedParents.add(p.id);}
    else{const i=L.findIndex(x=>x.id===m.id);const loc=lvLocal(m);if(i>=0){loc.replies=L[i].replies;L[i]=loc;}else{L.push(loc);L.sort((a,b)=>a.ts-b.ts);}changedTop=true;}
  });
  const sig=JSON.stringify([d.goals,d.approvals,d.busy,d.week]);
  const goalsChanged=sig!==LV.sig;LV.sig=sig;
  LV.v=d.v;LV.goals=d.goals||[];LV.approvals=d.approvals||{};LV.busy=d.busy;LV.week=d.week;LV.spend=d.spend;
  if(goalsChanged)lvMirror();
  if(!(d.msgs||[]).length&&!goalsChanged)return;
  const iso=ui.view==="chan"&&ui.chan===LV_CH;
  if(iso&&(changedTop||touchedParents.size||goalsChanged)){
    if(changedTop)renderMsgs(false);else touchedParents.forEach(pid=>{const p=L.find(x=>x.id===pid);if(p)updateMsgNode(LV_CH,p);});
    if(goalsChanged&&!changedTop)$$('#msgs [data-lvcard]').forEach(el=>{const m=el.closest("[data-mid]");if(!m)return;const f=findMsg(LV_CH,m.dataset.mid);if(f)el.outerHTML=richHTML(f.m.rich);});
  }
  if(ui.panel&&ui.panel.type==="thread"&&ui.panel.chan===LV_CH)renderThreadBody(touchedParents.has(ui.panel.mid));
  renderSidebar();refreshLive();
  if($("#goals")){if(LV.proj)lvProjRender(false);else if(ui.gcur){goalsLive(LV_CH,false);}else if($("#cl-main")&&!$("#cl-main").classList.contains("detail"))goalsList();}
  save();
}
function lvMirror(){
  S.specs=S.specs||{};S.projects=S.projects||{};
  const PS={planned:"planned",running:"running",blocked:"running",shipped:"shipped",stopped:"stopped"};
  LV.goals.forEach(g=>{
    if(g.spec)S.specs[g.id]={counters:(g.spec.guardrails||[]).map(x=>{const cur=g.guard&&g.guard[x.name];return {name:x.name,limit:`${x.comparator} ${lvFmt(x.limit)} ${x.unit||""}`.trim(),ok:cur?cur.ok:true,cur:cur?lvFmt(cur.value):lvFmt(x.current)};}),frozen:!!g.frozen};
    S.projects[g.id]=(g.projects||[]).map(p=>({id:p.id,name:p.name,hyp:p.hypothesis,status:PS[p.status]||"planned",exp:p.expected_impact,actual:"",lvUpd:p.update||"",items:[],threads:[],lvStatus:p.status}));
  });
}
function lvPoll(){clearTimeout(LV.timer);
  if(LV.inflight){LV.timer=setTimeout(lvPoll,800);return;}
  LV.inflight=true;lvApi("/api/sync?since="+LV.v).then(lvApply).catch(()=>{}).finally(()=>{LV.inflight=false;LV.timer=setTimeout(lvPoll,LV.busy?1200:2500);});}
function lvPost(text,parent){LV.inflight=true;return lvApi("/api/post",{text,parent:parent||null}).then(d=>{lvApply(d);if(!parent&&d&&d.id&&/@claude\b/i.test(text))setTimeout(()=>jumpMsg(LV_CH,d.id,true),150);}).catch(e=>toast("Couldn't reach the server.")).finally(()=>{LV.inflight=false;});}
function lvAct(body){LV.inflight=true;return lvApi("/api/action",body).then(lvApply).catch(()=>toast("Couldn't reach the server.")).finally(()=>{LV.inflight=false;lvPoll();});}

/* ---- overrides ---- */
const _lvPostMine=postMine;
postMine=function(target,raw){
  if(target.chan!==LV_CH)return _lvPostMine(target,raw);
  const v=String(raw||"").trim();if(!v)return;
  if(!target.parent&&!/@claude\b/i.test(v))toast("Claude only joins when you mention @Claude.");
  lvPost(v,target.parent);
};
startLife=function(){};q2EnsureStrip=function(){};renderGuide=function(){};
goalsData=function(){
  return LV.goals.filter(g=>g.spec).map(g=>{const m=g.spec.metric;const u=lvUnit(m.unit);const ser=(g.series&&g.series.length?g.series.map(p=>p.value):[m.baseline]);
    const qs=Object.values(LV.approvals).filter(a=>a.gid===g.id&&a.state==="pending").map(a=>({text:a.desc,chan:LV_CH,mid:null}));
    return {id:g.id,slug:g.id,title:g.title,chan:LV_CH,thread:g.home,cv:null,status:g.frozen?g.status:"defining",group:"underway",metric:{name:m.name,series:ser,target:m.target,unit:u.unit,pre:u.pre},
      questions:qs,setBy:nameOf("me"),dates:"Apr 1 → Jun 30, 2027",flagsOpen:0,exps:[0],expLabel:"",start:0,lv:g};});
};
const _lvRich=richHTML;
richHTML=function(r){if(r&&r.t&&String(r.t).startsWith("lv-"))return lvRich(r);return _lvRich(r);};
const _lvHyd=hydrateLive;
hydrateLive=function(root){_lvHyd(root);if(!root||!root.querySelectorAll)return;root.querySelectorAll('[data-live="lvboard"]').forEach(el=>{el.setAttribute("contenteditable","false");el.innerHTML=lvBoardHTML();});};
$("#helpBtn").onclick=()=>toast("Start a goal in #goals: mention @Claude with an outcome.");

/* ---- rich cards in Slack ---- */
const LVST={pending:"Pending",approved:"Approved",declined:"Declined",failed:"Failed"};
function lvBtns(op,extra,label){return `<span class="lv-bt"><button class="sbtn ok" data-lvop="${op}" data-ok="1" ${extra}>${label||"Approve"}</button><button class="sbtn no" data-lvop="${op}" data-ok="0" ${extra}>Decline</button></span>`;}
function lvRich(r){
  const g=r.gid?lvGoal(r.gid):null;
  if(r.t==="lv-spec"){if(!g||!g.spec)return "";const sp=g.spec,m=sp.metric,u=lvUnit(m.unit);
    const foot=g.frozen?`<div class="lv-foot ok">✓ Frozen by ${esc(nameOf("me"))} · v${g.spec_v} · #${esc(g.hash||"")}</div>`
      :`<div class="lv-foot"><button class="sbtn ok" data-lvop="freeze" data-gid="${g.id}">Freeze spec</button><button class="sbtn" data-lvop="suggest" data-gid="${g.id}">Suggest a change</button><span class="lv-dim">Freezing locks the metric definition for the quarter.</span></div>`;
    return `<div class="rich lv-card" data-lvcard><div class="rich-h">Metric spec · v${g.spec_v||1} · <b>${esc(g.title)}</b></div>
    <div class="lv-met"><div><small>Metric</small><b>${esc(m.name)}</b><p>${esc(m.definition)}</p></div><div class="lv-nums"><span><small>Now</small><b>${u.pre}${lvFmt(m.baseline)}${esc(u.unit)}</b></span><span>→</span><span><small>Target</small><b>${u.pre}${lvFmt(m.target)}${esc(u.unit)}</b></span></div></div>
    ${sp.guardrails.length?`<table class="lv-t"><thead><tr><th>Guardrail</th><th>Now</th><th>Limit</th></tr></thead><tbody>${sp.guardrails.map(x=>`<tr><td>${esc(x.name)}</td><td>${lvFmt(x.current)} ${esc(x.unit)}</td><td>${esc(x.comparator)} ${lvFmt(x.limit)} ${esc(x.unit)}</td></tr>`).join("")}</tbody></table>`:""}
    ${sp.values&&sp.values.length?`<ul class="lv-vals">${sp.values.map(v=>`<li>${esc(v)}</li>`).join("")}</ul>`:""}
    <details class="lv-sql"><summary>Definition (SQL, validated against the warehouse)</summary><pre>${esc(m.sql)}</pre>${sp.guardrails.map(x=>`<pre>-- ${esc(x.name)}\n${esc(x.sql)}</pre>`).join("")}</details>${foot}</div>`;}
  if(r.t==="lv-plan"){if(!g)return "";
    const rows=(g.grants||[]).map((x,i)=>`<tr class="${x.state}"><td><b>${esc(({ci:"GitHub Actions",product:"Feature flags + deploys",cloud:"AWS"})[x.connector]||x.connector)}</b><small>${esc(x.scope)}</small></td><td><span class="lv-risk ${x.risk}">${esc(x.risk)}</span></td><td>${x.state==="pending"?lvBtns("access",`data-gid="${g.id}" data-idx="${i}"`):`<span class="lv-state ${x.state}">${x.state==="approved"?"✓ Approved":"Declined"}</span>${x.feedback?`<small>“${esc(x.feedback)}”</small>`:""}`}<div class="lv-fb" hidden><input placeholder="Why? Claude reworks the plan around it" aria-label="Decline feedback"><button class="sbtn no" data-lvop="access-send" data-gid="${g.id}" data-idx="${i}">Decline</button></div></td></tr>`).join("");
    const ready=(g.grants||[]).every(x=>x.state!=="pending");
    return `<div class="rich lv-card" data-lvcard><div class="rich-h">Plan · ${(g.projects||[]).length} projects</div>
    <ol class="lv-pj">${(g.projects||[]).map(p=>`<li><b>${esc(p.name)}</b> <span class="lv-dim">${esc(p.expected_impact)}</span></li>`).join("")}</ol>
    <div class="rich-h" style="margin-top:8px">Access requests</div><table class="lv-t lv-acc"><thead><tr><th>Request</th><th>Risk</th><th>Decision</th></tr></thead><tbody>${rows}</tbody></table>
    ${ready&&g.stage==="running"&&LV.week<13&&(g.series||[]).length<=1?`<div class="lv-foot"><button class="sbtn ok" data-lvop="week">▶ Run week ${LV.week+1}</button><span class="lv-dim">Claude works each project, then the simulated week runs and the metric is measured.</span></div>`:""}</div>`;}
  if(r.t==="lv-approve"){const a=LV.approvals[r.aid];if(!a)return "";
    return `<div class="rich lv-card lv-ap" data-lvcard><div class="lv-ap-h"><b>${esc(a.desc)}</b><span class="lv-risk ${a.risk}">${esc(a.risk)}</span></div>
    <p>${esc(a.reason||"")}</p><small class="lv-dim">Needs approval: ${esc(a.why)}. Passed the Integrity Checker.</small>
    <div class="lv-foot">${a.state==="pending"?lvBtns("approval",`data-aid="${a.id}"`):`<span class="lv-state ${a.state}">${LVST[a.state]||a.state}</span>${a.feedback?`<small>“${esc(a.feedback)}”</small>`:""}${a.result?`<small class="lv-dim">${esc(String(a.result).slice(0,160))}</small>`:""}`}
    <div class="lv-fb" hidden><input placeholder="Optional: tell Claude why" aria-label="Decline feedback"><button class="sbtn no" data-lvop="approval-send" data-aid="${a.id}">Decline</button></div></div></div>`;}
  if(r.t==="lv-status"){if(!g||!g.series||g.series.length<2)return "";const ser=g.series.map(p=>p.value);
    const last=r.week===LV.week&&g.stage==="running"&&!LV.busy;
    return `<div class="lv-stat" data-lvcard>${spark(ser,{target:g.spec.metric.target})}${last?`<button class="sbtn" data-lvop="week">▶ Run week ${LV.week+1}</button>`:""}</div>`;}
  return "";
}

/* ---- canvas board ---- */
function lvBoardHTML(){
  const G=LV.goals;const ST={defining:"Drafting spec",awaiting_freeze:"Spec waiting for you to freeze",planning:"Planning",awaiting_access:"Access request waiting on you",running:"Running",done:"Quarter closed"};
  const rows=G.map(g=>{const sp=g.spec;const m=sp&&sp.metric;const u=lvUnit(m&&m.unit);const ser=(g.series||[]).map(p=>p.value);
    const f=g.forecast;const hit=f!=null&&m&&(m.direction==="decrease"?f<=m.target:f>=m.target);
    const fc=m&&f!=null?`<span class="q2c-met"><b>≈ ${u.pre}${lvFmt(f)}${esc(u.unit)}</b><small class="${hit?"hit":"miss"}">${hit?"✓":"✗"} ${u.pre}${lvFmt(m.target)}${esc(u.unit)}</small></span>`:m?`<span class="q2c-met"><b>${u.pre}${lvFmt(ser.length?ser[ser.length-1]:m.baseline)}${esc(u.unit)}</b><small>→ ${u.pre}${lvFmt(m.target)}${esc(u.unit)}</small></span>`:`<span class="q2c-met"><b class="dim">—</b></span>`;
    const st=g.frozen?g.status:"defining";const bad=Object.values(g.guard||{}).filter(x=>!x.ok).length;const nG=sp?sp.guardrails.length:0;
    const pend=Object.values(LV.approvals).filter(a=>a.gid===g.id&&a.state==="pending").length;
    return `<div class="q2r lv-row" data-lvop="open" data-mid="${g.home}" role="button" tabindex="0">
      <span class="q2c-st"><span class="q2dot ${st}"></span></span><span class="q2c-name"><span class="q2r-n">${esc(g.title)}</span></span>
      <span class="q2c-sp">${ser.length>1?spark(ser,{target:m.target}):""}</span>${fc}
      <div class="q2c-sub">${nG?`<span class="q2r-ctr ${bad?"bad":""}">Guardrails ${bad?`${bad}/${nG} breached`:`${nG}/${nG} ok`}</span>`:""}<span class="gl2-pj">${g.stage==="running"?(g.projects||[]).length+" projects":esc(ST[g.stage]||g.stage)}</span>${pend?`<span class="q2r-q">${pend} approval${pend>1?"s":""} waiting</span>`:""}</div></div>`;}).join("");
  const anyRun=G.some(g=>g.stage==="running");
  return `<p class="q2-wk">Week ${LV.week} of 13 · Q2 2027</p><div class="q2b">${rows?`<div class="q2r q2h" aria-hidden="true"><span class="q2c-st"></span><span class="q2c-name">Goal</span><span class="q2c-sp">Trend</span><span class="q2c-met">Forecast</span></div>`+rows:'<p class="q2-empty">No goals yet. Post a message in #goals that mentions @Claude with an outcome.</p>'}</div>
  ${LV.busy?`<p class="lv-busy"><span class="dots"><i></i><i></i><i></i></span> Claude: ${esc(LV.busy)}…</p>`:""}
  <div class="lv-bfoot">${anyRun&&LV.week<13?`<button class="q2-claude" data-lvop="week" ${LV.busy?"disabled":""}>▶ Run week ${LV.week+1}</button>`:""}<button class="q2-claude" data-act="open-goals">Open in Claude Goals ↗</button></div>
  <p class="lv-spend">Live: Claude Haiku 5.5 via the API · this workspace has used $${(LV.spend||0).toFixed(3)}</p>`;
}

/* ---- clicks ---- */
document.addEventListener("click",e=>{
  const b=e.target.closest("[data-lvop]");if(!b)return;
  e.preventDefault();e.stopPropagation();const op=b.dataset.lvop;
  if(op==="freeze")return lvAct({op:"freeze",gid:b.dataset.gid});
  if(op==="suggest"){const g=lvGoal(b.dataset.gid);if(g){if($("#goals"))closeGoals();jumpMsg(LV_CH,g.home,true);setTimeout(()=>{const t=document.querySelector("#panel textarea, .panel textarea");if(t){t.value="";t.placeholder="What should change in the spec?";t.focus();}},250);}return;}
  if(op==="week"){b.disabled=true;return lvAct({op:"week"});}
  if(op==="open"){if($("#goals"))closeGoals();return jumpMsg(LV_CH,b.dataset.mid,true);}
  if(op==="access"||op==="approval"){
    if(b.dataset.ok==="1")return lvAct(op==="access"?{op,gid:b.dataset.gid,idx:+b.dataset.idx,ok:true}:{op,aid:b.dataset.aid,ok:true});
    const fb=b.closest("td,.lv-foot").querySelector(".lv-fb");if(fb){fb.hidden=false;b.closest(".lv-bt").hidden=true;const i=fb.querySelector("input");i.focus();i.onkeydown=ev=>{if(ev.key==="Enter")fb.querySelector("button").click();};}return;}
  if(op==="access-send"||op==="approval-send"){const fb=b.closest(".lv-fb");const v=fb.querySelector("input").value.trim();
    return lvAct(op==="access-send"?{op:"access",gid:b.dataset.gid,idx:+b.dataset.idx,ok:false,feedback:v}:{op:"approval",aid:b.dataset.aid,ok:false,feedback:v});}
},true);
document.addEventListener("keydown",e=>{if(e.key==="Enter"&&e.target.classList&&e.target.classList.contains("lv-row"))e.target.click();});

/* ---- Claude Projects view (inside the Claude Goals window) ---- */
document.addEventListener("click",e=>{
  const b=e.target.closest('#goals [data-gact="openproj"]');if(!b)return;e.preventDefault();e.stopPropagation();
  lvOpenProject(ui.gcur,b.dataset.pid);
},true);
document.addEventListener("click",e=>{const b=e.target.closest('#goals [data-lvproj-back]');if(!b)return;e.stopPropagation();LV.proj=null;goalDetail(ui.gcur);},true);
async function lvOpenProject(gid,pid){LV.proj={gid,pid,data:null};lvProjRender(true);}
async function lvProjRender(first){
  if(!LV.proj)return;const {gid,pid}=LV.proj;const M=$("#cl-main");if(!M)return;
  let d;try{d=await lvApi(`/api/project?gid=${encodeURIComponent(gid)}&pid=${encodeURIComponent(pid)}`);}catch(e){return;}
  if(!LV.proj||LV.proj.pid!==pid)return;
  const p=d.project,g=d.goal;const sc=$("#lvp-scroll");const near=!sc||sc.scrollHeight-sc.scrollTop-sc.clientHeight<200;
  const IC=x=>`<svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${x}</svg>`;
  let wk=null,h="";
  (p.log||[]).forEach(s=>{
    if(s.week!==wk){wk=s.week;h+=`<div class="cv-day"><span>Week ${wk}</span></div>`;}
    if(s.k==="run")return;
    if(s.k==="text")h+=`<div class="lvp-text">${renderText(s.text)}</div>`;
    else if(s.k==="note")h+=`<div class="lvp-note">${esc(s.text)}</div>`;
    else if(s.k==="tool"){const st=s.status;const lab={ok:"",error:"error",blocked:"blocked by Integrity Checker",approval:"sent for approval",approved:"approved by owner"}[st]||st;
      const inp=s.name==="sql_query"?s.input.sql:JSON.stringify(s.input,null,1);
      h+=`<details class="lvp-tool ${st}"><summary><span class="lvp-tn">${esc(s.name)}</span>${lab?`<span class="lvp-tag ${st}">${esc(lab)}</span>`:""}<span class="lvp-sum">${esc(String(s.name==="sql_query"?s.input.sql:(s.input.reason||JSON.stringify(s.input))).replace(/\s+/g," ").slice(0,90))}</span></summary><pre class="lvp-in">${esc(inp)}</pre><pre class="lvp-out">${esc(s.out||"")}</pre></details>`;}
  });
  const ST={planned:"Queued",running:"Working",blocked:"Blocked",shipped:"Shipped",stopped:"Stopped"};
  M.classList.add("detail");
  M.innerHTML=`<header class="gdl-bar"><div class="gdl-crumb"><button class="gdl-cb" data-gact="list">Goals</button><span aria-hidden="true">/</span><button class="gdl-cb" data-lvproj-back="1">${esc(g.title)}</button><span aria-hidden="true">/</span><b>${esc(p.name)}</b></div>
    <div class="gdl-tools"><span class="lvp-badge">Claude Project</span></div></header>
  <div class="gdl-split noside lvp-split"><section class="gdl-conv"><div class="gdl-conv-scroll" id="lvp-scroll"><div class="gdl-col">
    <div class="lvp-head"><span class="gp-st ${({running:"run",shipped:"ok"})[p.status]||"q"}">${ST[p.status]||p.status}</span><h2>${esc(p.name)}</h2><p>${esc(p.hypothesis)}</p><p class="lv-dim">Expected: ${esc(p.expected_impact)}${p.update?` · Latest: ${esc(p.update)}`:""}</p></div>
    ${h||'<p class="cl-empty">No work yet. Claude works this project when the next week runs.</p>'}
    ${LV.busy&&LV.busy.includes(p.name)?`<p class="lv-busy"><span class="dots"><i></i><i></i><i></i></span> Working…</p>`:""}
  </div></div></section></div>`;
  const s2=$("#lvp-scroll");if(s2&&(first||near))s2.scrollTop=s2.scrollHeight;
}
const _lvGoalDetail=goalDetail;
goalDetail=function(id){LV.proj=null;return _lvGoalDetail(id);};
const _lvGoalsList=goalsList;
goalsList=function(){LV.proj=null;_lvGoalsList();const d=$("#cl-main .cl-demos");if(d)d.remove();const p=$("#cl-main .cl-head p");if(p)p.textContent="Outcomes Claude owns in #goals. Each goal is one metric plus the projects that move it; the work runs in Claude Projects.";};
