/* ========================= FEED — the towers' own record =========================

   This block is the only part of the file that knows what the city is showing.
   It shows the Scalp City towers' PAPER record: the bars, the day's level, every
   trade and every signal, exactly as the bot wrote them to its Vault. Nothing is
   generated here. The page is rebuilt after the close, so every day shown is a
   recorded day: the city opens on the latest one at its end, and Replay plays
   it back from the opening bell.

   Until the page is fed live, the city's clock follows the real time in New York:
   outside a replay the clock, the sky and the offices run on real Eastern time with
   the latest recorded day on show. On a market day the city is paused from 9:00 AM
   until that day's record arrives (about 4 PM), then it runs again.

   Three towers, five bots: QQQ (QQQ low, QQQ OG moderate, QQQ Trend high),
   SPY and IWM. A tower's figures are the sum of its bots.

   The renderer below reads the same fields off each unit as before (see the
   original contract): id, name, group, landmark, state, side, charge, signal,
   detail, readout, value, pending, target, events, good, pulse, log, series,
   markers, reference; plus market, events, HISTORY, replayDay, loadDay, goLive.
*/

/* The page carries a copy of the data, and reads data.json beside it when that is there and newer
   (the after-close refresh replaces only data.json). */
let DATA = window.__DATA__ || null;
try{
  const r = await fetch('data.json', {cache:'no-store'});
  if(r.ok){ const d = await r.json(); if(d && d.days && d.towers) DATA = d; }
}catch(e){ /* no data file beside the page: use the copy inside it */ }

const FMT = {
  signed: n => (n < 0 ? '-' : '+') + '$' + Math.abs(Math.round(n)).toLocaleString('en-US'),
  plain:  n => '$' + Math.abs(Math.round(n)).toLocaleString('en-US'),
};

const LABELS = {
  brand:      'Scalp',
  brandAccent:' City PD',
  note:       'Paper account · updated after the close',
  totalTitle: 'The Vault · day result',
  target:     '5% OF BOOK',
  theDay:     'THE DAY',
  onDuty:     'active',
  open:       'SHIFT OPEN',
  closed:     'SHIFT CLOSED',
  closing:    'CLOSING HOUR',
  after:      'DAY OVER',
  pre:        'PRE-MARKET',
  night:      'NIGHT',
  shut:       'MARKET CLOSED',
  paused:     'PAUSED',
  pausedWhy:  'market open · back after the close',
  notIn:      "today's record not in yet",
  toOpen:     'to open',
  wxPlace:    'NYC',
  wxNone:     'NYC weather unavailable · tap to choose',
  wxManual:   'MANUAL',
  bellOpen:   'Opening bell',
  bellClose:  'Day over',
  replay:     'Replay day',
  history:    'History',
  histTitle:  'History · paper days',
  streak:     'in a row',
  live:       'Skip to the end',
  replaying:  'REPLAY',
  caughtUp:   'End of the recorded day',
  soundOff:   'Sound off',
  soundOn:    'Sound on',
  prev:       '‹ Prev',
  next:       'Next ›',
  toClose:    'to close',
  tz:         'ET',
  latest:     'Latest',
  quiet:      'no trades yet',
  states: {
    IDLE:'watching', CHARGING:'signal', ACTIVE:'in a trade',
    RESTING:'resting', DONE:'stood down', OFFLINE:'day over',
  },
};

const SHIFT       = 6.5 * 3600;   // seconds in a session
const SHIFT_START = 9.5 * 3600;   // 09:30 New York, as seconds past midnight
const TICK        = 60;           // one bar a minute
const RATE        = 30;           // replay: recorded seconds per real second at x1
const STEP        = 2;

function clockStr(sec){
  const t = (SHIFT_START + sec) % 86400;
  const h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60);
  return (h % 12 || 12) + ':' + String(m).padStart(2, '0');
}
const amPm = sec => ((SHIFT_START + sec) % 86400) < 43200 ? 'AM' : 'PM';
const dateOf = key => { const [y, m, d] = key.split('-').map(Number); return new Date(y, m - 1, d); };

