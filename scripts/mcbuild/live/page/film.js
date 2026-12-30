// A film of the build: it rises block by block while the camera goes round, and comes out as an MP4. No library.
"use strict";

const SHAPES = {wide: [1920, 1080], square: [1080, 1080], tall: [1080, 1920]};
const FPS = 30, LENS = 40 * Math.PI / 180;
const BUILT = 0.62;                           // share of the film in which the build rises
const FALL = 0.45, DROP = 2.6;                // a block takes that many seconds to come down from that high

// --- when each block comes --------------------------------------------------------------------
const SOIL = /^(grass_block|dirt|coarse_dirt|rooted_dirt|podzol|mycelium|mud|muddy_mangrove_roots|dirt_path|farmland|sand|red_sand|gravel|clay|snow_block|powder_snow|moss_block|pale_moss_block|lava|(crimson|warped)_nylium|netherrack|soul_sand|soul_soil|end_stone)$/;
const ROCK = /^(stone|deepslate|cobbled_deepslate|andesite|granite|diorite|tuff|calcite|sandstone|red_sandstone|terracotta|bedrock|(smooth_)?basalt|blackstone|magma_block|dripstone_block|ice|packed_ice|blue_ice|cobblestone|mossy_cobblestone|.*_ore)$/;
const WET = /^(water|seagrass|tall_seagrass|kelp|kelp_plant|bubble_column)$/;

/** The height up to which each column [x, z, [[y, name], ...]] is land; -Infinity where there is none. */
function landOf(columns) {
  const at = (c, dx, dz) => columns.get((c.x + dx) + "," + (c.z + dz));
  let floor = Infinity, soils = [];
  for (const c of columns.values()) {          // what is piled up from the bottom without a gap, up to its last earth
    c.own.sort((a, b) => a[0] - b[0]);
    c.soil = c.rock = c.wet = -Infinity;
    let last = null, bare = true;
    for (const [y, name] of c.own) {
      if (last !== null && y !== last + 1) break;
      last = y;
      if (SOIL.test(name)) { c.soil = c.rock = y; c.wet = -Infinity; bare = true; }
      else if (WET.test(name)) c.wet = y;
      else if (bare &&= ROCK.test(name)) c.rock = y;
    }
    floor = Math.min(floor, c.own[0][0]);
    if (c.soil > -Infinity) soils.push(c.soil);
  }
  const usual = soils.sort((a, b) => a - b)[soils.length >> 1] ?? -Infinity, landscape = soils.length > columns.size * 0.4;
  for (const c of columns.values()) {          // bare rock is land up to the earth around it: above, it may be a wall
    c.level = c.soil;
    if (c.rock > c.soil) {
      let high = Math.max(c.soil, usual);
      for (let dx = -4; dx <= 4; dx++) for (let dz = -4; dz <= 4; dz++) high = Math.max(high, at(c, dx, dz)?.soil ?? -Infinity);
      c.level = Math.min(high, c.rock);
    }
    if (landscape && c.own[0][0] === floor) c.level = Math.max(c.level, floor);
  }
  for (const c of columns.values()) if (c.wet > c.level) {         // a lake has shores or water around; a waterfall stands alone
    const around = [[-1, -1], [-1, 0], [-1, 1], [0, -1], [0, 1], [1, -1], [1, 0], [1, 1]].map(d => at(c, ...d)).map(n => n ? Math.max(n.level, n.wet) : Infinity);
    c.lake = Math.min(c.wet, around.sort((a, b) => b - a)[5] + 1);
  }
  for (const c of columns.values()) if (c.lake > c.level) c.level = c.lake;
}

