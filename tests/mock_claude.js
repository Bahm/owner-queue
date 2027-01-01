// A stand-in for claude.ai's window.claude (db, user, downloads) for the page tests. The store lives in
// sessionStorage, so it survives a reload the way the real one does. Seed it with sessionStorage __mockdb (path -> record) and __mockcfg ({me, isOwner, names, noDb, downloads, comments}).
(() => {
  if (window !== window.top && window.name !== "queue") return;     // not inside a test build's iframe, only the queue's own
  const KEY = "__mockdb";
  const cfg = JSON.parse(sessionStorage.getItem("__mockcfg") || "{}");
  let data = JSON.parse(sessionStorage.getItem(KEY) || "{}");
  const listeners = [];
  const save = () => sessionStorage.setItem(KEY, JSON.stringify(data));
  const clone = (v) => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)));
  const depth = (p) => p.split("/").length;
  function snap(p) { const d = data[p]; return { id: p.split("/").pop(), exists: d !== undefined, data: () => clone(d), metadata: { fromCache: false, hasPendingWrites: false } }; }
  function colDocs(path) { return Object.keys(data).filter((p) => p.startsWith(path + "/") && depth(p) === depth(path) + 1).sort().map(snap); }
  // __mockSubDelay ({path: ms}) holds back a listener's snapshots, as a slow network does: the real store gives no order.
  function deliver(l) {
    setTimeout(() => {
      if (!listeners.includes(l)) return;
      if (l.kind === "col") { const docs = colDocs(l.path); l.fn({ docs, size: docs.length, empty: !docs.length, docChanges: () => [], metadata: {} }); }
      else l.fn(snap(l.path));
    }, (window.__mockSubDelay || {})[l.path] || 0);
  }
  function notify(path) {                // only the listeners a write concerns, as the real store does
    const parent = path.split("/").slice(0, -1).join("/");
    for (const l of [...listeners]) if (l.path === path || l.path === parent) deliver(l);
  }
  function log(entry) { window.__writes = (window.__writes || []).concat([entry]); }
  // __mockFail fails every write; __mockFailPath (a path prefix) and __mockDelay ({prefix: ms}) fail or slow some, so a
  // test can show what a page does when one save fails or lands late (the real store gives no order between documents).
  async function guard(path) {
    if (window.__mockFail) throw window.__mockFail;
    const slow = Object.entries(window.__mockDelay || {}).find(([prefix]) => path.startsWith(prefix));
    if (slow) await new Promise((r) => setTimeout(r, slow[1]));
    if (window.__mockFailPath && path.startsWith(window.__mockFailPath)) throw { code: "unavailable_for_test", message: "failed for the test" };
    const me = cfg.me === undefined ? "u_owner" : cfg.me;
    const owner = cfg.isOwner === undefined ? true : cfg.isOwner;
    if (!owner && !(path === "people/" + me || path.startsWith("people/" + me + "/"))) throw { code: "invalid_argument", message: "refused by the access rules" };
  }
  // Writes under way, so a test can wait for the store to settle instead of for a fixed time (a fixed wait fails on a
  // slow machine and wastes time on a fast one).
  window.__mockBusy = 0; window.__mockIdleSince = 0;
  async function busy(fn) {
    window.__mockBusy++;
    try { return await fn(); } finally { if (--window.__mockBusy === 0) window.__mockIdleSince = performance.now(); }
  }
  function docRef(path) {
    return {
      id: path.split("/").pop(), path,
      get: async () => snap(path),
      set: (d) => busy(async () => { await guard(path); data[path] = clone(d); save(); log({ op: "set", path, d: clone(d) }); notify(path); }),
      // As the real store: update merges, and refuses a record that doesn't exist.
      update: (d) => busy(async () => { await guard(path); if (data[path] === undefined) throw { code: "invalid_argument", message: "no such document" }; data[path] = { ...data[path], ...clone(d) }; save(); log({ op: "update", path, d: clone(d) }); notify(path); }),
      delete: () => busy(async () => { await guard(path); delete data[path]; save(); log({ op: "delete", path }); notify(path); }),
      onSnapshot: (fn) => { const l = { kind: "doc", path, fn }; listeners.push(l); deliver(l); return () => listeners.splice(listeners.indexOf(l), 1); },
      collection: (sub) => colRef(path + "/" + sub),
    };
  }
  function colRef(path) {
    return {
      path, doc: (id) => docRef(path + "/" + id),
      onSnapshot: (fn) => { const l = { kind: "col", path, fn }; listeners.push(l); deliver(l); return () => listeners.splice(listeners.indexOf(l), 1); },
      get: async () => { const docs = colDocs(path); return { docs, size: docs.length, empty: !docs.length }; },
    };
  }
  const db = { doc: docRef, collection: colRef };
  const user = {
    id: async () => (cfg.me === undefined ? "u_owner" : cfg.me),
    isOwner: async () => (cfg.isOwner === undefined ? true : cfg.isOwner),
    canEdit: async () => true,
    profiles: async (ids) => Object.fromEntries([].concat(ids).map((id) => [id, { id, name: (cfg.names || {})[id] || "" }])),
  };
  // As claude.ai: a comment goes to Claude only soon after a real press. __sendFail (a code) refuses it, __canSend (as
  // no_session) says why it can't go, __sendHold (a
  // promise) keeps it waiting, as while the viewer is asked whether the page may comment as them.
  const comments = {
    canSendToClaude: async () => window.__canSend || "available",
    anchorFor: async (e) => { if (!e || !e.isConnected) throw { code: "invalid" }; return { path: "#" + e.id, x: 0, y: 0 }; },
    sendToClaude: async (t) => {
      if (!navigator.userActivation.isActive || window.__canSend) throw { code: "claude_unavailable" };
      if (window.__sendHold) await window.__sendHold;
      if (window.__sendFail) throw { code: window.__sendFail };
      window.__sent = (window.__sent || []).concat([{ ...clone(t), submittedAt: (data["people/" + (cfg.me || "u_owner")] || {}).submittedAt }]);
      return { threadId: "t1", commentId: "c1" };
    },
  };
  window.__mock = {
    set(path, d) { data[path] = clone(d); save(); notify(path); },
    del(path) { delete data[path]; save(); notify(path); },
    get(path) { return clone(data[path]); },
    paths() { return Object.keys(data).sort(); },
  };
  window.claude = {
    use: async (name) => {
      (window.__used = window.__used || []).push(name);
      if (name === "comments") return cfg.comments ? comments : null;
      if (name === "db") return cfg.noDb ? null : db;
      if (name === "user") return user;
      if (name === "downloads") return cfg.downloads ? { save: async (x) => { if (window.__saveFail) throw window.__saveFail; window.__saved = x.filename; window.__savedData = x.data; } } : null;
      return null;
    },
  };
})();
