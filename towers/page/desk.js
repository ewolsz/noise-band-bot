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

function renderDesk(){
  document.getElementById('k-sub').textContent='Paper account · rule '+DATA.rule+' · built '+DATA.built;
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
  const T=DATA.toggles.towers, names=Object.keys(T);
  document.getElementById('k-switches').innerHTML='<tr><th>Switch</th>'+names.map(t=>'<th>'+kEsc(t)+'</th>').join('')+'</tr>'+
    SWITCH_NAMES.map(([k,l])=>'<tr><td>'+l+'</td>'+names.map(t=>'<td>'+kChip(T[t][k]!==false)+'</td>').join('')+'</tr>').join('')+
    '<tr class="sep"><td>Watch only</td><td colspan="'+names.length+'">'+kChip(!!DATA.toggles.master.watch_only)+'</td></tr>'+
    '<tr><td>All stop</td><td colspan="'+names.length+'">'+kChip(!!DATA.toggles.master.all_stop)+'</td></tr>';
  document.getElementById('k-swcap').textContent='As of '+DATA.built+' · change in GitHub › Actions › Towers switches, or ask Claude';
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

