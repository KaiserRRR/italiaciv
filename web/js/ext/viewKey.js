// The "view" URL key is shared by the full-screen modes (view=city, view=quartieri). app.hash allows one handler per
// key, so each mode registers here and one dispatcher owns the key: get() is the first mode that is open, set(v)
// reaches every mode, and each one opens itself on its own value and closes itself on any other.
export function registerView(app, name, h) {
  const reg = (app.viewModes ??= new Map());
  reg.set(name, h);
  if (reg.dispatcher) {
    // a mode installed after the page loaded still has to see the view named in the link
    const v = app.hash.value("view");
    if (v) queueMicrotask(() => h.set(v));
    return;
  }
  reg.dispatcher = true;
  app.hash.register("view", {
    get() {
      for (const m of reg.values()) {
        if (!m.get) continue;
        const v = m.get();
        if (v) return v;
      }
      return null;
    },
    set(v) {
      for (const m of reg.values()) m.set(v);
    },
  });
}
