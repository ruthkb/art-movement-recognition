// What a room is, and what it gets. Both visual directions host rooms through this interface, so
// a room is written once and later sessions work inside one folder of src/rooms/ only.
//
//   export default {
//     id: 'cloud',
//     async mount(ctx) { …; return { unmount() { return handoff }, … } },
//   };
//
// ctx.slots      elements the room fills: heading (inside the room's heading element), lead,
//                controls, figure (position: relative; the stage and the room's labels live here),
//                reading (the same facts as text), note
// ctx.port       this room's port to the single WebGL stage (core/stage.js)
// ctx.data       loader for the data contract (core/data.js)
// ctx.t, ctx.fmt text in the page's language, and number formats (core/text.js)
// ctx.options    how the direction wants this room, e.g. { layout: 'pair' }
// ctx.state      get(key), set({ key: value }): kept in the address, so a view can be shared
// ctx.from       null, or { room, …handoff } from the room just left, to continue its movement
// ctx.say(text)  tells screen readers what changed
// ctx.signal     aborted on unmount: pass it to addEventListener and fetch
//
// unmount() stops everything and may return a handoff object. The host empties the slots and
// disposes of the port.

export function createState(id, write) {
  const params = new URLSearchParams(location.hash.split('?')[1] ?? '');
  const mine = location.hash.slice(1).split('?')[0] === id;
  const now = new Map(mine ? params : []);
  return {
    get: (k) => now.get(k) ?? null,
    set(values) {
      for (const [k, v] of Object.entries(values)) if (v === null || v === undefined) now.delete(k); else now.set(k, String(v));
      write(id, now);
    },
    get query() { const q = new URLSearchParams([...now]).toString(); return q ? `?${q}` : ''; },
  };
}

/** Builds the context, mounts, and gives back a handle the host can close. */
export function openRoom(room, { stage, data, text, slots, options = {}, from = null, say, writeHash }) {
  const abort = new AbortController();
  const port = stage.port(slots.figure);
  const ctx = {
    id: room.id, slots, port, data, t: text.t, fmt: text.fmt, lang: text.lang, options, from, say,
    state: createState(room.id, writeHash), signal: abort.signal,
  };
  let mounted = null, closed = false;
  const handle = {
    id: room.id, port, state: ctx.state,
    close() {
      if (closed) return null;
      closed = true;
      const handoff = mounted?.unmount?.() ?? {};
      abort.abort();
      port.dispose();
      return { room: room.id, ...handoff };
    },
  };
  if (!stage.available) slots.figure.append(Object.assign(document.createElement('p'), { className: 'no-webgl', textContent: text.t('noWebgl') }));
  handle.ready = room.mount(ctx).then((m) => { mounted = m; if (closed) m?.unmount?.(); });
  return handle;
}