/* Nothing here is live, so no recorded day is "today" to the renderer (TODAY stays empty). */
const TODAY  = '';
const LATEST = DATA.latest;
const BOT    = Object.fromEntries(DATA.bots.map(b => [b.id, b]));

/* ---- New York's real time ---- */
const PAUSE_FROM = 9 * 3600, PAUSE_UNTIL = 17 * 3600, NIGHT_FROM = 20 * 3600, DAWN = 5 * 3600;
const ET_FMT = new Intl.DateTimeFormat('en-US', { timeZone:'America/New_York', hourCycle:'h23', year:'numeric',
  month:'2-digit', day:'2-digit', hour:'2-digit', minute:'2-digit', second:'2-digit', weekday:'short' });
const keyOfDate = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
const dayNum = key => { const [y, m, d] = key.split('-').map(Number); return Math.round(Date.UTC(y, m - 1, d) / 864e5); };
const isMarketDay = key => { const w = dateOf(key).getDay(); return w >= 1 && w <= 5 && !(DATA.closed || []).includes(key); };
let _w = null, _wAt = -1e9;
function wall(){
  const t = performance.now();
  if(_w && t - _wAt < 250) return _w;
  const p = Object.fromEntries(ET_FMT.formatToParts(new Date()).map(x => [x.type, x.value]));
  const key = p.year + '-' + p.month + '-' + p.day, sec = (+p.hour % 24) * 3600 + +p.minute * 60 + +p.second;
  const mkt = isMarketDay(key), fresh = DATA.latest === key;
  const waiting = mkt && !fresh && sec >= PAUSE_FROM;            // today's session has no record yet
  _wAt = t;
  return _w = { key, sec, mkt, fresh, waiting, paused: waiting && sec < PAUSE_UNTIL };
}

const units = DATA.towers.map(t => ({
  id:t.id.toLowerCase(), name:t.name, landmark:t.landmark,
  group:t.bots.length > 1 ? t.bots.length + ' bots · ' + t.bots.map(b => BOT[b].risk).join(' / ') + ' risk'
                          : '1 bot · ' + BOT[t.bots[0]].risk + ' risk',
  target:Math.round(t.bots.reduce((a, b) => a + BOT[b].book, 0) * DATA.daily_loss_pct),
  state:'OFFLINE', side:null, charge:0, signal:'', detail:'', readout:'',
  value:0, pending:0, events:0, good:0, pulse:0,
  log:[], series:[], markers:[], reference:null,
  _tower:t.id, _bars:[], _level:null, _range:null, _q:[], _qi:0, _open:[], _restUntil:0, _sigUntil:0, _sigSide:null,
}));

const events = [];
let simT = 0, speed = 1, acc = 0, dayEnd = 0, ended = true, watchDay = false;
let wallOn = true;                       // the clock follows real time (off while an older day is held on show)
const market = { phase:'after', bell:null, replay:false, day:LATEST, jumped:false, paused:false };

function note(u, txt, kind, at){
  const t = at == null ? simT : at;
  u.log.unshift({ t: clockStr(t), at: t, txt, kind: kind || '' });
  if(u.log.length > 50) u.log.pop();
}
const sideWord = s => s === 'UP' ? 'calls' : 'puts';

/* Lay one recorded day out as a queue of things that happened, in order. */
function prepare(key){
  const d = DATA.days[key];
  watchDay = !!d.watch;
  dayEnd = 0;
  for(const u of units){
    const t = d.towers[u._tower] || { bars:[], level:null, range:null };
    u._bars = t.bars; u._level = t.level; u._range = t.range;
    dayEnd = Math.max(dayEnd, t.bars.length * 60);
    const q = [];
    if(t.level != null) q.push({ t:900, k:'level' });
    for(const tr of d.trades) if(tr.tower === u._tower){ q.push({ t:tr.tin, k:'in', tr }); q.push({ t:tr.tout, k:'out', tr }); }
    for(const s of d.signals) if(s.tower === u._tower) q.push({ t:s.t, k:s.action === 'watch' ? 'sig' : 'skip', s });
    const order = { level:0, out:1, skip:2, sig:3, in:4 };
    q.sort((a, b) => a.t - b.t || order[a.k] - order[b.k]);
    u._q = q;
  }
  for(const d2 of d.trades) dayEnd = Math.max(dayEnd, d2.tout);
}

