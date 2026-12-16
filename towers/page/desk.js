/* ============================ THE DESK ============================
   Risk levels for the QQQ bots, every bot's record, the switches and the
   day's signals. All of it is read from DATA; nothing is typed in here. */
const deskEl=document.getElementById('desk'), deskBtn=document.getElementById('deskbtn');
const kEsc=x=>String(x).replace(/&/g,'&amp;').replace(/</g,'&lt;');
const kMoney=n=>n==null?'—':(n<0?'-':'+')+'$'+Math.abs(n).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const kPlain=n=>'$'+n.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
const kCls=n=>n==null||n===0?'':n>0?'up':'down';
const SWITCH_NAMES=[['auto_trading','Auto trading'],['stop_loss','Stop loss'],['daily_loss_limit','Daily loss limit'],['trend_filter','Trend filter'],['trailing_stops','Trailing stops'],['chop_filter','Chop filter'],['profit_lock','Profit lock']];
const kChip=on=>'<span class="'+(on?'k-on':'k-off')+'">'+(on?'ON':'OFF')+'</span>';

/* ---- Changing a switch from the page (only Evan changes switches) ----
   The page cannot reach GitHub. It starts Evan's own scheduled task "Towers switch (silent)" through his
   Claude Code Remote connector (with his consent, as him). That task runs the GitHub form "Towers
   switches", then rebuilds and publishes this page's data.json, and sends no message. While a change is
   on its way the switch shows SENT and the page re-reads data.json; the switch shows its real state again
   once the new file arrives, or says the change was not confirmed after 6 minutes. */
