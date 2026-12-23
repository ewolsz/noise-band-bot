/* Scalp City live: shows what the towers bot is doing, as it happens.
   Reads /state once, then listens on /events. Every value is put on the page as text, never as markup. */
(function () {
  "use strict";
  var NAMES = { "qqq": "QQQ Low", "qqq-og": "QQQ Mod", "qqq-trend": "QQQ High", "spy": "SPY", "iwm": "IWM" };
  var ORDER = ["qqq", "qqq-og", "qqq-trend", "spy", "iwm"];
  var S = { seq: 0, day: "", t: "", rule: "", closed: false, note: "", bars: {}, meta: {}, trades: [], open: [], bots: [] };
  var lastHeard = 0, source = null, shown = 0;
  var $ = function (id) { return document.getElementById(id); };

  function el(tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; }
  function money(x) { var a = Math.abs(x); return (x < 0 ? "-$" : "+$") + a.toLocaleString("en-US", { maximumFractionDigits: 0 }); }
  function px(x) { return x == null ? "–" : Number(x).toFixed(2); }
  function pct(x) { return (x >= 0 ? "+" : "") + Number(x).toFixed(1) + "%"; }
  function hms(t) { // "13:05:09" -> "1:05:09 PM"
    if (!t) return "";
    var p = t.split(":"), h = +p[0];
    return ((h + 11) % 12 + 1) + ":" + p[1] + ":" + p[2] + (h < 12 ? " AM" : " PM");
  }
  function secs(t) { var p = (t || "0:0:0").split(":"); return +p[0] * 3600 + +p[1] * 60 + +p[2]; }
  function held(n) { return n < 60 ? n + "s" : Math.floor(n / 60) + "m " + (n % 60) + "s"; }
  function contract(c) { // QQQ261222P00667000 -> QQQ 667 PUT
    var m = /^([A-Z]+)\d{6}([CP])(\d{8})$/.exec(c || "");
    return m ? m[1] + " " + (parseInt(m[3], 10) / 1000) + (m[2] === "C" ? " CALL" : " PUT") : String(c || "");
  }
  function tone(x) { return x > 0 ? "up" : x < 0 ? "down" : ""; }

  function inSession() {                                    // a weekday between 9:25 AM and 3:30 PM in New York
    try {
      var p = {}; new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", weekday: "short", hour: "2-digit", minute: "2-digit", hourCycle: "h23" })
        .formatToParts(new Date()).forEach(function (x) { p[x.type] = x.value; });
      var m = (+p.hour) * 60 + (+p.minute);
      return p.weekday !== "Sat" && p.weekday !== "Sun" && m >= 565 && m <= 930;
    } catch (e) { return true; }
  }

  function status() {
    var box = $("status"), quiet = (Date.now() - lastHeard) / 1000, state, words;
    if (S.closed) { state = "done"; words = "Day done"; }
    else if (!lastHeard) { state = "wait"; words = S.day ? "Waiting for the bot" : "No session yet"; }
    else if (quiet > 20 && !inSession()) { state = "wait"; words = "Waiting for the next session"; }
    else if (quiet > 20) { state = "off"; words = "No word for " + Math.round(quiet) + "s"; }
    else { state = "live"; words = "Live"; }
    box.dataset.state = state;
    $("status-text").textContent = words;
    $("clock").textContent = S.t ? hms(S.t) + " ET" : "";
    $("rule").textContent = S.rule || "";
    var n = $("note"); n.hidden = !S.note; n.textContent = S.note || "";
  }

  function bots() {
    var box = $("bots"), by = {};
    S.trades.forEach(function (t) { var b = by[t.bot] || (by[t.bot] = { n: 0, w: 0, sum: 0 }); b.n++; if (t.pnl > 0) b.w++; b.sum += t.pnl; });
    var pnl = {}; S.bots.forEach(function (b) { pnl[b.id] = b.pnl; });
    var ids = ORDER.filter(function (id) { return id in pnl || id in by; });
    Object.keys(by).concat(Object.keys(pnl)).forEach(function (id) { if (ids.indexOf(id) < 0) ids.push(id); });
    box.textContent = "";
    var total = { n: 0, w: 0, sum: 0 };
    ids.forEach(function (id) {
      var b = by[id] || { n: 0, w: 0, sum: 0 }, v = id in pnl ? pnl[id] : b.sum;
      total.n += b.n; total.w += b.w; total.sum += v;
      box.appendChild(card(NAMES[id] || id, v, b));
    });
    if (ids.length) box.appendChild(card("All bots", total.sum, total));
  }
  function card(name, v, b) {
    var c = el("div", "bot");
    c.appendChild(el("div", "name", name));
    c.appendChild(el("div", "pnl " + tone(v), money(v)));
    c.appendChild(el("div", "sub", b.n + " trades · " + b.w + "W / " + (b.n - b.w) + "L"));
    return c;
  }

  function towers() {
    var box = $("towers"), syms = Object.keys(S.bars);
    syms.forEach(function (sym) {
      var id = "tower-" + sym, node = document.getElementById(id);
      if (!node) {
        node = el("div", "tower"); node.id = id;
        var head = el("div", "head"); head.appendChild(el("span", "sym", sym)); head.appendChild(el("span", "px"));
        node.appendChild(head); node.appendChild(el("div", "sub")); node.appendChild(el("canvas"));
        box.appendChild(node);
      }
      var bars = S.bars[sym] || [], m = S.meta[sym] || {}, last = bars.length ? bars[bars.length - 1][3] : null, first = bars.length ? bars[0][0] : null;
      node.querySelector(".px").textContent = px(last);
      var move = last != null && first ? (last / first - 1) * 100 : null;
      var sub = node.querySelector(".sub");
      sub.textContent = (move == null ? "" : pct(move) + " from the open · ") + (m.level != null ? "day level " + px(m.level) : "no day level yet");
      sub.className = "sub";
      draw(node.querySelector("canvas"), bars, m, sym);
    });
  }
  function css(name) { return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
  function draw(cv, bars, m, sym) {
    var w = cv.clientWidth || 240, h = cv.clientHeight || 90, r = window.devicePixelRatio || 1;
    if (cv.width !== Math.round(w * r)) { cv.width = Math.round(w * r); cv.height = Math.round(h * r); }
    var g = cv.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0); g.clearRect(0, 0, w, h);
    if (bars.length < 2) return;
    var lo = Infinity, hi = -Infinity;
    bars.forEach(function (b) { if (b[2] < lo) lo = b[2]; if (b[1] > hi) hi = b[1]; });
    if (m.level != null) { lo = Math.min(lo, m.level); hi = Math.max(hi, m.level); }
    var pad = (hi - lo) * 0.08 || 0.01; lo -= pad; hi += pad;
    var N = 390, X = function (i) { return 2 + (w - 4) * i / (N - 1); }, Y = function (v) { return h - 3 - (h - 6) * (v - lo) / (hi - lo); };
    if (m.level != null) { g.strokeStyle = css("--dim"); g.setLineDash([3, 4]); g.lineWidth = 1; g.beginPath(); g.moveTo(0, Y(m.level)); g.lineTo(w, Y(m.level)); g.stroke(); g.setLineDash([]); }
    var up = bars[bars.length - 1][3] >= bars[0][0];
    g.strokeStyle = css(up ? "--up" : "--down"); g.lineWidth = 1.5; g.lineJoin = "round"; g.beginPath();
    bars.forEach(function (b, i) { if (i) g.lineTo(X(i), Y(b[3])); else g.moveTo(X(0), Y(b[3])); });
    g.stroke();
    S.trades.concat(S.open).forEach(function (t) {           // a dot where each trade on this fund was bought
      if ((t.contract || "").indexOf(sym) !== 0 || !t["in"]) return;
      var i = Math.floor((secs(t["in"]) - 34200) / 60);
      if (i < 0 || i >= bars.length) return;
      g.fillStyle = t.pnl == null ? css("--accent") : css(t.pnl > 0 ? "--up" : "--down");
      g.beginPath(); g.arc(X(i), Y(bars[i][3]), 2.2, 0, 6.3); g.fill();
    });
  }

  function openTable() {
    var body = $("open").tBodies[0], now = secs(S.t);
    body.textContent = "";
    S.open.forEach(function (o) {
      var tr = el("tr"), gain = o.bid && o.paid ? (o.bid / o.paid - 1) * 100 : null;
      tr.appendChild(el("td", "", NAMES[o.bot] || o.bot));
      tr.appendChild(el("td", "", contract(o.contract)));
      tr.appendChild(el("td", "r", String(o.qty)));
      tr.appendChild(el("td", "r", px(o.paid)));
      tr.appendChild(el("td", "r", px(o.bid)));
      tr.appendChild(el("td", "r " + (gain == null ? "" : tone(gain)), gain == null ? "–" : pct(gain)));
      tr.appendChild(el("td", "r", o["in"] && S.t ? held(Math.max(0, now - secs(o["in"]))) : "–"));
      body.appendChild(tr);
    });
    $("open-count").textContent = String(S.open.length);
    $("open").parentNode.hidden = !S.open.length;
    $("open-empty").hidden = !!S.open.length;
  }

  function row(t, fresh) {
    var tr = el("tr", (t.pnl > 0 ? "win" : "loss") + (fresh ? " flash" : ""));
    tr.appendChild(el("td", "", hms(t.out)));
    tr.appendChild(el("td", "", NAMES[t.bot] || t.bot));
    tr.appendChild(el("td", "", contract(t.contract)));
    tr.appendChild(el("td", "r", String(t.qty)));
    tr.appendChild(el("td", "r", px(t.paid)));
    tr.appendChild(el("td", "r", px(t.sold)));
    tr.appendChild(el("td", "r " + tone(t.pnl), money(t.pnl)));
    tr.appendChild(el("td", "r " + tone(t.pct), pct(t.pct)));
    tr.appendChild(el("td", "", t.why));
    tr.appendChild(el("td", "r", held(t.held)));
    return tr;
  }
  function tradesTable(all) {
    var body = $("trades").tBodies[0];
    if (all || shown > S.trades.length) { body.textContent = ""; shown = 0; }
    for (var i = shown; i < S.trades.length; i++) body.insertBefore(row(S.trades[i], !all), body.firstChild);
    shown = S.trades.length;
    $("trade-count").textContent = String(shown);
    $("trades").parentNode.hidden = !shown;
    $("trades-empty").hidden = !!shown;
  }

  function paint(all) { status(); bots(); towers(); openTable(); tradesTable(all); }

  function take(ev) {                                       // one push from the bot, as the relay passed it on
    if (ev.full || ev.seq !== S.seq + 1) return load();
    S.seq = ev.seq; S.t = ev.t || S.t; S.open = ev.open || []; S.bots = ev.bots || []; S.meta = ev.meta || S.meta;
    S.closed = !!ev.closed; S.note = ev.note || "";
    Object.keys(ev.bars || {}).forEach(function (sym) {
      var cur = S.bars[sym] || (S.bars[sym] = []), part = ev.bars[sym];
      if (part.from !== cur.length) return load();
      part.add.forEach(function (b) { cur.push(b); });
    });
    if (ev.trades) {
      if (ev.trades.from !== S.trades.length) return load();
      ev.trades.add.forEach(function (t) { S.trades.push(t); });
    }
    lastHeard = Date.now();
    paint(false);
  }

  function listen() {
    if (source) source.close();
    source = new EventSource("/events?after=" + S.seq);
    source.onmessage = function (m) { try { take(JSON.parse(m.data)); } catch (e) { load(); } };
    source.addEventListener("reload", load);
    source.onerror = function () { status(); };            // the browser reconnects by itself
  }

  var loading = false;
  function load() {
    if (loading) return; loading = true;
    fetch("/state", { cache: "no-store", credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then(function (d) {
        S = { seq: d.seq || 0, day: d.day || "", t: d.t || "", rule: d.rule || "", closed: !!d.closed, note: d.note || "",
              bars: d.bars || {}, meta: d.meta || {}, trades: d.trades || [], open: d.open || [], bots: d.bots || [] };
        lastHeard = d.age != null && d.age < 20 ? Date.now() - d.age * 1000 : 0;
        $("towers").textContent = "";
        paint(true); listen();
      })
      .catch(function () { $("status").dataset.state = "off"; $("status-text").textContent = "Cannot reach the relay"; setTimeout(load, 5000); })
      .then(function () { loading = false; });
  }

  setInterval(status, 1000);
  window.addEventListener("resize", towers);
  load();
})();