function startDay(){
  simT = 0; acc = 0; ended = false; events.length = 0;
  market.phase = 'open'; market.bell = 'open';
  for(const u of units){
    Object.assign(u, { state:'IDLE', side:null, charge:0, signal:'reading the open', detail:'', readout:'',
      value:0, pending:0, events:0, good:0, pulse:0, reference:null,
      _qi:0, _restUntil:0, _sigUntil:0, _sigSide:null });
    u.log.length = 0; u.series.length = 0; u.markers.length = 0; u._open = [];
    note(u, 'opening bell', 'fire');
  }
}

function fire(u, e){
  if(e.k === 'level'){
    u.reference = { value:u._level, label:'DAY LEVEL' };
    note(u, 'day level ' + u._level.toFixed(2) + (u._range ? ' · opening range ' + u._range[0].toFixed(2) + ' to ' + u._range[1].toFixed(2) : ''), '', e.t);
  } else if(e.k === 'in'){
    const tr = e.tr;
    u._open.push(tr);
    u.markers.push({ t:e.t, px:tr.uin, kind:'in', side:tr.side });
    note(u, tr.name + ' bought ' + tr.qty + ' ' + sideWord(tr.side) + (tr.score != null ? ' · score ' + tr.score : '') + ' · ' + tr.etype, 'fire', e.t);
    u.pulse = 1;
  } else if(e.k === 'out'){
    const tr = e.tr, won = tr.pnl > 0;
    u._open = u._open.filter(x => x !== tr);
    u.value += tr.pnl; u.events++; if(won) u.good++;
    u.markers.push({ t:e.t, px:tr.uout, kind:'out', good:won, amt:tr.pnl });
    note(u, tr.name + ' sold ' + FMT.signed(tr.pnl) + ' · ' + tr.reason, won ? 'good' : 'bad', e.t);
    events.push({ unit:u, kind: won ? 'good' : 'bad', t: clockStr(e.t), text: tr.name + ' ' + FMT.signed(tr.pnl) });
    u.pulse = 1; u._restUntil = e.t + 90;
  } else if(e.k === 'sig'){
    const s = e.s;
    u._sigUntil = e.t + 60; u._sigSide = s.side;
    note(u, 'signal · ' + sideWord(s.side) + (s.score != null ? ' · score ' + s.score : '') + ' · ' + s.reason + (s.bots > 1 ? ' · ' + s.bots + ' bots' : ''), '', e.t);
  } else {
    note(u, 'signal skipped · ' + e.s.reason, '', e.t);
  }
}

function settle(u){
  if(u._open.length){
    const side = u._open[0].side, qty = u._open.reduce((a, t) => a + t.qty, 0);
    u.state = 'ACTIVE'; u.side = side; u.charge = 1; u.signal = 'in a trade';
    u.detail = (side === 'UP' ? '▲ CALLS' : '▼ PUTS') + ' ×' + qty;
  } else if(simT < u._sigUntil){
    u.state = 'CHARGING'; u.side = u._sigSide; u.detail = '';
    u.charge = Math.max(0.25, Math.min(1, (u._sigUntil - simT) / 60));
    u.signal = 'signal seen · ' + sideWord(u._sigSide);
  } else if(simT < u._restUntil){
    u.state = 'RESTING'; u.side = null; u.charge = 0; u.detail = ''; u.signal = 'resting';
  } else {
    u.state = 'IDLE'; u.side = null; u.charge = 0; u.detail = '';
    const last = u.series.length ? u.series[u.series.length - 1].c : null;
    u.signal = u.reference && last != null ? (last >= u._level ? 'watching · above the level' : 'watching · below the level') : 'reading the open';
  }
}

function endDay(){
  ended = true; market.phase = 'after'; market.bell = 'close';
  for(const u of units){
    u.state = 'OFFLINE'; u.side = null; u.charge = 0; u.detail = ''; u._open = [];
    u.signal = watchDay ? 'day over · watch only, no orders' : 'day over';
    note(u, watchDay ? 'day over · watch only, no orders' : 'day over · ' + FMT.signed(u.value));
  }
}