/** For each cell, -1 for the ground, which is there from the start, else 0 to 1: the lower ones first, turning round the middle. */
function risingOrder(cells, states) {
  const columns = new Map(), n = cells.length;
  cells.forEach(([x, y, z], i) => {
    const k = x + "," + z;
    if (!columns.has(k)) columns.set(k, {x, z, own: []});
    columns.get(k).own.push([y, states[i].replace(/^minecraft:/, "").replace(/\[.*/, ""), i]);
  });
  landOf(columns);
  const when = new Float32Array(n), rest = [];
  let lo = Infinity, hi = -Infinity, sx = 0, sz = 0;
  for (const c of columns.values()) for (const [y, , i] of c.own) {
    if (y <= c.level) when[i] = -1;
    else { rest.push(i); lo = Math.min(lo, y); hi = Math.max(hi, y); sx += c.x; sz += c.z; }
  }
  if (!rest.length) return [...when];
  sx /= rest.length; sz /= rest.length;
  const rank = new Float32Array(n);
  for (const i of rest) {
    const [x, y, z] = cells[i], turn = (Math.atan2(z - sz, x - sx) / (2 * Math.PI) + 1) % 1;
    rank[i] = y + 0.9 * turn + 0.05 * ((x * 7 + z * 13 + y * 5) % 7 + 7) % 7 / 7;
  }
  rest.sort((a, b) => rank[a] - rank[b]);
  rest.forEach((i, k) => { when[i] = 0.6 * (rank[i] - lo) / (hi - lo + 1) + 0.4 * k / Math.max(1, rest.length - 1); });
  const last = when[rest[rest.length - 1]] || 1;
  for (const i of rest) when[i] = Math.min(1, when[i] / last);
  return [...when];
}

// --- where the camera stands -----------------------------------------------------------------
/** The box [lo, hi] the picture is about: where most of these cells are, and all the height that stands there. */
function subject(cells) {
  const lo = [], hi = [];
  for (const a of [0, 2]) {
    const v = cells.map(c => c[a]).sort((p, q) => p - q), few = Math.floor(v.length * 0.12), from = v[few], to = v[v.length - 1 - few];
    const room = Math.max(3, (to - from) * 0.2);
    lo[a] = Math.max(v[0], Math.floor(from - room)); hi[a] = Math.min(v[v.length - 1], Math.ceil(to + room));
  }
  const there = cells.filter(c => c[0] >= lo[0] && c[0] <= hi[0] && c[2] >= lo[2] && c[2] <= hi[2]);
  lo[1] = there.reduce((m, c) => Math.min(m, c[1]), Infinity);
  hi[1] = there.reduce((m, c) => Math.max(m, c[1]), -Infinity);
  return [lo, hi];
}

/** How far the box lo..hi reaches in the picture: [left, right, bottom, top], 1 being the edge. The camera looks at its middle. */
function reach(lo, hi, dist, {yaw, pitch, fov, wide}) {
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch), t = Math.tan(fov / 2), out = [0, 0, 0, 0];
  for (let i = 0; i < 8; i++) {
    const [x, y, z] = [0, 1, 2].map(a => (i >> a & 1 ? 1 : -1) * (hi[a] + 1 - lo[a]) / 2);
    const deep = dist + x * sy * cp - y * sp - z * cy * cp;
    if (deep < 0.1) return [-9, 9, -9, 9];
    const h = (x * cy + z * sy) / deep / t / wide, v = (x * sy * sp + y * cp - z * cy * sp) / deep / t;
    out[0] = Math.min(out[0], h); out[1] = Math.max(out[1], h); out[2] = Math.min(out[2], v); out[3] = Math.max(out[3], v);
  }
  return out;
}

/** The distance from which the whole box shows, from every side when the camera turns. */
function fitting(lo, hi, {yaw, pitch, fov, wide, turn}) {
  const views = [...Array(turn ? 48 : 1).keys()].map(i => yaw + i / 48 * 2 * Math.PI);
  let near = 0, far = 40 + 40 * Math.hypot(...hi.map((v, i) => v - lo[i] + 1));
  for (let k = 0; k < 40; k++) {
    const d = (near + far) / 2;
    if (views.some(y => reach(lo, hi, d, {yaw: y, pitch, fov, wide}).some(v => Math.abs(v) > 0.9))) near = d; else far = d;
  }
  return far;
}