const SWITCH_TASK='trig_01EpCYq2ncf6nEoJ7tLLv61E', SWITCH_SERVER='Claude Code Remote';
const SWITCH_FORM='https://github.com/ewolsz/noise-band-bot/actions/workflows/towers-switches.yml';
const SW_WORDS={auto_trading:'auto trading',stop_loss:'stop loss',daily_loss_limit:'daily loss limit',trend_filter:'trend filter',trailing_stops:'trailing stops',chop_filter:'chop filter',profit_lock:'profit lock',watch_only:'watch only',all_stop:'all-stop'};
let MCP=null, mcpTried=false, swBusy=false, swAsk=null, swNote=null;
const SENT_KEY='sc-switch-sent-2', SW_WAIT=6*60e3, SW_AGAIN=4*60e3;
let SENT={};                                   // "TOWER.switch" -> {want, at}: changes on their way
try{ const o=JSON.parse(localStorage.getItem(SENT_KEY)||'{}'); if(o && typeof o==='object') SENT=o; }catch(e){ SENT={}; }
function saveSent(){ try{ localStorage.setItem(SENT_KEY, JSON.stringify(SENT)); }catch(e){} }
const swWhat=(t,k)=>(t==='ALL'?'':t+' ')+(SW_WORDS[k]||k);
function swValue(t,k){                         // the switch as the data file on show has it
  if(k in DATA.toggles.master) return !!DATA.toggles.master[k];
  const T=DATA.toggles.towers[t]; return !!T && T[k]!==false;
}
function pruneSent(){                          // settle sent changes against the data file on show
  const now=Date.now(); let n=0;
  for(const [id,v] of Object.entries(SENT)){
    const [t,k]=id.split('.');
    if(!v || typeof v.want!=='boolean'){ delete SENT[id]; n++; continue; }
    if(swValue(t,k)===v.want){ delete SENT[id]; n++; swNote={text:swWhat(t,k)+' is now '+(v.want?'ON':'OFF')+'. Confirmed on GitHub.', form:false}; }
    else if(now-v.at>SW_WAIT){ delete SENT[id]; n++; swNote={text:swWhat(t,k)+' was not confirmed as '+(v.want?'ON':'OFF')+' within 6 minutes. Tap it to try again.', form:true}; }
  }
  if(n) saveSent();
}
/* While a change is on its way, look for the rebuilt data file every 25 seconds. */
setInterval(async()=>{
  if(!Object.keys(SENT).length || market.replay) return;
  const d=await fetchData();
  if(d && d.built_at && d.built_at!==DATA.built_at) takeData(d);
  pruneSent();
  if(!deskEl.hidden) renderSwitches();
}, 25000);
function getMcp(){
  if(mcpTried) return;
  mcpTried=true;
  try{
    if(window.claude && typeof window.claude.use==='function')
      window.claude.use('mcp').then(m=>{ MCP=m||null; }, ()=>{ MCP=null; });
  }catch(e){ MCP=null; }
}
getMcp();
function swNow(){ return new Date().toLocaleTimeString('en-US',{timeZone:'America/New_York',hour:'numeric',minute:'2-digit'}); }
function swMsg(text, withForm){
  const el=document.getElementById('k-swmsg');
  el.textContent=text;
  if(withForm){
    const a=document.createElement('a'); a.href=SWITCH_FORM; a.target='_blank'; a.rel='noopener'; a.textContent='Change it in GitHub ↗';
    el.append(' · ', a);
  }
  el.hidden=false;
}
function swChip(tower, key, built){
  const id=tower+'.'+key, sent=SENT[id];
  const on=sent?sent.want:built;                 // what the switch is becoming, while a change is on its way
  const cls=sent?'k-wait':on?'k-on':'k-off', label=sent?'SENT → '+(on?'ON':'OFF'):on?'ON':'OFF';
  return '<button type="button" class="'+cls+'" data-t="'+tower+'" data-k="'+key+'" data-on="'+(on?1:0)+'" aria-label="'+(SW_WORDS[key]||key)+(tower==='ALL'?'':' '+tower)+' is '+(on?'on':'off')+(sent?' (on its way)':'')+'. Tap to change.">'+label+'</button>';
}
function askSwitch(tower, key, on){
  const box=document.getElementById('k-swask');
  const sent=SENT[tower+'.'+key];
  if(sent && Date.now()-sent.at<SW_AGAIN){
    swAsk=null; box.hidden=true;
    swMsg('A change to this switch was sent at '+new Date(sent.at).toLocaleTimeString('en-US',{timeZone:'America/New_York',hour:'numeric',minute:'2-digit'})+' ET and is on its way. It shows here when done, usually 2 to 4 minutes.', false);
    return;
  }
  if(!MCP){
    swAsk=null; box.hidden=true;
    swMsg(mcpTried && window.claude ? 'Changing switches from the page isn\'t available in this view.' : 'Changing switches works when the page is open in Claude.', true);
    return;
  }
  swAsk={tower, key, want:!on};
  const what=(tower==='ALL'?'':tower+' ')+(SW_WORDS[key]||key);
  box.innerHTML='';
  const q=document.createElement('span');
  q.append('Turn ', Object.assign(document.createElement('b'),{textContent:what}), ' '+(on?'OFF':'ON')+'?');
  const go=Object.assign(document.createElement('button'),{type:'button',className:'go',textContent:on?'Turn off':'Turn on'});
  const no=Object.assign(document.createElement('button'),{type:'button',textContent:'Cancel'});
  go.addEventListener('click',()=>sendSwitch());
  no.addEventListener('click',()=>{ swAsk=null; box.hidden=true; });
  box.append(q, go, no);
  if(key==='all_stop' && on===false){
    const w=document.createElement('span'); w.textContent='All-stop sells every tower option and ends the day.'; w.style.flexBasis='100%'; box.append(w);
  }
  box.hidden=false;
  document.getElementById('k-swmsg').hidden=true;
}
async function sendSwitch(){
  if(!swAsk || swBusy || !MCP) return;
  const {tower, key, want}=swAsk, box=document.getElementById('k-swask');
  swBusy=true; box.querySelectorAll('button').forEach(b=>b.disabled=true);
  try{
    await MCP.callTool(SWITCH_SERVER, 'fire_trigger', {trigger_id:SWITCH_TASK, text:'SWITCH '+tower+' '+key+' '+(want?'on':'off')});
    SENT[tower+'.'+key]={want, at:Date.now()}; saveSent();
    swAsk=null; box.hidden=true; swNote=null;
    renderSwitches();
    swMsg('Sent '+swNow()+' ET. The switch shows its new state here when it is done, usually 2 to 4 minutes.', false);
  }catch(e){
    const c=(e && e.code)||'';
    box.querySelectorAll('button').forEach(b=>b.disabled=false);
    if(c==='approval_required') swMsg('Not sent: it needs your approval in Claude. Tap the button again to be asked.', false);
    else if(c==='needs_reauth') swMsg('Not sent: reconnect Claude Code Remote in claude.ai Settings › Connectors.', true);
    else if(c==='server_not_connected' || c==='selection_required') swMsg('Not sent: Claude Code Remote isn\'t connected for you — check claude.ai Settings › Connectors.', true);
    else if(c==='not_in_manifest' || c==='blocked_by_policy' || c==='not_granted' || c==='capability_disabled' || c==='capability_removed' || c==='held_export')
      swMsg('Not sent: this page isn\'t allowed to start the task in this view.', true);
    else if(c==='tool_error') swMsg('Not sent: the task refused to start.', true);
    else { box.hidden=true; swAsk=null; SENT[tower+'.'+key]={want, at:Date.now()}; saveSent(); renderSwitches();
           swMsg('No clear answer, so it may or may not have started. If it did, the switch updates here within about 4 minutes.', true); }
  }finally{ swBusy=false; }
}
function renderSwitches(){
  pruneSent();
  const T=DATA.toggles.towers, names=Object.keys(T);
  document.getElementById('k-switches').innerHTML='<tr><th>Switch</th>'+names.map(t=>'<th>'+kEsc(t)+'</th>').join('')+'</tr>'+
    SWITCH_NAMES.map(([k,l])=>'<tr><td>'+l+'</td>'+names.map(t=>'<td>'+swChip(t,k,T[t][k]!==false)+'</td>').join('')+'</tr>').join('')+
    '<tr class="sep"><td>Watch only</td><td colspan="'+names.length+'">'+swChip('ALL','watch_only',!!DATA.toggles.master.watch_only)+'</td></tr>'+
    '<tr><td>All stop</td><td colspan="'+names.length+'">'+swChip('ALL','all_stop',!!DATA.toggles.master.all_stop)+'</td></tr>';
  const own=Object.entries(DATA.toggles.bots||{}).map(([id,o])=>((BOT[id]&&BOT[id].name)||id)+' keeps its own '+
    Object.entries(o).map(([k,v])=>(SW_WORDS[k]||k)+' '+(v?'ON':'OFF')).join(', ')).join(' · ');
  document.getElementById('k-swcap').textContent='As of '+DATA.built+(own?' · '+own:'')+' · tap one to change it · a strategy switch changed mid-test splits the test data';
  if(swNote){ swMsg(swNote.text, swNote.form); swNote=null; }
}
document.getElementById('k-switches').addEventListener('click',e=>{
  const b=e.target.closest('button[data-k]'); if(!b) return;
  askSwitch(b.dataset.t, b.dataset.k, b.dataset.on==='1');
});