function advance(dt){
  if(!(dt > 0) || ended) return;
  simT = Math.min(simT + dt, dayEnd);
  market.phase = simT >= SHIFT - 3600 ? 'closing' : 'open';
  for(const u of units){
    const n = Math.min(u._bars.length, Math.floor(simT / 60));
    while(u.series.length < n){
      const i = u.series.length, b = u._bars[i];
      u.series.push({ t:i * 60, o:b[0], h:b[1], l:b[2], c:b[3] });
    }
    if(u.series.length) u.readout = u.series[u.series.length - 1].c.toFixed(2);
    while(u._qi < u._q.length && u._q[u._qi].t <= simT) fire(u, u._q[u._qi++]);
    settle(u);
  }
  if(simT >= dayEnd) endDay();
}

/* The whole recorded day at once: where the city opens. */
function showEnd(){
  startDay();
  advance(dayEnd || 1);
  if(!ended) endDay();
  events.length = 0; market.bell = null; market.replay = false; acc = 0;
  market.jumped = true;                  // tells the renderer to rebuild its ticker from the logs
  wallOn = market.day === DATA.latest;
}
/* Back to the opening bell of the day that is showing. */
function replayDay(){
  if(market.replay || !DATA.days[market.day]) return;
  market.replay = true;
  startDay();
}
/* Play back another recorded day from its opening bell. */
function loadDay(key){
  if(!DATA.days[key]) return;
  prepare(key); market.day = key; market.replay = true;
  startDay();
}
/* Stop the replay: jump to the end of the day that is showing. */
function goLive(){
  if(!market.replay) return;
  showEnd();
}

const HOUR_LABELS = ['9:30', '10', '11', '12', '1', '2', '3'];
const HISTORY = { days:[], want:DATA.history.length, done:false, rush:false };
let histCb = null;
function buildHistory(onProgress){
  histCb = onProgress;
  HISTORY.days = DATA.history.map(d => ({ key:d.key, total:d.total, events:d.events, good:d.good, units:d.units, hours:d.hours }));
  HISTORY.done = true; onProgress();
}

/* The weather for this hour in New York, from the forecast the data file carries (fetched by the towers'
   GitHub job from Open-Meteo, the service the design names; a forecast, not a live reading).
   null when the file has no forecast for this hour: the renderer then tries the service itself. */
function cityWeather(){
  const wx = DATA.weather, w = wall();
  const k = w.key + 'T' + String(Math.floor(w.sec / 3600)).padStart(2, '0') + ':00';
  const h = wx && wx.hours ? wx.hours.find(x => x[0] === k) : null;
  LABELS.wxPlace = h ? 'NYC forecast' : 'NYC';
  return h ? { temperature_2m:h[1], is_day:h[2], weather_code:h[3], cloud_cover:h[4], wind_speed_10m:h[5] } : null;
}

/* Outside a replay: set the city's clock from New York's real time. simT counts from 9:30 AM of the
   day on show, so it simply runs on past that day's close, through the night and into the next date. */