// --- the picture -----------------------------------------------------------------------------
const SKIES = {
  day: [[0, "#7fabc9"], [0.62, "#c9dbe0"], [1, "#b4c2bd"]],
  nether: [[0, "#35100f"], [0.38, "#c06a3c"], [0.6, "#d58a50"], [1, "#5e2016"]],
};
const HELL = /^(netherrack|(crimson|warped)_nylium|soul_sand|soul_soil)$/, EITHER = /^(lava|(smooth_)?basalt|blackstone|magma_block|gravel|nether_.*_ore)$/;

/** The sky over blocks with these names: that of the Nether when their land is from there. */
function skyOf(states) {
  let there = 0, here = 0;
  for (const s of states) {
    const name = s.replace(/^minecraft:|\[.*$/g, "");
    if (HELL.test(name)) there++;
    else if (!EITHER.test(name) && (SOIL.test(name) || ROCK.test(name) || name === "water")) here++;
  }
  return there > here && there >= states.length * 0.05 ? "nether" : "day";
}

const smooth = t => { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); };

/** Words on as few lines as fit in `most`, the lines about as long as each other. */
function wrapped(text, most, measure) {
  const fill = room => {
    const lines = [""];
    for (const w of text.split(" ")) {
      const last = lines.length - 1, longer = lines[last] ? lines[last] + " " + w : w;
      if (lines[last] && measure(longer) > room) lines.push(w); else lines[last] = longer;
    }
    return lines;
  };
  let lines = fill(most);
  for (let room = most; room > most * 0.3; room -= most / 40) {
    const next = fill(room);
    if (next.length > lines.length || next.some(l => measure(l) > room)) break;
    lines = next;
  }
  return lines;
}