function drawRiskChart(){
  const cv=document.getElementById('k-chart'), ctx=cv.getContext('2d'), W=cv.width, H=300;
  const css=getComputedStyle(document.documentElement), v=n=>css.getPropertyValue(n).trim();
  const bots=DATA.bots.filter(b=>b.tower==='QQQ');
  const n=Math.max(0,...bots.map(b=>b.curve.length));
  const cap=document.getElementById('k-chartcap');
  cv.hidden=n<1;
  ctx.clearRect(0,0,W,H);
  if(n<1){ cap.textContent='No closed trades yet.'; return; }
  const pad={l:104,r:176,t:16,b:30};
  let lo=0, hi=0;
  for(const b of bots) for(const y of b.curve){ if(y<lo) lo=y; if(y>hi) hi=y; }
  const span=(hi-lo)||1; lo-=span*0.08; hi+=span*0.08;
  const X=i=>pad.l+(i/n)*(W-pad.l-pad.r), Y=p=>pad.t+(1-(p-lo)/(hi-lo))*(H-pad.t-pad.b);   // point 0 is the start, point i is after trade i
  ctx.font='500 15px "IBM Plex Mono",monospace'; ctx.lineWidth=1;
  for(let i=0;i<=3;i++){
    const val=lo+(hi-lo)*i/3, y=Y(val);
    ctx.strokeStyle=v('--track'); ctx.beginPath(); ctx.moveTo(pad.l,y); ctx.lineTo(W-pad.r,y); ctx.stroke();
    ctx.fillStyle=v('--dim'); ctx.textAlign='right'; ctx.fillText(FMT.signed(val), pad.l-8, y+5);
  }
  ctx.strokeStyle=v('--faint'); ctx.setLineDash([3,4]); ctx.beginPath(); ctx.moveTo(pad.l,Y(0)); ctx.lineTo(W-pad.r,Y(0)); ctx.stroke(); ctx.setLineDash([]);
  ctx.textAlign='center'; ctx.fillStyle=v('--dim'); ctx.fillText('start', pad.l, H-8); ctx.fillText('trade '+n, W-pad.r, H-8);
  const styles=[{c:v('--idle'),d:[]},{c:v('--gold'),d:[9,5]},{c:v('--ink'),d:[2,4]}];
  const ends=[];
  bots.forEach((b,k)=>{
    if(!b.curve.length) return;
    const s=styles[k%styles.length];
    ctx.strokeStyle=s.c; ctx.lineWidth=2.6; ctx.setLineDash(s.d); ctx.beginPath();
    ctx.moveTo(X(0),Y(0));
    b.curve.forEach((y,i)=>ctx.lineTo(X(i+1),Y(y)));
    ctx.stroke(); ctx.setLineDash([]);
    ends.push({y:Y(b.curve[b.curve.length-1]), x:X(b.curve.length), t:b.name+' '+FMT.signed(b.curve[b.curve.length-1]), c:s.c});
  });
  ends.sort((a,b)=>a.y-b.y);
  for(let i=1;i<ends.length;i++) if(ends[i].y-ends[i-1].y<18) ends[i].y=ends[i-1].y+18;
  ctx.textAlign='left'; ctx.font='600 15px "IBM Plex Mono",monospace';
  for(const e of ends){ ctx.fillStyle=e.c; ctx.fillText(e.t, Math.min(e.x+10, W-pad.r+8), clamp(e.y+5, pad.t+12, H-pad.b)); }
  cap.textContent='Solid: QQQ (low). Dashed: QQQ OG (moderate). Dotted: QQQ Trend (high). As filled on paper.';
}