function wallTick(){
  if(market.replay || !wallOn || !market.day){
    if(market.paused){ market.paused = false; document.body.classList.remove('sc-paused'); }
    return;
  }
  const w = wall();
  const t = (dayNum(w.key) - dayNum(market.day)) * 86400 + (w.paused ? PAUSE_FROM : w.sec) - SHIFT_START;
  simT = Math.max(t, dayEnd);
  if(market.paused !== w.paused){ market.paused = w.paused; document.body.classList.toggle('sc-paused', w.paused); }
  pollData(false);
}
/* The clock pill's text while the clock follows real time; '' hands it back to the renderer. */
function cityLabel(){
  if(market.replay || !wallOn || !market.day) return '';
  const w = wall(), wide = innerWidth >= 700;
  const d = dateOf(w.key).toLocaleDateString('en-US', { weekday:'short', month:'short', day:'numeric' });
  if(w.paused) return d + ' · ' + LABELS.paused + (wide ? ' · ' + LABELS.pausedWhy : '');
  const h = Math.floor(w.sec / 3600), m = Math.floor((w.sec % 3600) / 60);
  const clock = (h % 12 || 12) + ':' + String(m).padStart(2, '0') + ' ' + (h < 12 ? 'AM' : 'PM') + ' ' + LABELS.tz;
  const phase = w.sec >= NIGHT_FROM || w.sec < DAWN ? LABELS.night : !w.mkt ? LABELS.shut : w.sec < PAUSE_FROM ? LABELS.pre : LABELS.after;
  let tail = '';
  if(wide){
    if(w.waiting) tail = ' · ' + LABELS.notIn;
    else {                                                       // time to the next opening bell, when it is within a day
      const base = dateOf(w.key);
      for(let i = 0; i < 7; i++){
        const dd = new Date(base); dd.setDate(base.getDate() + i);
        const left = i * 86400 + SHIFT_START - w.sec;
        if(left > 0 && isMarketDay(keyOfDate(dd))){
          if(left < 86400) tail = ' · ' + Math.floor(left / 3600) + 'h ' + Math.floor((left % 3600) / 60) + 'm ' + LABELS.toOpen;
          break;
        }
      }
    }
  }
  return d + ' · ' + phase + ' · ' + clock + tail;
}
/* While today's record is awaited, look for a rebuilt data file every two minutes and take it in. */
let lastPoll = -1e9;
async function pollData(force){
  const t = performance.now();
  if(market.replay || t - lastPoll < (force ? 30000 : 120000)) return;
  if(!force && !wall().waiting) return;
  lastPoll = t;
  const d = await fetchData();
  if(d && (d.latest !== DATA.latest || d.built !== DATA.built) && !market.replay) takeData(d);
}
async function fetchData(){
  try{
    const r = await fetch('data.json', { cache:'no-store' });
    if(!r.ok) return null;
    const d = await r.json();
    return d && d.days && d.towers && d.latest ? d : null;
  }catch(e){ return null; }                                    // no data file, or no network: keep what is showing
}
/* A rebuilt data file. When it shows the same recorded days (a switch change, a mid-day rebuild), only the
   numbers and switches are swapped in; a new day goes through applyData and rings the closing bell. */
function takeData(d){
  if(d.latest === DATA.latest && Object.keys(d.days).join() === Object.keys(DATA.days).join()){
    DATA = d;
    for(const k of Object.keys(BOT)) delete BOT[k];
    for(const b of DATA.bots) BOT[b.id] = b;
    _w = null;
    if(!deskEl.hidden) renderDesk();
    return;
  }
  applyData(d);
}
function applyData(d){
  DATA = d;
  for(const k of Object.keys(BOT)) delete BOT[k];
  for(const b of DATA.bots) BOT[b.id] = b;
  for(const u of units){
    const t = DATA.towers.find(x => x.id === u._tower);
    if(t) u.target = Math.round(t.bots.reduce((a, b) => a + BOT[b].book, 0) * DATA.daily_loss_pct);
  }
  _w = null;
  prepare(DATA.latest); market.day = DATA.latest;
  showEnd();
  market.bell = 'close';                                         // the day's result arrives with the closing bell
  HISTORY.want = DATA.history.length;
  if(histCb) buildHistory(histCb);
  fetchWeather();
  if(!deskEl.hidden) renderDesk();
}
document.addEventListener('visibilitychange', () => { if(!document.hidden) pollData(true); });

function stepSim(realDt){
  if(!market.replay){ wallTick(); return; }
  if(market.paused){ market.paused = false; document.body.classList.remove('sc-paused'); }   // a replay runs even while paused
  const dt = Math.min(realDt, 0.1);
  if(!(dt > 0)) return;
  acc += dt * RATE * speed;
  let n = 0;
  while(acc >= STEP && n < 600){
    advance(STEP); acc -= STEP; n++;
    if(ended){ market.replay = false; acc = 0; wallOn = market.day === DATA.latest; break; }
  }
  if(n >= 600) acc = 0;
}

if(LATEST) prepare(LATEST);