class FilmScene extends Scene {
  /** The build of another scene, drawn on its own canvas so that the user's view stays as it is. */
  constructor(from) {
    super(document.createElement("canvas"));
    this.fov = LENS;
    this.pixels = [16, 16];
    this.textures = from.textures;
    this.upload(this.textures.map((_, i) => i));
    this.states = from.states; this.models = from.models;
    const cells = [], states = [], where = [];
    for (const [k, c] of from.chunks) {
      const mine = {at: c.at, cells: c.cells.slice(), used: c.used, mesh: null, when: new Float32Array(SIZE ** 3)};
      this.chunks.set(k, mine);
      this.stale.add(mine);
      for (let i = 0; i < mine.cells.length; i++) if (mine.cells[i]) {
        cells.push([c.at[0] + (i & 15), c.at[1] + (i >> 4 & 15), c.at[2] + (i >> 8)]);
        states.push(this.states[mine.cells[i]]);
        where.push([mine, i]);
      }
    }
    const when = risingOrder(cells, states), green = /leaves|_log$|_wood$|sapling|grass$|fern|vine|flower|poppy|dandelion|daisy|tulip|bluet|allium|orchid|_of_the_valley|rose|lilac|peony|petals|kelp|sugar_cane|mushroom|bush|azalea|litter|cobweb|moss_carpet|^minecraft:snow$/;
    where.forEach(([c, i], k) => { c.when[i] = when[k]; });
    this.coming = [...cells.keys()].filter(k => when[k] >= 0).sort((a, b) => when[a] - when[b]).map(k => ({p: cells[k], t: when[k], id: where[k][0].cells[where[k][1]]}));
    const built = this.coming.filter(b => !green.test(this.states[b.id].replace(/\[.*/, "")));      // trees may leave the picture, not the house
    [this.lo, this.hi] = subject((built.length > 20 ? built : this.coming.length ? this.coming : cells.map(p => ({p}))).map(b => b.p));
    this.sky = skyOf(states);
    this.settled = 0;                          // blocks of `coming` that are in place
    this.now = -1;
  }

  listen() {}
  draw() {}
  size() { return this.pixels; }

  seen(x, y, z) {
    const c = this.chunk(x, y, z);
    if (!c) return 0;
    const at = (x & 15) | (y & 15) << 4 | (z & 15) << 8;
    return c.when[at] <= this.now ? c.cells[at] : 0;
  }

  /** Put in place all that has come at `t` (0 to 1); `fall` is how long a block is on its way. */
  rise(t, fall) {
    const from = this.settled;
    if (t < this.now) { this.settled = 0; for (const c of this.chunks.values()) this.stale.add(c); }
    this.now = Math.max(-0.5, t);
    while (this.settled < this.coming.length && this.coming[this.settled].t <= this.now) this.settled++;
    for (let i = from; i < this.settled; i++) {
      const [x, y, z] = this.coming[i].p;
      this.touch(x, y, z);
      for (const [a, b, c] of NORMAL) this.touch(x + a, y + b, z + c);
      for (const a of [-1, 1]) for (const c of [-1, 1]) this.touch(x + a, y, z + c);
    }
    const out = [{v: [], n: 0, i: []}, {v: [], n: 0, i: []}], color = new Uint8Array(4), word = new Uint32Array(color.buffer);
    for (let k = this.settled; k < this.coming.length && this.coming[k].t <= this.now + fall; k++) {
      const {p: [x, y, z], t: end, id} = this.coming[k], left = (end - this.now) / fall, up = DROP * left * left;
      for (const [pos, uv, tex, tint, face] of this.models[id].q) {
        const o = out[this.textures[tex].soft ? 1 : 0], n = o.n;
        color[0] = tint[0]; color[1] = tint[1]; color[2] = tint[2]; color[3] = 255 * LIGHT[face];
        for (let j = 0; j < 4; j++) o.v.push(x + pos[j * 3], y + pos[j * 3 + 1] + up, z + pos[j * 3 + 2], uv[j * 2], uv[j * 2 + 1], tex, word[0]);
        o.i.push(n, n + 1, n + 2, n, n + 2, n + 3);
        o.n += 4;
      }
    }
    const flying = this.chunks.get("flying") ?? {at: [0, 0, 0], cells: [], used: 0, mesh: null};
    this.free(flying);
    flying.mesh = out.map(o => o.n ? this.mesh(o) : null);
    this.chunks.set("flying", flying);
  }

  inView(m, at) { return at === this.chunks.get("flying")?.at || super.inView(m, at); }

  close() {
    for (const c of this.chunks.values()) this.free(c);
    this.gl.getExtension("WEBGL_lose_context")?.loseContext();
  }
}

/** Draws the film picture after picture on `canvas`. */
class Film {
  constructor(scene, options = {}) {
    if (![...scene.chunks.values()].some(c => c.used)) throw new Error("empty");
    this.canvas = document.createElement("canvas");
    this.scene = new FilmScene(scene);
    this.view = {yaw: scene.yaw, pitch: scene.pitch};
    this.set(options);
  }

  set({shape = "wide", seconds = 10, text = "", turn = true, sky = "auto"}) {
    Object.assign(this, {seconds, text, turn, sky: SKIES[sky] ? sky : this.scene.sky, frames: Math.round(seconds * FPS)});
    [this.w, this.h] = SHAPES[shape];
    this.canvas.width = this.w; this.canvas.height = this.h;
    this.pen = this.canvas.getContext("2d", {alpha: false});
    const s = this.scene;
    s.pixels = [this.w, this.h];               // twice as fine looks the same and takes three times as long
    this.yaw = this.view.yaw;
    const low = s.hi[1] - s.lo[1] < Math.max(s.hi[0] - s.lo[0], s.hi[2] - s.lo[2]) / 2;
    const above = shape === "tall" && low ? 0.25 : 0;        // a wide, low build fills a tall picture better from higher up
    this.pitch = turn ? Math.max(0.2, Math.min(0.6, this.view.pitch)) + above : Math.max(-0.2, Math.min(1.2, this.view.pitch));
    this.far = fitting(s.lo, s.hi, {yaw: this.yaw, pitch: this.pitch, fov: LENS, wide: this.w / this.h, turn});
    this.middle = s.lo.map((v, i) => (v + s.hi[i] + 1) / 2);
  }