/* Market notes: written after the close from the price record, the post log and published reports.
   They live in notes.json beside the page; the page only shows them. */
let NOTES=null, notesAt=-1e9;
const kAttr=x=>kEsc(x).replace(/"/g,'&quot;');
const kLink=(u,t)=>/^https:\/\//.test(u||'')?'<a href="'+kAttr(u)+'" target="_blank" rel="noopener">'+kEsc(t||'source')+' ↗</a>':'';
function renderNotes(){
  const box=document.getElementById('k-notes'), cap=document.getElementById('k-notescap'), day=document.getElementById('k-notesday');
  if(!NOTES || !NOTES.day){ day.textContent=''; box.innerHTML=''; cap.textContent='No market notes yet.'; return; }
  day.textContent=dateOf(NOTES.day).toLocaleDateString('en-US',{weekday:'short',day:'numeric',month:'short'});
  const mv=(NOTES.moved||[]).map(x=>{ const l=kLink(x.url,x.src); return '<tr><td>'+kEsc(x.t||'')+'</td><td>'+kEsc(x.what||'')+'</td><td>'+kEsc(x.why||'')+(l?' · '+l:'')+'</td></tr>'; }).join('');
  const ah=(NOTES.ahead||[]).map(x=>{ const l=kLink(x.url,x.src); return '<tr><td>'+kEsc(x.when||'')+'</td><td>'+kEsc(x.event||'')+'</td><td>'+kEsc(x.note||'')+(l?' · '+l:'')+'</td></tr>'; }).join('');
  box.innerHTML=(mv?'<div class="k-scroll"><table class="k-table k-notes"><tr><th>Time (ET)</th><th>Move</th><th>Likely driver</th></tr>'+mv+'</table></div>':'')+
                (ah?'<div class="k-scroll"><table class="k-table k-notes"><tr><th>Ahead (ET)</th><th>Event</th><th>Note</th></tr>'+ah+'</table></div>':'');
  cap.textContent=(NOTES.built?'Written '+NOTES.built+' · ':'')+'from the price record, the post log and published reports · not advice';
}
async function loadNotes(){
  const t=performance.now();
  if(t-notesAt>=60000){
    notesAt=t;
    try{ const r=await fetch('notes.json',{cache:'no-store'}); if(r.ok){ const n=await r.json(); if(n && typeof n==='object') NOTES=n; } }catch(e){}
  }
  renderNotes();
}

let newsFlag='';
const kClock=t=>{ const [h,m,x]=t.split(':').map(Number); return ((h+11)%12+1)+':'+String(m).padStart(2,'0')+':'+String(x).padStart(2,'0')+(h<12?' AM':' PM'); };
const kHM=t=>{ const [h,m]=t.split(':').map(Number); return ((h+11)%12+1)+':'+String(m).padStart(2,'0')+(h<12?' AM':' PM'); };
function renderNews(){
  const d=DATA.days[market.day], n=d&&d.news;
  const bar=document.getElementById('k-newsbar'), tb=document.getElementById('k-news'), cap=document.getElementById('k-newscap');
  document.getElementById('k-newsday').textContent=market.day?dateOf(market.day).toLocaleDateString('en-US',{weekday:'short',day:'numeric',month:'short'}):'';
  if(!n){ bar.innerHTML=''; tb.innerHTML=''; cap.textContent='No news logged for this day.'; return; }
  const counts={}; for(const p of n.posts) for(const m of p.m) counts[m]=(counts[m]||0)+1;
  if(newsFlag && !counts[newsFlag]) newsFlag='';
  const flags=(DATA.news_flags||Object.keys(counts)).filter(f=>counts[f]);
  bar.innerHTML=n.posts.length?[['','All',n.posts.length]].concat(flags.map(f=>[f,f,counts[f]]))
    .map(([k,l,c])=>'<button type="button" class="k-flag" data-f="'+kEsc(k)+'" aria-pressed="'+(newsFlag===k)+'">'+kEsc(l)+' '+c+'</button>').join(''):'';
  const rows=n.posts.filter(p=>!newsFlag||p.m.includes(newsFlag));
  tb.innerHTML=rows.length?'<tr><th>Time (ET)</th><th>Post · opens on X</th><th>Mentions</th></tr>'+rows.map(p=>
    '<tr><td>'+kClock(p.t)+'</td><td><a href="https://x.com/'+encodeURIComponent(p.a)+'/status/'+encodeURIComponent(p.id)+'" target="_blank" rel="noopener">@'+kEsc(p.a)+' ↗</a></td><td>'+(p.m.map(kEsc).join(' · ')||'—')+'</td></tr>').join(''):'';
  let c=n.posts.length.toLocaleString('en-US')+' posts · '+kHM(n.from)+' to '+kHM(n.capped||n.error?n.until:n.to)+' ET · reposts and replies left out';
  if(n.capped) c+=' · daily cap reached, later posts not read';
  if(n.error) c+=' · stopped early: '+n.error;
  cap.textContent=c;
}
document.getElementById('k-newsbar').addEventListener('click',e=>{ const b=e.target.closest('.k-flag'); if(!b) return; newsFlag=b.dataset.f; renderNews(); });

function renderDesk(){
  document.getElementById('k-sub').textContent='Paper account · rule '+DATA.rule+' · built '+DATA.built+(DATA.weather?' · weather: Open-Meteo forecast':'');
  const tot=DATA.bots.reduce((a,b)=>a+b.total,0), chg=DATA.bots.reduce((a,b)=>a+b.charged,0),
        n=DATA.bots.reduce((a,b)=>a+b.trades,0), w=DATA.bots.reduce((a,b)=>a+b.wins,0),
        books=DATA.bots.reduce((a,b)=>a+b.book,0);
  const kp=[[kPlain(books),'Five books'],[kMoney(tot),'Result as filled'],[kMoney(chg),'With spread charged'],
            [n.toLocaleString('en-US'),'Closed trades'],[n?Math.round(w/n*100)+'%':'—','Winners'],
            [DATA.history.length.toLocaleString('en-US'),'Days recorded']];
  document.getElementById('k-kpis').innerHTML=kp.map(k=>'<div class="h-kpi"><b>'+kEsc(k[0])+'</b><span>'+kEsc(k[1])+'</span></div>').join('');
  drawRiskChart();
  const head='<tr><th>Bot</th><th>Risk</th><th>Max loss a trade</th><th>Stop ×</th><th>Book</th><th>Trades</th><th>Winners</th><th>Avg win</th><th>Avg loss</th><th>Worst</th><th>As filled</th><th>Spread charged</th></tr>';
  let last=null;
  const rows=DATA.bots.map(b=>{
    const sep=last!==null&&last!==b.tower; last=b.tower;
    return '<tr'+(sep?' class="sep"':'')+'><td>'+kEsc(b.name)+'</td><td>'+kEsc(b.risk)+'</td><td>'+(b.risk_pct*100).toFixed(0)+'% · '+kPlain(b.book*b.risk_pct)+'</td><td>'+b.stop_atr.toFixed(1)+'</td><td>'+kPlain(b.book)+'</td><td>'+b.trades+'</td><td>'+(b.trades?b.wins+' ('+Math.round(b.wins/b.trades*100)+'%)':'—')+'</td><td class="'+kCls(b.avg_win)+'">'+kMoney(b.avg_win)+'</td><td class="'+kCls(b.avg_loss)+'">'+kMoney(b.avg_loss)+'</td><td class="'+kCls(b.worst)+'">'+kMoney(b.worst)+'</td><td class="'+kCls(b.total)+'">'+kMoney(b.total)+'</td><td class="'+kCls(b.charged)+'">'+kMoney(b.charged)+'</td></tr>';
  }).join('');
  document.getElementById('k-bots').innerHTML=head+rows;
  const least=Math.min(...DATA.bots.map(b=>b.trades));
  document.getElementById('k-botcap').textContent='Verdict at '+DATA.verdict_at+' trades a bot · fewest so far '+least+' · paper fills';
  renderSwitches();
  renderNews(); loadNotes();
  const d=DATA.days[market.day];
  document.getElementById('k-sigday').textContent=market.day?dateOf(market.day).toLocaleDateString('en-US',{weekday:'short',day:'numeric',month:'short'}):'';
  const box=document.getElementById('k-sig');
  if(!d){ box.innerHTML='<div class="k-cap">no record for this day</div>'; return; }
  const s=d.sig, items=[['Signal checks',s.checks],[d.watch?'Would have bought (watch only)':'Bought',d.watch?s.watch:s.buy]]
    .concat(!d.watch&&s.watch?[['Seen, auto trading off',s.watch]]:[])
    .concat(Object.entries(s.reasons).map(([r,c])=>['Skipped · '+r,c]));
  const top=Math.max(1,...items.map(i=>i[1]));
  box.innerHTML=items.map(([l,c])=>'<div class="h-row" style="grid-template-columns:minmax(0,1.6fr) minmax(0,1fr) 44px"><span class="lab">'+kEsc(l)+'</span><span class="track" style="position:relative;height:8px;border-radius:4px;background:var(--track)"><i style="position:absolute;left:0;top:0;bottom:0;border-radius:4px;width:'+(c/top*100).toFixed(1)+'%;background:var(--idle)"></i></span><span class="val">'+c+'</span></div>').join('');
}
function toggleDesk(open){
  deskEl.hidden=!open; deskBtn.setAttribute('aria-pressed', String(open));
  if(open) renderDesk();
}
deskBtn.addEventListener('click',()=>toggleDesk(deskEl.hidden));
document.getElementById('k-close').addEventListener('click',()=>toggleDesk(false));
addEventListener('keydown',e=>{ if(e.key==='Escape' && !deskEl.hidden) toggleDesk(false); });
let deskDay=market.day;
setInterval(()=>{ if(!deskEl.hidden && deskDay!==market.day){ deskDay=market.day; renderDesk(); } }, 500);

