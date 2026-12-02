var __defProp = Object.defineProperty;
var __name = (target, value) => __defProp(target, "name", { value, configurable: true });

// worker/worker.js
var ROOM_RE = /^[a-z0-9-]{1,24}$/;
var BAD = /\b(fuck|shit|bitch|cunt|dick|pussy|nigg\w*|fag\w*|retard\w*|whore|slut|rape)\b/gi;
var worker_default = {
  async fetch(req, env) {
    const u = new URL(req.url);
    if (u.hostname === "www.worldofmyo.com") {
      u.hostname = "worldofmyo.com";
      return Response.redirect(u.toString(), 301);
    }
    if (u.hostname === "play.worldofmyo.com") return Response.redirect("https://worldofmyo.com/play/", 301);
    if (u.hostname.endsWith(".workers.dev")) {
      u.hostname = "worldofmyo.com";
      return Response.redirect(u.toString(), 301);
    }
    if (u.pathname === "/mp/hub") return env.HUB.get(env.HUB.idFromName("hub")).fetch(req);
    if (u.pathname.startsWith("/mp/ah/")) return env.AH.get(env.AH.idFromName("ah")).fetch(req);
    if (u.pathname === "/mp/ws" || u.pathname === "/mp/count") {
      const room = (u.searchParams.get("room") || "vale-1").toLowerCase();
      if (!ROOM_RE.test(room)) return new Response("bad room", { status: 400 });
      const stub = env.ROOM.get(env.ROOM.idFromName(room));
      return stub.fetch(req);
    }
    return env.ASSETS.fetch(req);
  }
};
var clean = /* @__PURE__ */ __name((s, n) => String(s ?? "").replace(/[<>&"]/g, "").replace(BAD, (m) => "*".repeat(m.length)).slice(0, n), "clean");
var num = /* @__PURE__ */ __name((v, lo, hi) => {
  v = +v;
  return Number.isFinite(v) ? Math.max(lo, Math.min(hi, v)) : 0;
}, "num");
function sanitizeInfo(m) {
  return {
    name: clean(m.name, 14) || "Myo",
    lv: num(m.lv, 1, 20) | 0,
    cls: clean(m.cls, 12),
    fur: num(m.fur, 0, 20) | 0,
    eyes: num(m.eyes, 0, 20) | 0,
    wingC: clean(m.wingC, 8),
    flowerC: clean(m.flowerC, 8),
    title: clean(m.title, 30),
    mount: clean(m.mount, 8),
    arm: num(m.arm, 0, 4) | 0,
    mc: clean(m.mc, 20),
    ma: clean(m.ma, 60),
    nick: clean(m.nick, 16),
    ic: clean(m.ic, 4),
    ncol: clean(m.ncol, 7),
    gear: Array.isArray(m.gear) ? m.gear.slice(0, 5).map((g) => g && { s: clean(g.s, 7), n: clean(g.n, 48), r: num(g.r, 0, 5) | 0, c: clean(g.c, 12) }) : []
  };
}
__name(sanitizeInfo, "sanitizeInfo");
var Room = class {
  static {
    __name(this, "Room");
  }
  constructor(ctx, env) {
    this.ctx = ctx;
  }
  async fetch(req) {
    const u = new URL(req.url);
    if (u.pathname === "/mp/count") return Response.json({ n: this.ctx.getWebSockets().length });
    if (req.headers.get("Upgrade") !== "websocket") return new Response("Expected WebSocket", { status: 426 });
    const cap = Math.min(60, Math.max(2, +(u.searchParams.get("cap") || 40)));
    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    this.ctx.acceptWebSocket(server);
    if (this.ctx.getWebSockets().length > cap) {
      server.send(JSON.stringify({ t: "full" }));
      server.close(4001, "full");
    } else server.serializeAttachment({ id: crypto.randomUUID().slice(0, 8), lc: 0 });
    return new Response(null, { status: 101, webSocket: client });
  }
  others(ws) {
    return this.ctx.getWebSockets().filter((w) => w !== ws && w.readyState !== 2 && w.readyState !== 3).map((w) => w.deserializeAttachment() || {});
  }
  bcast(from, obj) {
    const s = JSON.stringify(obj);
    for (const w of this.ctx.getWebSockets()) if (w !== from) {
      try {
        w.send(s);
      } catch (e) {
      }
    }
  }
  webSocketMessage(ws, msg) {
    if (typeof msg !== "string" || msg.length > 3e3) return;
    let m;
    try {
      m = JSON.parse(msg);
    } catch (e) {
      return;
    }
    const me = ws.deserializeAttachment();
    if (!me) return;
    if (m.t === "hi" || m.t === "upd") {
      me.info = sanitizeInfo(m);
      if (m.t === "hi") {
        me.cid = clean(m.cid, 48);
        for (const w of this.ctx.getWebSockets()) {
          if (w === ws) continue;
          const o = w.deserializeAttachment();
          if (o && me.cid && o.cid === me.cid) {
            if (o.info) this.bcast(w, { t: "leave", id: o.id });
            o.info = null;
            o.cid = null;
            try {
              w.serializeAttachment(o);
              w.close(4002, "replaced");
            } catch (e) {
            }
          }
        }
      }
      ws.serializeAttachment(me);
      if (m.t === "hi") ws.send(JSON.stringify({ t: "roster", you: me.id, players: this.others(ws).filter((o) => o.info).map((o) => ({ id: o.id, ...o.info, st: o.st })) }));
      this.bcast(ws, { t: m.t === "hi" ? "join" : "upd", id: me.id, ...me.info });
      return;
    }
    if (!me.info) return;
    if (m.t === "s") {
      const st = { t: "s", id: me.id, p: Array.isArray(m.p) ? m.p.slice(0, 3).map((v) => Math.round(num(v, -2e3, 2e3) * 100) / 100) : [0, 0, 0], y: Math.round(num(m.y, -99, 99) * 100) / 100, mv: m.mv ? 1 : 0, air: m.air ? 1 : 0, fly: m.fly ? 1 : 0, d: m.d ? 1 : 0 };
      me.st = st;
      ws.serializeAttachment(me);
      this.bcast(ws, st);
      return;
    }
    if (m.t === "c") {
      const now = Date.now();
      if (now - (me.lc || 0) < 900) return;
      me.lc = now;
      ws.serializeAttachment(me);
      const txt = clean(m.msg, 160).trim();
      if (txt) this.bcast(ws, { t: "c", id: me.id, msg: txt });
      return;
    }
    if (m.t === "e") {
      this.bcast(ws, { t: "e", id: me.id, e: clean(m.e, 10) });
      return;
    }
    if (m.t === "ach") {
      this.bcast(ws, { t: "ach", id: me.id, name: clean(m.name, 40) });
      return;
    }
  }
  webSocketClose(ws) {
    const me = ws.deserializeAttachment();
    if (me && me.info) this.bcast(ws, { t: "leave", id: me.id });
  }
  webSocketError(ws) {
    this.webSocketClose(ws);
  }
};
var GMAX = 5;
var Hub = class {
  static {
    __name(this, "Hub");
  }
  constructor(ctx, env) {
    this.ctx = ctx;
  }
  async fetch(req) {
    if (req.headers.get("Upgrade") !== "websocket") return Response.json({ n: this.ctx.getWebSockets().length });
    const pair = new WebSocketPair();
    const [client, server] = Object.values(pair);
    this.ctx.acceptWebSocket(server);
    server.serializeAttachment({ id: crypto.randomUUID().slice(0, 8), lc: 0 });
    return new Response(null, { status: 101, webSocket: client });
  }
  all() {
    return this.ctx.getWebSockets().filter((w) => w.readyState !== 2 && w.readyState !== 3).map((w) => ({ w, a: w.deserializeAttachment() || {} })).filter((x) => x.a.name);
  }
  send(w, o) {
    try {
      w.send(JSON.stringify(o));
    } catch (e) {
    }
  }
  byName(n) {
    n = String(n || "").toLowerCase();
    return this.all().find((x) => x.a.key === n);
  }
  byId(id) {
    return this.all().find((x) => x.a.id === id);
  }
  members(gid) {
    if (!gid) return [];
    const seen = /* @__PURE__ */ new Set();
    return this.all().filter((x) => x.a.gid === gid).reverse().filter((x) => {
      const k = x.a.cid || x.a.id;
      if (seen.has(k)) return false;
      seen.add(k);
      return true;
    }).reverse();
  }
  setA(w, a) {
    w.serializeAttachment(a);
  }
  pub(a) {
    return { id: a.id, nick: a.nick || "", ic: a.ic || "", name: a.name, lv: a.lv, cls: a.cls, room: a.room, zone: a.zone, qa: a.qa || "", qv: a.qv || "", hp: a.hp, mhp: a.mhp, dead: a.dead, lead: !!a.lead };
  }
  roster(gid) {
    const M = this.members(gid);
    if (!M.length) return;
    if (M.length === 1) {
      const x = M[0];
      x.a.gid = null;
      x.a.lead = false;
      x.a.gn = "";
      this.setA(x.w, x.a);
      this.send(x.w, { t: "grp", gid: null });
      return;
    }
    if (!M.some((x) => x.a.lead)) {
      M[0].a.lead = true;
      this.setA(M[0].w, M[0].a);
    }
    const gn = (M.find((x) => x.a.gn) || { a: {} }).a.gn || "";
    const msg = { t: "grp", gid, gn, members: M.map((x) => this.pub(x.a)) };
    for (const x of M) this.send(x.w, msg);
  }
  toGroup(a, o, exceptW) {
    for (const x of this.members(a.gid)) if (x.w !== exceptW) this.send(x.w, o);
  }
  webSocketMessage(ws, raw) {
    if (typeof raw !== "string" || raw.length > 8e3) return;
    let m;
    try {
      m = JSON.parse(raw);
    } catch (e) {
      return;
    }
    const a = ws.deserializeAttachment();
    if (!a) return;
    const now = Date.now();
    if (m.t === "hello") {
      a.cid = clean(m.cid, 48);
      let takeG = null, takeL = false, takeN = "";
      if (a.cid) {
        for (const x of this.all()) if (x.w !== ws && x.a.cid === a.cid) {
          if (x.a.gid) {
            takeG = x.a.gid;
            takeL = !!x.a.lead;
            takeN = x.a.gn || "";
          }
          x.a.name = null;
          x.a.gid = null;
          x.a.cid = null;
          try {
            x.w.serializeAttachment(x.a);
            x.w.close(4002, "replaced");
          } catch (e) {
          }
        }
      }
      a.name = clean(m.name, 14) || "Myo";
      a.nick = clean(m.nick, 16);
      a.ic = clean(m.ic, 4);
      a.key = a.name.toLowerCase();
      a.lv = num(m.lv, 1, 20) | 0;
      a.cls = clean(m.cls, 12);
      a.room = clean(m.room, 24);
      a.zone = clean(m.zone, 40);
      a.hp = 1;
      a.mhp = 1;
      let rejoin = null;
      const gid = clean(m.gid, 12);
      if (takeG) rejoin = takeG;
      else if (gid && this.members(gid).length && this.members(gid).length < GMAX) rejoin = gid;
      a.gid = rejoin;
      a.lead = !!(takeG && takeL);
      this.setA(ws, a);
      this.send(ws, { t: "hello", id: a.id, n: this.all().length });
      if (rejoin) {
        a.gn = (this.members(rejoin).find((x) => x.a.gn) || { a: {} }).a.gn || "";
        this.setA(ws, a);
        this.roster(rejoin);
        this.toGroup(a, { t: "gsys", msg: `${a.name} is back.` }, ws);
      } else if (gid) this.send(ws, { t: "grp", gid: null });
      return;
    }
    if (!a.name) return;
    if (m.t === "upd") {
      a.lv = num(m.lv, 1, 20) | 0;
      a.room = clean(m.room, 24);
      a.zone = clean(m.zone, 40);
      a.hp = num(m.hp, 0, 1e6) | 0;
      a.mhp = num(m.mhp, 1, 1e6) | 0;
      a.dead = m.dead ? 1 : 0;
      a.x = num(m.x, -2e3, 2e3) | 0;
      a.z = num(m.z, -2e3, 2e3) | 0;
      a.dg = clean(m.dg, 16);
      a.qa = String(m.qa || "").replace(/[^a-z0-9_,]/gi, "").slice(0, 220);
      a.qv = String(m.qv || "").replace(/[^a-z0-9_,]/gi, "").slice(0, 300);
      this.setA(ws, a);
      if (a.gid) this.toGroup(a, { t: "gs", ...this.pub(a), x: a.x, z: a.z, dg: a.dg }, ws);
      return;
    }
    if (m.t === "w") {
      if (now - (a.lc || 0) < 500) return;
      a.lc = now;
      this.setA(ws, a);
      const to = this.byName(m.to), msg = clean(m.msg, 200).trim();
      if (!msg) return;
      if (!to) return this.send(ws, { t: "wno", to: clean(m.to, 14) });
      this.send(to.w, { t: "w", from: a.name, msg });
      this.send(ws, { t: "wok", to: to.a.name, msg });
      return;
    }
    if (m.t === "who") {
      this.send(ws, { t: "who", list: this.all().slice(0, 60).map((x) => ({ nick: x.a.nick || "", name: x.a.name, lv: x.a.lv, cls: x.a.cls, room: x.a.room, zone: x.a.zone, g: !!x.a.gid })), n: this.all().length });
      return;
    }
    if (m.t === "inv") {
      const to = m.id ? this.byId(m.id) : this.byName(m.to);
      if (!to || to.w === ws) return this.send(ws, { t: "gsys", msg: `Could not find ${clean(m.to || "that player", 14)} online.` });
      if (a.gid && !a.lead) return this.send(ws, { t: "gsys", msg: "Only the myolet leader can invite." });
      if (a.gid && this.members(a.gid).length >= GMAX) return this.send(ws, { t: "gsys", msg: "Your myolet is full (5 Myos)." });
      if (to.a.gid) return this.send(ws, { t: "gsys", msg: `${to.a.name} is already in a myolet.` });
      to.a.inv = a.id;
      this.setA(to.w, to.a);
      this.send(to.w, { t: "inv", from: a.name, gn: a.gn || "" });
      this.send(ws, { t: "gsys", msg: `You invited ${to.a.name} to your myolet.` });
      return;
    }
    if (m.t === "acc" || m.t === "dec") {
      const from = a.inv && this.byId(a.inv);
      a.inv = null;
      this.setA(ws, a);
      if (!from) return this.send(ws, { t: "gsys", msg: "That invite has expired." });
      if (m.t === "dec") return this.send(from.w, { t: "gsys", msg: `${a.name} declined your invite.` });
      if (a.gid) return;
      if (!from.a.gid) {
        from.a.gid = crypto.randomUUID().slice(0, 10);
        from.a.lead = true;
        this.setA(from.w, from.a);
      }
      if (this.members(from.a.gid).length >= GMAX) return this.send(ws, { t: "gsys", msg: "That myolet is full." });
      a.gid = from.a.gid;
      a.lead = false;
      a.gn = from.a.gn || "";
      this.setA(ws, a);
      this.toGroup(a, { t: "gsys", msg: `${a.name} joined the myolet!` });
      this.roster(a.gid);
      return;
    }
    if (m.t === "leave") {
      const gid = a.gid;
      if (!gid) return;
      a.gid = null;
      a.lead = false;
      a.gn = "";
      this.setA(ws, a);
      this.send(ws, { t: "grp", gid: null });
      for (const x of this.members(gid)) this.send(x.w, { t: "gsys", msg: `${a.name} left the myolet.` });
      this.roster(gid);
      return;
    }
    if (m.t === "kick" || m.t === "promote") {
      if (!a.gid || !a.lead) return;
      const x = this.members(a.gid).find((x2) => x2.a.id === m.id);
      if (!x || x.w === ws) return;
      if (m.t === "kick") {
        x.a.gid = null;
        x.a.lead = false;
        x.a.gn = "";
        this.setA(x.w, x.a);
        this.send(x.w, { t: "grp", gid: null });
        this.send(x.w, { t: "gsys", msg: "You were removed from the myolet." });
        this.toGroup(a, { t: "gsys", msg: `${x.a.name} was removed from the myolet.` });
      } else {
        a.lead = false;
        this.setA(ws, a);
        x.a.lead = true;
        this.setA(x.w, x.a);
        this.toGroup(a, { t: "gsys", msg: `${x.a.name} now leads the myolet.` });
      }
      this.roster(a.gid);
      return;
    }
    if (m.t === "gname") {
      if (!a.gid || !a.lead) return;
      const gn = clean(m.gn, 24).trim();
      for (const x of this.members(a.gid)) {
        x.a.gn = gn;
        this.setA(x.w, x.a);
      }
      this.roster(a.gid);
      return;
    }
    if (m.t === "g") {
      if (!a.gid || now - (a.lc || 0) < 500) return;
      a.lc = now;
      this.setA(ws, a);
      const msg = clean(m.msg, 200).trim();
      if (msg) this.toGroup(a, { t: "g", from: a.name, msg });
      return;
    }
    if (m.t === "tr") {
      const to = m.to ? this.byId(m.to) : this.byName(m.toName);
      if (!to || to.w === ws) return this.send(ws, { t: "tr", op: m.to ? "gone" : "nobody", from: m.to || "", fromName: clean(m.toName, 14) });
      this.send(to.w, { t: "tr", op: clean(m.op, 8), from: a.id, fromName: a.name, items: Array.isArray(m.items) ? m.items.slice(0, 6) : void 0, money: num(m.money, 0, 1e8) | 0, rev: num(m.rev, 0, 1e6) | 0 });
      return;
    }
    if (m.t === "gk" || m.t === "gq" || m.t === "gd") {
      if (!a.gid) return;
      this.toGroup(a, { t: m.t, from: a.name, room: a.room, mob: clean(m.mob, 16), q: clean(m.q, 16), i: num(m.i, 0, 9) | 0, lv: num(m.lv, 1, 30) | 0, x: num(m.x, -2e3, 2e3), z: num(m.z, -2e3, 2e3), dg: clean(m.dg, 16), ev: clean(m.ev, 16), d: Array.isArray(m.d) ? m.d.slice(0, 24).map((p) => [num(p && p[0], 0, 999) | 0, num(p && p[1], 0, 1e7)]) : void 0 }, ws);
      return;
    }
  }
  webSocketClose(ws) {
    const a = ws.deserializeAttachment();
    if (!a || !a.gid) return;
    const gid = a.gid;
    a.gid = null;
    try {
      ws.serializeAttachment(a);
    } catch (e) {
    }
    for (const x of this.members(gid)) if (x.w !== ws) this.send(x.w, { t: "gsys", msg: `${a.name} went offline.` });
    this.roster(gid);
  }
  webSocketError(ws) {
    this.webSocketClose(ws);
  }
};
var AH_DAYS = 2;
var AH_CUT = 0.05;
var AH_MAX = 12;
var ID_RE = /^[a-z0-9_]{1,24}$/;
var OWN_RE = /^[a-z0-9]{16,40}:[0-4]$/;
function cleanItem(it) {
  if (!it || typeof it !== "object") return null;
  if (!it.gear) {
    if (!ID_RE.test(it.id || "")) return null;
    return { id: it.id, n: Math.max(1, Math.min(50, it.n | 0)) };
  }
  const g = it.gear;
  if (!g || typeof g !== "object") return null;
  const st = {};
  for (const k of ["sta", "might", "crit", "wdmg", "spd", "arm"]) if (g.stats && Number.isFinite(+g.stats[k])) st[k] = Math.max(0, Math.min(k === "crit" ? 12 : 400, Math.round(+g.stats[k])));
  const slot = ["head", "chest", "paws", "charm", "weapon"].includes(g.slot) ? g.slot : null;
  if (!slot) return null;
  return { gear: { name: clean(g.name, 48), slot, rar: Math.max(0, Math.min(5, g.rar | 0)), ilvl: Math.max(1, Math.min(30, g.ilvl | 0)), req: Math.max(1, Math.min(20, g.req | 0)), stats: st, sell: Math.max(0, Math.min(1e5, g.sell | 0)), icon: clean(g.icon, 4), cls: g.cls ? clean(g.cls, 12) : null, set: g.set ? clean(g.set, 12) : null, desc: g.desc ? clean(g.desc, 90) : null, hone: Math.max(0, Math.min(5, g.hone | 0)) } };
}
__name(cleanItem, "cleanItem");
var AH = class {
  static {
    __name(this, "AH");
  }
  constructor(ctx, env) {
    this.ctx = ctx;
    this.env = env;
    this.sql = ctx.storage.sql;
    this.sql.exec(`CREATE TABLE IF NOT EXISTS chars (owner TEXT, name TEXT, cls TEXT, lv INTEGER, first INTEGER, last INTEGER, logins INTEGER, PRIMARY KEY (owner, name))`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS lst (id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT, sname TEXT, item TEXT, name TEXT, cat TEXT, rar INTEGER, lv INTEGER, price INTEGER, t INTEGER)`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS mail (id INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT, money INTEGER, item TEXT, note TEXT, t INTEGER)`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS houses (id TEXT PRIMARY KEY, owner TEXT, oname TEXT, paid INTEGER, up INTEGER, t INTEGER, seen INTEGER, ask INTEGER)`);
    this.sql.exec(`CREATE TABLE IF NOT EXISTS hbids (id INTEGER PRIMARY KEY AUTOINCREMENT, house TEXT, bidder TEXT, bname TEXT, amt INTEGER, t INTEGER)`);
  }
  expire(now) {
    const cut = now - AH_DAYS * 864e5;
    const rows = this.sql.exec("SELECT * FROM lst WHERE t < ?", cut).toArray();
    for (const r of rows) {
      this.sql.exec("INSERT INTO mail (owner, money, item, note, t) VALUES (?,?,?,?,?)", r.owner, 0, r.item, `Your ${r.name} did not sell and came back.`, now);
      this.sql.exec("DELETE FROM lst WHERE id = ?", r.id);
    }
  }
  async fetch(req) {
    const u = new URL(req.url), op = u.pathname.slice(7), now = Date.now();
    this.expire(now);
    let b = {};
    if (req.method === "POST") {
      try {
        b = await req.json();
      } catch (e) {
        return Response.json({ err: "bad json" }, { status: 400 });
      }
    }
    const own = String(b.owner || u.searchParams.get("owner") || "");
    const okOwn = OWN_RE.test(own);
    const out = /* @__PURE__ */ __name((o, st = 200) => Response.json(o, { status: st, headers: { "cache-control": "no-store" } }), "out");
    const row = /* @__PURE__ */ __name((r) => ({ id: r.id, sname: r.sname, item: JSON.parse(r.item), price: r.price, left: Math.max(0, r.t + AH_DAYS * 864e5 - now), mine: r.owner === own }), "row");
    if (op === "seen") {
      if (!okOwn) return out({ err: "Who are you?" }, 400);
      const name = String(b.name || "").replace(/[<>]/g, "").slice(0, 14), cls = String(b.cls || "").replace(/[^a-z]/g, "").slice(0, 16), lv = Math.max(1, Math.min(20, b.lv | 0));
      if (!name) return out({ err: "no name" }, 400);
      this.sql.exec("INSERT INTO chars (owner, name, cls, lv, first, last, logins) VALUES (?, ?, ?, ?, ?, ?, 1) ON CONFLICT(owner, name) DO UPDATE SET cls = excluded.cls, lv = excluded.lv, last = excluded.last, logins = logins + ?", own, name, cls, lv, now, now, b.login ? 1 : 0);
      return out({ ok: 1 });
    }
    if (op === "roster") {
      // Admin only. ADMIN_KEY is a Worker secret (wrangler secret put ADMIN_KEY), never in source.
      // Send it as "Authorization: Bearer <key>". Deleting needs POST {"del": "<owner>"}.
      if (!(await adminOk(req, this.env))) return out({ err: "no" }, 403);
      if (req.method === "POST" && typeof b.del === "string" && OWN_RE.test(b.del)) this.sql.exec("DELETE FROM chars WHERE owner = ?", b.del);
      return out({ chars: this.sql.exec("SELECT * FROM chars ORDER BY last DESC").toArray() });
    }
    if (op.startsWith("house/")) return this.house(op.slice(6), b, u, own, okOwn, now, out);
    if (op === "list") {
      const q = "%" + String(u.searchParams.get("q") || "").toLowerCase().replace(/[%_]/g, "").slice(0, 30) + "%", cat = String(u.searchParams.get("cat") || ""), sort = u.searchParams.get("sort") === "price" ? "price ASC" : "id DESC";
      const rows = cat ? this.sql.exec(`SELECT * FROM lst WHERE lower(name) LIKE ? AND cat = ? ORDER BY ${sort} LIMIT 60`, q, cat).toArray() : this.sql.exec(`SELECT * FROM lst WHERE lower(name) LIKE ? ORDER BY ${sort} LIMIT 60`, q).toArray();
      const n = this.sql.exec("SELECT count(*) AS n FROM lst").one().n;
      return out({ rows: rows.map(row), n });
    }
    if (!okOwn) return out({ err: "Who are you?" }, 400);
    if (op === "mine") return out({ rows: this.sql.exec("SELECT * FROM lst WHERE owner = ? ORDER BY id DESC", own).toArray().map(row), mail: this.sql.exec("SELECT count(*) AS n FROM mail WHERE owner = ?", own).one().n });
    if (op === "mail") {
      const rows = this.sql.exec("SELECT * FROM mail WHERE owner = ? ORDER BY id", own).toArray();
      this.sql.exec("DELETE FROM mail WHERE owner = ?", own);
      return out({ mail: rows.map((r) => ({ money: r.money, item: r.item ? JSON.parse(r.item) : null, note: r.note })) });
    }
    if (req.method !== "POST") return out({ err: "POST please" }, 405);
    if (op === "post") {
      const it = cleanItem(b.item);
      const price = Math.floor(+b.price);
      if (!it) return out({ err: "That item cannot be sold here." }, 400);
      if (!(price >= 1 && price <= 1e7)) return out({ err: "Pick a price between 1c and 1000g." }, 400);
      if (this.sql.exec("SELECT count(*) AS n FROM lst WHERE owner = ?", own).one().n >= AH_MAX) return out({ err: `You can only have ${AH_MAX} auctions at once.` }, 400);
      const name = it.gear ? it.gear.name : clean(b.name || it.id, 40), cat = it.gear ? "gear" : clean(b.cat || "misc", 10), rar = it.gear ? it.gear.rar : Math.max(0, Math.min(5, b.rar | 0)), lv = it.gear ? it.gear.req : 1;
      this.sql.exec("INSERT INTO lst (owner, sname, item, name, cat, rar, lv, price, t) VALUES (?,?,?,?,?,?,?,?,?)", own, clean(b.sname, 14) || "Myo", JSON.stringify(it), name, cat, rar, lv, price, now);
      return out({ ok: 1 });
    }
    if (op === "buy") {
      const r = this.sql.exec("SELECT * FROM lst WHERE id = ?", b.id | 0).toArray()[0];
      if (!r) return out({ err: "Someone else bought that first!" }, 409);
      if (r.owner === own) return out({ err: "That is your own auction." }, 400);
      if ((b.price | 0) !== r.price) return out({ err: "The price changed. Refresh and try again." }, 409);
      this.sql.exec("DELETE FROM lst WHERE id = ?", r.id);
      const pay = Math.floor(r.price * (1 - AH_CUT));
      this.sql.exec("INSERT INTO mail (owner, money, item, note, t) VALUES (?,?,?,?,?)", r.owner, pay, null, `Your ${r.name} sold for ${r.price}c (you get ${pay}c after the 5% fee).`, now);
      return out({ ok: 1, item: JSON.parse(r.item), price: r.price });
    }
    if (op === "cancel") {
      const r = this.sql.exec("SELECT * FROM lst WHERE id = ? AND owner = ?", b.id | 0, own).toArray()[0];
      if (!r) return out({ err: "Not found" }, 404);
      this.sql.exec("DELETE FROM lst WHERE id = ?", r.id);
      return out({ ok: 1, item: JSON.parse(r.item) });
    }
    return out({ err: "Unknown" }, 404);
  }
  mailTo(owner, money, note, now) {
    this.sql.exec("INSERT INTO mail (owner, money, item, note, t) VALUES (?,?,?,?,?)", owner, Math.floor(money), null, note, now);
  }
  hExpire(now) {
    const stale = this.sql.exec("SELECT * FROM houses WHERE seen < ?", now - 30 * 864e5).toArray();
    for (const h of stale) {
      this.mailTo(h.owner, h.paid, `You were away for 30 days, so your house went back on the market. Here is the ${h.paid}c you paid for it.`, now);
      this.hRefundBids(h.id, now, "The house you bid on changed hands.");
      this.sql.exec("DELETE FROM houses WHERE id = ?", h.id);
    }
  }
  hRefundBids(house, now, note) {
    for (const bd of this.sql.exec("SELECT * FROM hbids WHERE house = ?", house).toArray()) this.mailTo(bd.bidder, bd.amt, `${note} Your ${bd.amt}c bid came back.`, now);
    this.sql.exec("DELETE FROM hbids WHERE house = ?", house);
  }
  hTransfer(h, to, tname, amt, now) {
    this.mailTo(h.owner, Math.floor(amt * 0.95), `Your house sold for ${amt}c (you get ${Math.floor(amt * 0.95)}c after the 5% fee).`, now);
    for (const bd of this.sql.exec("SELECT * FROM hbids WHERE house = ? AND bidder != ?", h.id, to).toArray()) this.mailTo(bd.bidder, bd.amt, `Someone else got the house. Your ${bd.amt}c bid came back.`, now);
    this.sql.exec("DELETE FROM hbids WHERE house = ?", h.id);
    this.sql.exec("UPDATE houses SET owner = ?, oname = ?, paid = ?, t = ?, seen = ?, ask = 0 WHERE id = ?", to, tname, amt, now, now, h.id);
  }
  house(op, b, u, own, okOwn, now, out) {
    this.hExpire(now);
    const HID = /^[a-z0-9_]{1,24}$/;
    const id = String(b.id || u.searchParams.get("id") || "");
    const name = clean(b.name, 14) || "Myo";
    if (op === "list") {
      if (okOwn) this.sql.exec("UPDATE houses SET seen = ? WHERE owner = ?", now, own);
      const rows = this.sql.exec("SELECT * FROM houses").toArray().map((h2) => {
        const bids = this.sql.exec("SELECT bname, amt, bidder FROM hbids WHERE house = ? ORDER BY amt DESC", h2.id).toArray();
        return { id: h2.id, oname: h2.oname, mine: h2.owner === own, up: h2.up, ask: h2.ask, paid: h2.paid, top: bids[0] ? bids[0].amt : 0, bids: h2.owner === own ? bids.map((x) => ({ bname: x.bname, amt: x.amt, k: x.bidder.slice(-8) })) : [], myBid: (bids.find((x) => x.bidder === own) || {}).amt || 0 };
      });
      return out({ rows, mail: okOwn ? this.sql.exec("SELECT count(*) AS n FROM mail WHERE owner = ?", own).one().n : 0 });
    }
    if (!okOwn) return out({ err: "Who are you?" }, 400);
    if (!HID.test(id)) return out({ err: "Unknown house" }, 400);
    if (req_method_post(b) === false) return out({ err: "POST please" }, 405);
    const h = this.sql.exec("SELECT * FROM houses WHERE id = ?", id).toArray()[0];
    const mineN = this.sql.exec("SELECT count(*) AS n FROM houses WHERE owner = ?", own).one().n;
    if (op === "buy" || op === "claim") {
      if (h) return out({ err: h.owner === own ? "You already own it." : `${h.oname} already owns this house.`, owner: h.oname }, 409);
      if (mineN >= 3) return out({ err: "You can own up to 3 houses." }, 400);
      const price = Math.max(1, Math.min(1e7, b.price | 0));
      this.sql.exec("INSERT INTO houses (id, owner, oname, paid, up, t, seen, ask) VALUES (?,?,?,?,?,?,?,0)", id, own, name, price, Math.max(0, Math.min(5, b.up | 0)), now, now);
      return out({ ok: 1 });
    }
    if (!h) return out({ err: "Nobody owns this house." }, 404);
    if (op === "up") {
      if (h.owner !== own) return out({ err: "Not yours" }, 403);
      this.sql.exec("UPDATE houses SET up = ? WHERE id = ?", Math.max(0, Math.min(5, b.up | 0)), id);
      return out({ ok: 1 });
    }
    if (op === "ask") {
      if (h.owner !== own) return out({ err: "Not yours" }, 403);
      this.sql.exec("UPDATE houses SET ask = ? WHERE id = ?", Math.max(0, Math.min(1e8, b.ask | 0)), id);
      return out({ ok: 1 });
    }
    if (op === "release") {
      if (h.owner !== own) return out({ err: "Not yours" }, 403);
      this.hRefundBids(id, now, "The owner took the house off the market.");
      this.sql.exec("DELETE FROM houses WHERE id = ?", id);
      return out({ ok: 1 });
    }
    if (op === "bid") {
      if (h.owner === own) return out({ err: "That is your house." }, 400);
      if (mineN >= 3) return out({ err: "You can own up to 3 houses." }, 400);
      const amt = Math.max(1, Math.min(1e8, b.amt | 0));
      const old = this.sql.exec("SELECT * FROM hbids WHERE house = ? AND bidder = ?", id, own).toArray()[0];
      if (old) {
        this.sql.exec("DELETE FROM hbids WHERE id = ?", old.id);
      }
      this.sql.exec("INSERT INTO hbids (house, bidder, bname, amt, t) VALUES (?,?,?,?,?)", id, own, name, amt, now);
      return out({ ok: 1, refund: old ? old.amt : 0 });
    }
    if (op === "withdraw") {
      const old = this.sql.exec("SELECT * FROM hbids WHERE house = ? AND bidder = ?", id, own).toArray()[0];
      if (!old) return out({ err: "No bid" }, 404);
      this.sql.exec("DELETE FROM hbids WHERE id = ?", old.id);
      return out({ ok: 1, refund: old.amt });
    }
    if (op === "buyout") {
      if (h.owner === own) return out({ err: "That is your house." }, 400);
      if (!h.ask) return out({ err: "Not for sale" }, 400);
      if ((b.amt | 0) !== h.ask) return out({ err: "The price changed." }, 409);
      if (mineN >= 3) return out({ err: "You can own up to 3 houses." }, 400);
      const myOld = this.sql.exec("SELECT * FROM hbids WHERE house = ? AND bidder = ?", id, own).toArray()[0];
      if (myOld) {
        this.sql.exec("DELETE FROM hbids WHERE id = ?", myOld.id);
        this.mailTo(own, myOld.amt, `Your ${myOld.amt}c bid came back.`, now);
      }
      this.hTransfer(h, own, name, h.ask, now);
      return out({ ok: 1, up: h.up });
    }
    if (op === "accept") {
      if (h.owner !== own) return out({ err: "Not yours" }, 403);
      const bd = this.sql.exec("SELECT * FROM hbids WHERE house = ? ORDER BY amt DESC", id).toArray().find((x) => x.bidder.slice(-8) === String(b.k || ""));
      if (!bd) return out({ err: "That bid is gone." }, 404);
      this.hTransfer(h, bd.bidder, bd.bname, bd.amt, now);
      return out({ ok: 1 });
    }
    return out({ err: "Unknown" }, 404);
  }
};
async function adminOk(req, env) {
  const key = env && env.ADMIN_KEY;
  if (typeof key !== "string" || key.length < 24) return false;
  const got = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
  if (!got) return false;
  // constant-time compare of SHA-256 digests
  const enc = new TextEncoder();
  const [a, b] = await Promise.all([crypto.subtle.digest("SHA-256", enc.encode(got)), crypto.subtle.digest("SHA-256", enc.encode(key))]);
  const x = new Uint8Array(a), y = new Uint8Array(b);
  let d = 0;
  for (let i = 0; i < x.length; i++) d |= x[i] ^ y[i];
  return d === 0;
}
__name(adminOk, "adminOk");
function req_method_post(b) {
  return b && typeof b === "object";
}
__name(req_method_post, "req_method_post");
export {
  AH,
  Hub,
  Room,
  worker_default as default
};