  /** What the film ends on. */
  still() { return this.picture(this.frames - 1); }

  /** Draw picture i of this.frames. */
  picture(i) {
    const s = this.scene, at = i / Math.max(1, this.frames - 1), lead = 0.4 / this.seconds, grown = (at - lead) / BUILT;
    s.rise(at < lead ? -0.5 : grown >= 1 ? 1 : grown, FALL / this.seconds / BUILT);
    const near = smooth(grown), tall = s.hi[1] - s.lo[1] + 1;
    s.yaw = this.yaw + (this.turn ? 2 * Math.PI * (0.75 * at + 0.25 * smooth(at)) : 0);
    s.pitch = this.pitch;
    s.dist = this.far * (0.76 + 0.24 * near);
    s.target = [this.middle[0], this.middle[1] - tall * 0.16 * (1 - near) - (this.text ? this.far * 0.03 : 0), this.middle[2]];
    s.frame(0);
    const p = this.pen, sky = p.createLinearGradient(0, 0, 0, this.h);
    for (const [k, c] of SKIES[this.sky]) sky.addColorStop(k, c);
    p.fillStyle = sky;
    p.fillRect(0, 0, this.w, this.h);
    p.drawImage(s.canvas, 0, 0, this.w, this.h);
    if (this.text) this.caption(Math.min(1, at * this.seconds / 0.6));
    return this.canvas;
  }

  caption(show) {
    const p = this.pen, size = Math.round(Math.min(this.w, this.h) * 0.042);
    p.font = `600 ${size}px "Segoe UI", system-ui, sans-serif`;
    const lines = wrapped(this.text, this.w * 0.82, s => p.measureText(s).width);
    const wide = Math.max(...lines.map(l => p.measureText(l).width)) + size * 1.6, high = lines.length * size * 1.3 + size * 0.9;
    const x = (this.w - wide) / 2, y = this.h * (this.h > this.w ? 0.86 : 0.94) - high;      // phones cover the very bottom
    p.globalAlpha = show;
    p.fillStyle = "#182026d9";
    p.beginPath(); p.roundRect(x, y, wide, high, size * 0.5); p.fill();
    p.fillStyle = "#f2f6f5"; p.textAlign = "center"; p.textBaseline = "middle";
    lines.forEach((l, i) => p.fillText(l, this.w / 2, y + size * 0.45 + size * 1.3 * (i + 0.5)));
    p.globalAlpha = 1;
  }

  /** The whole film as an MP4. onstep(share done, canvas) may return false to give up. */
  async record(onstep = () => {}) {
    const shots = [], rate = Math.round(Math.min(14e6, 9e6 * 8 / this.seconds));               // under 10 MB when it can: easy to send
    let config = null, broken = null;
    let setup = null;
    if (typeof VideoEncoder !== "undefined") for (const by of ["prefer-software", "no-preference"]) {      // graphics chips are often the slower ones here
      const wish = {codec: "avc1.640028", width: this.w, height: this.h, bitrate: rate, framerate: FPS, avc: {format: "avc"}, hardwareAcceleration: by};
      if (!setup && (await VideoEncoder.isConfigSupported(wish)).supported) setup = wish;
    }
    if (!setup) throw new Error("no-video");
    const encoder = new VideoEncoder({
      output: (chunk, meta) => {
        if (meta?.decoderConfig?.description) { const d = meta.decoderConfig.description; config = new Uint8Array(d.buffer ? d.buffer.slice(d.byteOffset, d.byteOffset + d.byteLength) : d.slice(0)); }
        const data = new Uint8Array(chunk.byteLength);
        chunk.copyTo(data);
        shots.push({data, key: chunk.type === "key", at: chunk.timestamp});
      },
      error: e => { broken = e; },
    });
    encoder.configure(setup);
    const line = new MessageChannel(), breathe = () => new Promise(go => { line.port1.onmessage = go; line.port2.postMessage(0); });   // timers sleep in a covered page
    try {
      for (let i = 0; i < this.frames; i++) {
        const v = new VideoFrame(this.picture(i), {timestamp: Math.round(i * 1e6 / FPS), duration: Math.round(1e6 / FPS)});
        encoder.encode(v, {keyFrame: i % FPS === 0});
        v.close();
        if (onstep((i + 1) / this.frames, this.canvas) === false) return null;
        do await breathe(); while (encoder.encodeQueueSize > 4 && !broken);
        if (broken) throw broken;
      }
      await encoder.flush();
    } finally {
      if (encoder.state !== "closed") encoder.close();
      line.port1.close();
    }
    if (broken) throw broken;
    if (!config || shots.length !== this.frames || shots.some((s, i) => i && s.at <= shots[i - 1].at)) throw new Error("no-video");
    return videoFile({width: this.w, height: this.h, fps: FPS, config, shots});
  }

  close() { this.scene.close(); }
}

// --- the file --------------------------------------------------------------------------------
/** An MP4 with one H.264 track. config: the avcC record; shots: [{data, key}], one per picture, in order. */
function videoFile({width, height, fps, config, shots}) {
  const u32 = (...v) => { const b = new Uint8Array(v.length * 4), d = new DataView(b.buffer); v.forEach((n, i) => d.setUint32(i * 4, n)); return b; };
  const u16 = (...v) => { const b = new Uint8Array(v.length * 2), d = new DataView(b.buffer); v.forEach((n, i) => d.setUint16(i * 2, n)); return b; };
  const name = s => Uint8Array.from(s, c => c.charCodeAt(0)), none = n => new Uint8Array(n);
  const join = parts => { const b = new Uint8Array(parts.reduce((n, p) => n + p.length, 0)); let at = 0; for (const p of parts) { b.set(p, at); at += p.length; } return b; };
  const box = (kind, ...parts) => { const inside = join(parts); return join([u32(inside.length + 8), name(kind), inside]); };
  const unit = 1000, scale = fps * unit, length = shots.length * unit, square = u32(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000);
  const moov = first => box("moov",
    box("mvhd", u32(0, 0, 0, scale, length, 0x10000), u16(0x100, 0), u32(0, 0), square, none(24), u32(2)),
    box("trak",
      box("tkhd", u32(3, 0, 0, 1, 0, length, 0, 0), u16(0, 0, 0, 0), square, u32(width * 65536, height * 65536)),
      box("mdia",
        box("mdhd", u32(0, 0, 0, scale, length), u16(0x55c4, 0)),
        box("hdlr", u32(0, 0), name("vide"), none(12), name("video\0")),
        box("minf",
          box("vmhd", u32(1, 0, 0)),
          box("dinf", box("dref", u32(0, 1), box("url ", u32(1)))),
          box("stbl",
            box("stsd", u32(0, 1), box("avc1", none(6), u16(1), none(16), u16(width, height), u32(0x480000, 0x480000, 0), u16(1), none(32), u16(24, 0xffff), box("avcC", config))),
            box("stts", u32(0, 1, shots.length, unit)),
            box("stss", u32(0, shots.filter(s => s.key).length, ...shots.flatMap((s, i) => s.key ? [i + 1] : []))),
            box("stsc", u32(0, 1, 1, shots.length, 1)),
            box("stsz", u32(0, 0, shots.length, ...shots.map(s => s.data.length))),
            box("stco", u32(0, 1, first)))))));
  const head = box("ftyp", name("isom"), u32(0x200), name("isomiso2avc1mp41"));
  return join([head, moov(head.length + moov(0).length + 8), box("mdat", ...shots.map(s => s.data))]);
}
