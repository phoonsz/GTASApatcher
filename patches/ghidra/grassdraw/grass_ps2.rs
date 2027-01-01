//! Grass as on the PS2: draws the grass triangles the surviving PS3 code keeps, in place of the empty CPlantMgr::Render.
//! Built by ../scripts/patch_grassdraw_ps2.py. No writable statics: the code lives in the executable segment.
//! From grass.rs (the PC look), plus: wind bending (plants.dat WBendScl/WBendVar and the wind the game still computes)
//! and day/night light mixed by the game clock. Surface colour, intensity and opacity are applied here; the models have
//! white vertex colours.
//! Read from the PS2 executable (SLUS_209.46): colour = surface rgb * light >> 8, THEN + ambient, clamped (0x489dd4);
//! fade set to 5 m .. 78 m (0x89cdf0), linear in the squared distance (0x48c064).
//! Read from its VU1 program (0x5d2600), per plant: colour = lit * min(1, (I + VarI * rand) / 256), drawn 1x (not
//! doubled); alpha = plants.dat A * fade, in the GS scale where 128 is opaque; the lean is added to the vertex before
//! the scale, so it is scaled by SclXY too.
//! 2026-12-11 (v17): the PS2 VU1 program literally (ghidra/GRASS-PS2-PIPELINE.md sections 1-6): its random stream
//! (the VU's R register, seeded per plant record), its plant spread (sqrt), its draw order (list order, no sort), its
//! culling (the camera frustum against the triangle's sphere only: no budget, no per-plant cone test, no 1 m gap).
#![no_std]

// Filled by the patch script: per surface in plants.dat.
include!(concat!(env!("GRASS_GEN"), "/table.rs"));

const GAME_TOC: u64 = 0x7855e8;
const SET_RENDER_STATE: u64 = 0x73d2c;
const MODEL_INFOS: u32 = 0xa2a344;
const REQUEST_MODEL: u64 = 0x198b10;
const USED_LISTS: u32 = 0x78f8e8;
const SCAN_CODE: u32 = 0x810f20;
/// Owner's choice, not a PS2 value: with the PS2's own opacity the grass is much fainter on the PS3.
/// 2026-12-10e: back to 1.0 = the PS2's opacity. PS2 grass = translucent cards (plants.dat A 16..70 of 128, so each card
/// covers at most 12..55%) blended over each other; at 1.5 the cards were nearly opaque and every overlap showed.
const SOLIDITY: f32 = 1.0;
/// The PS2's GS multiplies the texture by colour/128, the PS3 by colour/255 (PS2 frame dump; owner compared).
/// 2026-12-10b: split between texture and vertex colour per texture (tools/grasstex_gain.py): each model's `gain` is
/// (255/128) / the texture's brightening, so texture * vertex = the PS2's texture * colour / 128 without clamping the 2x.
const GS_TO_PS3: f32 = 1.0;
/// The PS3 draws the world around the grass brighter than the PS2 (same spot, weather and time: ground 1.59, 1.59, 3.04
/// times the PS2's). The grass gets the same gain so that it stands out from the ground as much as on the PS2.
const WORLD_GAIN: [f32; 3] = [1.0, 1.0, 1.0];
const TIME_MS: u32 = 0xa77df0; // game time in milliseconds
const WINDINESS: u32 = 0xc09768; // the weather's wind
const PER_FRAME: u32 = 4000; // safety limit only
const FADE_NEAR2: f32 = 5.0 * 5.0;
const FADE_FAR2: f32 = 78.0 * 78.0;
const AMBIENT: u32 = 0xa7756c; // time cycle ambient colour, three floats (getters 0x37ecf4..)
const AMBIENT_SCALE: u32 = 0x7bc7a8;
const CLOCK_HOURS: u32 = 0xa5fc9a; // CClock::Update 0x32b4a0: hours, minutes (bytes), seconds (u16)
const CLOCK_MINUTES: u32 = 0xa5fc9b;
const CLOCK_SECONDS: u32 = 0xa5fc9c;
const RW_GLOBALS: u32 = 0x786fb0; // pointer to the RenderWare globals; their first word is the current camera
const CAMERA: u32 = 0x80b7e8; // where the update keeps the camera position (0x12cd1c)
/// Squared distances; nearer rings are drawn first, so the limit cuts the farthest grass.

#[inline(always)]
unsafe fn rd<T: Copy>(a: u32) -> T {
    core::ptr::read_volatile(a as usize as *const T)
}

#[inline(always)]
unsafe fn wr(a: u32, v: f32) {
    core::ptr::write_volatile(a as usize as *mut f32, v)
}

/// Calls code at `code` with `toc` in r2, through a descriptor of the kind this compiler expects.
#[inline(always)]
unsafe fn call2(code: u64, toc: u64, a: u64, b: u64) {
    let descriptor: [u64; 3] = [code, toc, 0];
    let f: extern "C" fn(u64, u64) = core::mem::transmute(core::hint::black_box(&descriptor).as_ptr());
    f(a, b)
}

/// For comparing the picture's colours with the PS2: the time cycle's current colour set (floats; same order as on the
/// PS2, where it starts at 0x707340; filter colour 1 at index 30, filter colour 2 at 34), the menu brightness and the
/// screen filter actually applied (multiply R, G, B, 1 then add R, G, B, 0), as set by 0x35c00 last frame.
const COLOUR_SET: u32 = 0xa7756c;
const BRIGHTNESS: u32 = 0x7e55d0;
const SCREEN_FILTER: u32 = 0x7d68e8;

/// Writes "TAG xxxxxxxx xxxxxxxx ... newline". Floats are passed as their bits.
#[inline(always)]
unsafe fn emit<const N: usize>(print: u64, tag: u32, values: [u32; N]) {
    let mut line = core::mem::MaybeUninit::<[u8; 96]>::uninit();
    let text = line.as_mut_ptr() as *mut u8;
    let mut at = 0usize;
    for i in 0..4 {
        core::ptr::write_volatile(text.add(at), (tag >> (24 - 8 * i)) as u8);
        at += 1;
    }
    for n in 0..N {
        let v = core::ptr::read_volatile(values.as_ptr().add(n));
        core::ptr::write_volatile(text.add(at), b' ');
        at += 1;
        for k in 0..8 {
            let digit = ((v >> (28 - 4 * k)) & 15) as u8;
            core::ptr::write_volatile(text.add(at), if digit < 10 { b'0' + digit } else { b'A' + digit - 10 });
            at += 1;
        }
    }
    core::ptr::write_volatile(text.add(at), b'\n');
    call2(print, GAME_TOC, text as u64, at as u64 + 1);
}

/// The VU's random register R (PS2 VU1 program 0x5d2600, rule as in PCSX2): `rinit` with the record's seed, then every
/// `rnext` shifts it left with the feedback bits 4 and 22; a draw is the float R (1..2) minus 1.
struct Lfsr(u32);

impl Lfsr {
    #[inline(always)]
    fn new(seed: u32) -> Lfsr {
        Lfsr(0x3f80_0000 | (seed & 0x7f_ffff))
    }
    #[inline(always)]
    fn step(&mut self) {
        let r = self.0;
        let r = (r << 1) ^ ((r >> 4) & 1) ^ ((r >> 22) & 1);
        self.0 = (r & 0x7f_ffff) | 0x3f80_0000;
    }
    /// n steps at once: the register is linear over GF(2) in its 23 low bits, so n steps = a fixed 23x23 bit matrix
    /// (JUMP_n, built at compile time from `step`); gives exactly the same value as n single steps.
    #[inline(always)]
    fn jump(&mut self, table: &[u32; 23]) {
        let s = self.0 & 0x7f_ffff;
        let mut out = 0u32;
        for j in 0..23 {
            out ^= table[j] & 0u32.wrapping_sub((s >> j) & 1);
        }
        self.0 = out | 0x3f80_0000;
    }
    /// the next draw, 0 .. 1
    #[inline(always)]
    fn next(&mut self) -> f32 {
        self.step();
        f32::from_bits(self.0) - 1.0
    }
}

const fn lfsr_step(s: u32) -> u32 {
    ((s << 1) ^ ((s >> 4) & 1) ^ ((s >> 22) & 1)) & 0x7f_ffff
}

const fn jump_table(n: u32) -> [u32; 23] {
    let mut t = [0u32; 23];
    let mut j = 0;
    while j < 23 {
        let mut s = 1u32 << j;
        let mut k = 0;
        while k < n {
            s = lfsr_step(s);
            k += 1;
        }
        t[j] = s;
        j += 1;
    }
    t
}

static JUMP_2: [u32; 23] = jump_table(2);
static JUMP_4: [u32; 23] = jump_table(4);
static JUMP_5: [u32; 23] = jump_table(5);
static JUMP_VERTEX_REST: [u32; 23] = jump_table(274 - 18);

#[inline(always)]
fn sqrt(x: f32) -> f32 {
    if x <= 0.0 {
        return 0.0;
    }
    let mut y = f32::from_bits((x.to_bits() >> 1) + 0x1fbd_1df5);
    for _ in 0..4 {
        y = 0.5 * (y + x / y);
    }
    y
}

#[inline(always)]
unsafe fn entry(surface: u8) -> Option<&'static Surface> {
    SURFACES.iter().find(|s| s.id == surface)
}

#[inline(always)]
unsafe fn squared_distance(tri: u32) -> f32 {
    let mut far = 0.0f32;
    for axis in 0..3 {
        let d = rd::<f32>(tri + 0x24 + 4 * axis) - rd::<f32>(CAMERA + 4 * axis);
        far += d * d;
    }
    far
}

/// The PS2 test (0x489870): the triangle's sphere (centre tri+0x24, radius tri+0x30) against the camera's near, far and
/// four side planes. Here the PS3 camera's own planes (RwCamera + 0x98, 6 x (normal, distance, 4 bytes); the PS3's
/// RwCameraFrustumTestSphere 0x5d29c reads the same): outside when dot(centre, normal) - distance > radius.
#[inline(always)]
unsafe fn in_frustum(tri: u32) -> bool {
    let globals: u32 = rd(RW_GLOBALS);
    let camera: u32 = if globals == 0 { 0 } else { rd(globals) };
    if camera == 0 {
        return true;
    }
    let radius = rd::<f32>(tri + 0x30);
    for plane in 0..6u32 {
        let at = camera + 0x98 + 20 * plane;
        let mut dot = -rd::<f32>(at + 12);
        for axis in 0..3u32 {
            dot += rd::<f32>(tri + 0x24 + 4 * axis) * rd::<f32>(at + 4 * axis);
        }
        if dot > radius {
            return false;
        }
    }
    true
}

/// 0 by day, 1 by night, an hour of dusk and dawn between (CCustomBuildingRenderer::UpdateDayNightBalanceParam).
#[inline(always)]
unsafe fn night_balance() -> f32 {
    let minutes = (rd::<u8>(CLOCK_HOURS) as i32 * 60 + rd::<u8>(CLOCK_MINUTES) as i32) as f32
        + rd::<u16>(CLOCK_SECONDS) as i32 as f32 / 60.0;
    if minutes < 360.0 {
        1.0
    } else if minutes < 420.0 {
        (420.0 - minutes) / 60.0
    } else if minutes < 1200.0 {
        0.0
    } else if minutes < 1260.0 {
        1.0 - (1260.0 - minutes) / 60.0
    } else {
        1.0
    }
}

#[inline(always)]
unsafe fn ambient(channel: u32) -> u32 {
    let v = rd::<f32>(AMBIENT + 4 * channel) * rd::<f32>(AMBIENT_SCALE) * 255.0;
    if v <= 0.0 {
        0
    } else if v >= 255.0 {
        255
    } else {
        v as i32 as u32
    }
}

/// The PS2 sways its grass with one wave of 4096 ms whatever the weather (0x4897e0, called from its update at 0x4895d4):
/// sin(2 pi t) * (0.005 + 0.01 * windiness). The PS3's own value changes to random gusts above a windiness of 0.5.
#[inline(always)]
unsafe fn ps2_wind() -> f32 {
    let t = (rd::<u32>(TIME_MS) & 4095) as i32 as f32 * (1.0 / 4096.0);
    let (half, sign) = if t < 0.5 { (2.0 * t, 1.0) } else { (2.0 * t - 1.0, -1.0) };
    let q = half * (1.0 - half);
    // sine of half a turn, within 0.2 %, without a library call
    sign * (16.0 * q / (5.0 - 4.0 * q)) * (0.005 + 0.01 * rd::<f32>(WINDINESS))
}

/// surface colour * ground light + ambient, at most 255. The intensity is applied per plant.
#[inline(always)]
unsafe fn shade(base: u8, add: u32, light: u32) -> f32 {
    let lit = (base as u32 * light >> 8) + add;
    (if lit > 255 { 255 } else { lit }) as i32 as f32
}

/// RwIm3D (as the game's shadows and clouds use it): Transform(vertices, count, matrix, flags), RenderIndexedPrimitive
/// (type, indices, count), End. The shared buffers: TempBufferVertices (36-byte RwIm3DVertex: position, normal, RGBA bytes
/// at 0x18, u 0x1c, v 0x20) and TempBufferIndices (u16).
const IM3D_TRANSFORM: u64 = 0x69514;
const IM3D_INDEXED: u64 = 0x69684;
const IM3D_END: u64 = 0x69620;
const VB: u32 = 0xbe6868; // 0x20000 bytes
/// 2026-12-10c: one texture for all grass, the PS2's own layout: txgrass0_0 now holds the atlas (128x256: column = slot,
/// row = band, as the PS2's txgrassbig0/1), so every plant goes into one stream strictly far to near, flushed only when
/// the vertex buffer is full. The indices of a full buffer are a constant table (INDICES, table.rs).
const PLANTS_PER_FLUSH: u32 = 113; // 113 * 32 vertices * 36 bytes fits the 0x20000-byte buffer
const IM3D_FLAGS: u64 = 0x19; // rwIM3D_VERTEXUV | VERTEXXYZ | VERTEXRGBA
const TRILIST: u64 = 3;
/// Sorted triangles are drawn in groups this big: inside a group the plants are drawn texture by texture (one Im3D call
/// each), the groups themselves far to near.

#[inline(always)]
unsafe fn call4(code: u64, toc: u64, a: u64, b: u64, c: u64, d: u64) -> u64 {
    let descriptor: [u64; 3] = [code, toc, 0];
    let f: extern "C" fn(u64, u64, u64, u64) -> u64 = core::mem::transmute(core::hint::black_box(&descriptor).as_ptr());
    f(a, b, c, d)
}

struct Batch {
    raster: u32,
    verts: u32,
}

/// 2026-12-11 (v19): drawn with the game's vertex-array calls (as its building and car pipelines do) instead of RwIm3D:
/// the mobile Im3D submit node (0x6a70c) sends every INDEX as three immediate-mode calls (colour, uv, position), about
/// 150 calls per plant. Same vertices, indices, texture, states and shader choice (ArrayState::SetupDrawState picks the
/// shader from the attributes, as emu_glEnd 0x2c61c does for Im3D); the render queue copies the data (RQVertexBuffer::Set).
const GL_MATRIX_MODE: u64 = 0x32eb0;
const ARRAYS_RESET: u64 = 0x36554;
const ARRAYS_INDICES: u64 = 0x36588;
const ARRAYS_VERTEX: u64 = 0x365d8;
const ARRAYS_ATTRIB: u64 = 0x36634;
const ARRAYS_DRAW: u64 = 0x379ec;

#[inline(always)]
unsafe fn call5(code: u64, toc: u64, a: u64, b: u64, c: u64, d: u64, e: u64) -> u64 {
    let descriptor: [u64; 3] = [code, toc, 0];
    let f: extern "C" fn(u64, u64, u64, u64, u64) -> u64 = core::mem::transmute(core::hint::black_box(&descriptor).as_ptr());
    f(a, b, c, d, e)
}

#[inline(always)]
unsafe fn flush(batch: &mut Batch) {
    if batch.verts > 0 && batch.raster != 0 {
        call2(SET_RENDER_STATE, GAME_TOC, 1, batch.raster as u64);
        if !NO_SUBMIT {
            call2(GL_MATRIX_MODE, GAME_TOC, 0x1700, 0);
            call2(ARRAYS_RESET, GAME_TOC, 0, 0);
            call4(ARRAYS_INDICES, GAME_TOC, INDICES.as_ptr() as u64, 0x1403, (batch.verts / 32 * 48) as u64, 0);
            call4(ARRAYS_VERTEX, GAME_TOC, VB as u64, (batch.verts * 36) as u64, batch.verts as u64, 36);
            call5(ARRAYS_ATTRIB, GAME_TOC, 0, 3, 0x1406, 0, 0); // position, 3 floats
            call5(ARRAYS_ATTRIB, GAME_TOC, 3, 4, 0x1401, 1, 0x18); // colour, 4 bytes 0..1
            call5(ARRAYS_ATTRIB, GAME_TOC, 1, 2, 0x1406, 0, 0x1c); // uv, 2 floats
            call2(ARRAYS_DRAW, GAME_TOC, 4, 0); // GL_TRIANGLES
        }
    }
    batch.verts = 0;
}

#[inline(always)]
unsafe fn model(id: u16) -> Option<&'static Model> {
    MODELS.iter().find(|m| m.id == id)
}

/// The texture raster of a plant model (material 0), or 0 while it is not loaded (then the streaming is asked for it).
#[inline(always)]
unsafe fn raster_of(id: u16) -> u32 {
    let info: u32 = rd(MODEL_INFOS + 4 * id as u32);
    if info == 0 {
        return 0;
    }
    let atomic: u32 = rd(info + 0x34);
    if atomic == 0 {
        call2(REQUEST_MODEL, GAME_TOC, id as u64, 0x1a);
        return 0;
    }
    let geometry: u32 = rd(atomic + 0x18);
    if geometry == 0 {
        return 0;
    }
    let (list, count): (u32, u32) = (rd(geometry + 0x20), rd(geometry + 0x24));
    if list == 0 || count == 0 {
        return 0;
    }
    let material: u32 = rd(list);
    let texture: u32 = if material == 0 { 0 } else { rd(material) };
    if texture == 0 { 0 } else { rd(texture) }
}

#[inline(always)]
unsafe fn atlas_raster() -> u32 {
    raster_of(ATLAS_MODEL)
}

/// One plant, as the VU1 vertex stage (L136) builds it: `a`, `b` from the placement, `r1`, `r3`, `r2` its own draws.
struct Spot {
    a: f32,
    b: f32,
}

/// What one record (one kind on one triangle) needs while its plants are drawn.
struct Record<'a> {
    tri: u32,
    plant: &'a Plant,
    shape: &'a Model,
    rgb: [f32; 3],
    opacity: f32,
    wind: f32,
}

/// The vertex stage for the queued plants, in queue order: 274 draws each, of which draw 6 = r1 (width), 12 = r3
/// (height), 18 = r2 (bend).
#[inline(always)]
unsafe fn vertex_stage(rec: &Record, queue: &[Spot; 16], n: usize, random: &mut Lfsr, batch: &mut Batch, drawn: &mut u32) {
    for j in 0..n {
        random.jump(&JUMP_5);
        let r1 = random.next();
        random.jump(&JUMP_5);
        let r3 = random.next();
        random.jump(&JUMP_5);
        let r2 = random.next();
        random.jump(&JUMP_VERTEX_REST);
        draw_plant(rec, queue.get_unchecked(j), r1, r3, r2, batch, drawn);
    }
}

#[inline(always)]
unsafe fn draw_plant(rec: &Record, q: &Spot, r1: f32, r3: f32, r2: f32, batch: &mut Batch, drawn: &mut u32) {
    if *drawn >= 2 * PER_FRAME {
        return;
    }
    let plant = rec.plant;
    // position: (1 - sqrt b) v0 + a sqrt b v1 + (1 - a) sqrt b v2
    let sb = sqrt(q.b);
    let (w0, w1, w2) = (1.0 - sb, q.a * sb, (1.0 - q.a) * sb);
    let mut at = [0.0f32; 3];
    let mut near = 0.0f32;
    for axis in 0..3u32 {
        let p = w0 * rd::<f32>(rec.tri + 4 * axis) + w1 * rd::<f32>(rec.tri + 0xc + 4 * axis) + w2 * rd::<f32>(rec.tri + 0x18 + 4 * axis);
        *at.get_unchecked_mut(axis as usize) = p;
        let d = p - rd::<f32>(CAMERA + 4 * axis);
        near += d * d;
    }
    // fade 5 m .. 78 m, linear in the squared distance; alpha = plants.dat A * fade (GS: 128 = 1)
    let fade = (FADE_FAR2 - near) / (FADE_FAR2 - FADE_NEAR2);
    let fade = if fade > 1.0 { 1.0 } else if fade < 0.0 { 0.0 } else { fade };
    let alpha = rec.opacity * fade;
    let alpha = if alpha >= 255.0 { 255 } else { alpha as i32 as u32 };
    if alpha == 0 {
        return; // nothing visible (the PS2 still sends it, fully transparent)
    }
    // intensity: the SAME draw a as the position
    let k = (plant.intensity as i32 as f32 + plant.intensity_var as i32 as f32 * q.a) * (1.0 / 256.0);
    let k = if k > 1.0 { 1.0 } else { k };
    let xy = plant.scale_xy + r1 * plant.var_xy;
    let z = plant.scale_z + r3 * plant.var_z;
    let bend = rec.wind * plant.bend * (1.0 + plant.bend_var * (2.0 * r2 - 1.0));
    let shape = rec.shape;
    let bright = |v: f32, gain: f32| {
        let v = v * k * GS_TO_PS3 * shape.gain * gain;
        if v >= 255.0 { 255 } else { v as i32 as u32 }
    };
    let colour = bright(rec.rgb[0], WORLD_GAIN[0]) << 24 | bright(rec.rgb[1], WORLD_GAIN[1]) << 16
        | bright(rec.rgb[2], WORLD_GAIN[2]) << 8 | alpha;
    if batch.verts + 32 > PLANTS_PER_FLUSH * 32 {
        flush(batch);
    }
    // DEGENERATE (diagnostic): every vertex at the plant's root -> same CPU and submit work, no pixels drawn
    let (xy, z) = if DEGENERATE { (0.0, 0.0) } else { (xy, z) };
    // vertex = root + ((mx + mz bend) sxy, (my + mz bend) sxy, mz sz)
    let lean = bend * xy;
    let first = batch.verts;
    for v in 0..32usize {
        let p = shape.verts.get_unchecked(v);
        let out = VB + 36 * (first + v as u32);
        let (px, py, pz) = (*p.get_unchecked(0), *p.get_unchecked(1), *p.get_unchecked(2));
        wr(out, *at.get_unchecked(0) + px * xy + pz * lean);
        wr(out + 4, *at.get_unchecked(1) + py * xy + pz * lean);
        wr(out + 8, *at.get_unchecked(2) + pz * z);
        wr(out + 12, 0.0);
        wr(out + 16, 0.0);
        wr(out + 20, 1.0);
        core::ptr::write_volatile((out + 0x18) as usize as *mut u32, colour);
        wr(out + 0x1c, (shape.slot + *p.get_unchecked(3)) * 0.5);
        wr(out + 0x20, (shape.band + *p.get_unchecked(4)) * 0.25);
    }
    batch.verts += 32;
    *drawn += 1;
}

/// The plants of one kind on one collision triangle (one PS2 plant record), in the PS2's order and random stream.
#[inline(always)]
unsafe fn emit_kind(tri: u32, kind: u32, batch: &mut Batch, drawn: &mut u32) {
    let Some(surface) = entry(rd::<u8>(tri + 0x46)) else { return };
    let plant = surface.plants.get_unchecked(kind as usize);
    if plant.model == 0 {
        return;
    }
    let Some(shape) = model(plant.model) else { return };
    // collision face light: low nibble by day, high nibble by night (PS2 0x489dd4: nibble * 0.5 / 15 * 255)
    let face = rd::<u8>(tri + 0x47);
    let night = night_balance();
    let light = (((face >> 4) as i32 as f32 * night + (face & 15) as i32 as f32 * (1.0 - night)) * 8.5) as i32 as u32;
    let add = [ambient(0), ambient(1), ambient(2)];
    let rec = Record {
        tri,
        plant,
        shape,
        rgb: [shade(plant.rgb[0], add[0], light), shade(plant.rgb[1], add[1], light), shade(plant.rgb[2], add[2], light)],
        // plants.dat opacity, from the GS scale (128 opaque) to the 255 of the material
        opacity: plant.alpha as i32 as f32 * (255.0 / 128.0) * SOLIDITY,
        wind: ps2_wind(),
    };
    // rounded up to the next multiple of 8 (0x48cc80)
    let count = (rd::<u16>(tri + 0x40 + 2 * kind) as u32 + 8) & !7;
    let mut random = Lfsr::new(rd::<u32>(tri + 0x34 + 4 * kind));
    let mut queue: core::mem::MaybeUninit<[Spot; 16]> = core::mem::MaybeUninit::uninit();
    let queue = &mut *queue.as_mut_ptr();
    let mut n = 0usize;
    // start: 12 draws, plant 0 = (draw 6, draw 12)
    random.jump(&JUMP_5);
    let a = random.next();
    random.jump(&JUMP_5);
    let mut pending = Spot { a, b: random.next() };
    for _ in 0..count / 8 {
        if n == 16 {
            random.jump(&JUMP_4);
            vertex_stage(&rec, queue, n, &mut random, batch, drawn);
            n = 0;
        } else {
            random.jump(&JUMP_2);
        }
        *queue.get_unchecked_mut(n) = Spot { a: pending.a, b: pending.b };
        n += 1;
        // body: 96 draws; plants 1..7 = (6 + 12 i, 12 + 12 i), the next pass's plant 0 = (90, 96)
        for _ in 1..8 {
            random.jump(&JUMP_5);
            let a = random.next();
            random.jump(&JUMP_5);
            *queue.get_unchecked_mut(n) = Spot { a, b: random.next() };
            n += 1;
        }
        random.jump(&JUMP_5);
        let a = random.next();
        random.jump(&JUMP_5);
        pending = Spot { a, b: random.next() };
    }
    random.jump(&JUMP_2);
    vertex_stage(&rec, queue, n, &mut random, batch, drawn);
}

/// Saves time only: false when every point of the triangle's sphere is past the end of the fade, so every plant on it
/// would have alpha 0 (records do not share random state, so skipping one changes nothing else).
#[inline(always)]
unsafe fn within_fade(tri: u32) -> bool {
    let far = sqrt(squared_distance(tri)) - rd::<f32>(tri + 0x30);
    far <= 0.0 || far * far < FADE_FAR2
}

/// One collision triangle: its three plant kinds, in order.
#[inline(always)]
unsafe fn draw_tri(tri: u32, batch: &mut Batch, drawn: &mut u32) {
    for kind in 0..3u32 {
        emit_kind(tri, kind, batch, drawn);
    }
}

// ---- 2026-12-12 (v20): the plants are made on an SPU (spu/grass_spu.c: the same code as vertex_stage, draw_plant and
// emit_kind), as the PS2 makes them on its VU1 while its CPU goes on. Here: start the SPU program once; then per frame
// write one record per (triangle, kind) that passes the same tests as before, in the same order, send the frame number
// to the SPU's mailbox and draw the vertex chunks it returns, in order. If the SPU cannot be started (or stops
// answering) the PPU code above draws the grass instead; GFRM shows which.
const STATE: u32 = 0xc2ff00; // 256 bytes of .bss added by patch_grassmem.py, zero at start
const ST_STATUS: u32 = STATE; // 0 not started, 1 SPU running, 2 start failed, 3 SPU stopped answering
const ST_THREAD: u32 = STATE + 4;
const ST_FRAME: u32 = STATE + 8;
const ST_CTRL: u32 = STATE + 12;
const ST_ERROR: u32 = STATE + 16; // failed step << 24 | low 24 bits of its error code
/// progress of spu_start, read on the console with webMAN (getmem.ps3mapi): step 1 malloc, 2 malloc returned, 3 after
/// sys_spu_initialize, 4 after group create, 5 after thread initialize, 6 after group start; then malloc result,
/// sys_spu_initialize result, group id, thread id
const ST_STEP: u32 = STATE + 32;
const MALLOC: u64 = 0x653b68; // the game's malloc(size)
const RING: u32 = 4;
const CHUNK: u32 = 64; // plants per chunk
const VSTRIDE: u32 = 24; // x, y, z, RGBA bytes, u, v
const CHUNK_BYTES: u32 = CHUNK * 32 * VSTRIDE;
const MAX_RECORDS: u32 = 4096;
const RECORD_COUNT: u32 = core::mem::offset_of!(SpuRecord, count) as u32;
// control block: header 0..128 (this code writes), produced line 128..256 (the SPU), consumed 256..384 (this code),
// records, then the ring
const RECORDS: u32 = 384;
const RING_AT: u32 = RECORDS + MAX_RECORDS * 96;
const CTRL_BYTES: u32 = RING_AT + RING * CHUNK_BYTES;
const SPIN_LIMIT: u32 = 100_000_000;
// 2026-12-31 (2.1.0): the records are shared out over up to WORKERS SPUs (one thread group each, the same program), and they start when the
// scene starts (grass_render with print = 1), while this thread draws the city; the grass is drawn in its old place. Measured on a PS3 in a
// forest: this thread waited 15 to 25 ms per frame for one SPU while the other SPUs did nothing. Worker n gets the records after those of
// worker n - 1 and its chunks are drawn after that worker's, so the plants go out in the same order as with one SPU.
const WORKERS: u32 = 4;
const W_THREAD: u32 = STATE + 0x80; // per worker 8 bytes: thread, control block (worker 0's block also holds all the records)
const ST_WORKERS: u32 = STATE + 0xA0;
const ST_PENDING: u32 = STATE + 0xA4; // frame number the SPUs work on, 0 = none
const ST_RECORDS: u32 = STATE + 0xA8;
const ST_MADE: u32 = STATE + 0xAC; // webMAN: plants per worker, last frame (4 words)
const ST_GROW: u32 = STATE + 0xBC; // frames of grass drawn by the SPUs, all ones = no more SPUs
const GROW_FRAMES: u32 = 30;
const _: () = assert!(!MEASURE); // its counters are in the same place

#[inline(always)]
fn ring_of(worker: u32) -> u32 {
    if worker == 0 { RING_AT } else { RECORDS }
}

#[repr(C, align(128))]
struct SpuImage([u8; SPU_IMAGE_LEN]);
const _: () = assert!(core::mem::size_of::<SpuSegment>() == 24);
static SPU_IMAGE: SpuImage = SpuImage(*include_bytes!(concat!(env!("GRASS_GEN"), "/grass_spu.bin")));
static SPU_NAME: [u8; 8] = *b"grassvu\0";

/// One PS2 plant record for the SPU (grass_spu.c Record, 96 bytes).
#[repr(C)]
struct SpuRecord {
    v: [f32; 9],
    rgb: [f32; 3],
    opacity: f32,
    wind: f32,
    scale_xy: f32,
    scale_z: f32,
    var_xy: f32,
    var_z: f32,
    bend: f32,
    bend_var: f32,
    seed: u32,
    count: u16,
    model: u16,
    intensity: u8,
    intensity_var: u8,
    pad: [u8; 6],
}

// LV2 structures (all fields big-endian, pointers 32-bit)
/// sys_spu_segment: 24 bytes, the address/value is in a union with a u64, so it sits at +16 (v20 first build used 16
/// bytes: sys_spu_thread_initialize returned EINVAL and the PPU code drew, 25 ms per frame in RPCS3).
#[repr(C, align(8))]
struct SpuSegment {
    kind: i32, // 1 copy, 2 fill
    ls: u32,
    size: u32,
    gap: u32,
    addr: u32, // copy: source address; fill: the value
    low: u32,
}
#[repr(C, align(16))]
struct SpuImageDesc {
    kind: u32, // 0 = user image
    entry: u32,
    segs: u32,
    nsegs: i32,
}
#[repr(C, align(16))]
struct GroupAttr {
    nsize: u32,
    name: u32,
    kind: i32,
    ct: u32,
}
#[repr(C, align(16))]
struct ThreadAttr {
    name: u32,
    name_len: u32,
    option: u32,
}
#[repr(C, align(16))]
struct ThreadArg {
    args: [u64; 4],
}

/// LV2 system call `num` (the stub does sync, sc). Returns the low word of r3 (0 = ok).
#[inline(always)]
unsafe fn sys(num: u64, a: u64, b: u64, c: u64, d: u64, e: u64, f: u64) -> u32 {
    let descriptor: [u64; 3] = [SYSCALL, GAME_TOC, 0];
    let g: extern "C" fn(u64, u64, u64, u64, u64, u64, u64) -> u64 =
        core::mem::transmute(core::hint::black_box(&descriptor).as_ptr());
    g(a, b, c, d, e, f, num) as u32
}

#[inline(always)]
unsafe fn lwsync() {
    call2(LWSYNC, GAME_TOC, 0, 0)
}

#[inline(always)]
unsafe fn timebase() -> u64 {
    call4(MFTB, GAME_TOC, 0, 0, 0, 0)
}

#[inline(always)]
unsafe fn wr32(a: u32, v: u32) {
    core::ptr::write_volatile(a as usize as *mut u32, v)
}

/// Once: memory for the records and the vertex ring (game malloc), one SPU thread group of one thread running our image
/// (the program copied to LS 0, its .bss filled with zero), the control block's address as its argument.
#[inline(always)]
unsafe fn spu_start() {
    wr32(ST_STATUS, 2);
    if spu_start_one(0) {
        wr32(ST_WORKERS, 1);
        wr32(ST_STATUS, 1);
    }
}

/// One SPU more every GROW_FRAMES frames of grass, until there are WORKERS or one cannot be started.
#[inline(always)]
unsafe fn spu_grow() {
    let frames = rd::<u32>(ST_GROW).wrapping_add(1);
    if frames == 0 {
        return; // given up
    }
    wr32(ST_GROW, frames);
    let workers: u32 = rd(ST_WORKERS);
    if workers >= WORKERS || frames < GROW_FRAMES * workers {
        return;
    }
    if spu_start_one(workers) {
        wr32(ST_WORKERS, workers + 1);
    } else {
        wr32(ST_GROW, u32::MAX);
    }
}

#[inline(always)]
unsafe fn spu_start_one(worker: u32) -> bool {
    wr32(ST_STEP, 1);
    let raw = call4(MALLOC, GAME_TOC, (ring_of(worker) + RING * CHUNK_BYTES + 128) as u64, 0, 0, 0) as u32;
    if raw == 0 {
        wr32(ST_ERROR, 1 << 24);
        return false;
    }
    wr32(ST_STEP, 2);
    wr32(ST_STEP + 4, raw);
    let ctrl = (raw + 127) & !127;
    let mut at = 0;
    while at < RECORDS {
        wr32(ctrl + at, 0);
        at += 4;
    }
    // sys_spu_initialize(6, 0); an error only means it was done already
    let init = if worker == 0 { sys(169, 6, 0, 0, 0, 0, 0) } else { 0 };
    wr32(ST_STEP, 3);
    wr32(ST_STEP + 8, init);
    let mut group = 0u32;
    let gattr = GroupAttr { nsize: 8, name: SPU_NAME.as_ptr() as u32, kind: 0, ct: 0 };
    let gattr = core::hint::black_box(&gattr);
    let err = sys(170, &mut group as *mut u32 as u64, 1, 100, gattr as *const GroupAttr as u64, 0, 0);
    if err != 0 {
        wr32(ST_ERROR, 2 << 24 | err & 0xff_ffff);
        return false;
    }
    wr32(ST_STEP, 4);
    wr32(ST_STEP + 12, group);
    let segs = [
        SpuSegment { kind: 1, ls: 0, size: SPU_IMAGE_LEN as u32, gap: 0, addr: SPU_IMAGE.0.as_ptr() as u32, low: 0 },
        SpuSegment { kind: 2, ls: SPU_BSS_START, size: SPU_BSS_SIZE, gap: 0, addr: 0, low: 0 },
    ];
    let segs = core::hint::black_box(&segs);
    let image = SpuImageDesc { kind: 0, entry: 0, segs: segs.as_ptr() as u32, nsegs: if SPU_BSS_SIZE > 0 { 2 } else { 1 } };
    let image = core::hint::black_box(&image);
    let tattr = ThreadAttr { name: SPU_NAME.as_ptr() as u32, name_len: 8, option: 0 };
    let tattr = core::hint::black_box(&tattr);
    let arg = ThreadArg { args: [ctrl as u64, 0, 0, 0] };
    let arg = core::hint::black_box(&arg);
    let mut thread = 0u32;
    let err = sys(172, &mut thread as *mut u32 as u64, group as u64, 0, image as *const SpuImageDesc as u64,
                  tattr as *const ThreadAttr as u64, arg as *const ThreadArg as u64);
    if err != 0 {
        wr32(ST_ERROR, 3 << 24 | err & 0xff_ffff);
        return false;
    }
    wr32(ST_STEP, 5);
    wr32(ST_STEP + 16, thread);
    let err = sys(173, group as u64, 0, 0, 0, 0, 0);
    wr32(ST_STEP, 6);
    if err != 0 {
        wr32(ST_ERROR, 4 << 24 | err & 0xff_ffff);
        return false;
    }
    if worker == 0 {
        wr32(ST_THREAD, thread);
        wr32(ST_CTRL, ctrl);
    }
    wr32(W_THREAD + 8 * worker, thread);
    wr32(W_THREAD + 8 * worker + 4, ctrl);
    true
}

/// v22: the RSX alpha test for the grass, on (GEQUAL 1) or released. A pixel whose alpha is 0 changes nothing when
/// blended (Cs - Cd) * 0 + Cd, yet the GPU still reads and writes the screen for it; 37..64 % of the grass texels are 0.
/// The emulator queues "alpha test off" with every draw, so this queues rqSetAlphaTest (0x28) with the marker 0x100
/// (on) / 0x101 (off): the wrapper of its handler (patch_grassdraw_ps2.py) keeps the test until it is released.
/// GEQUAL, not GREATER: the alphadual wrapper repeats every draw whose test is GREATER.
#[inline(always)]
unsafe fn skip_empty_pixels(on: bool) {
    let queue: u32 = rd(0x77ef5c);
    if queue == 0 || rd::<u8>(queue + 0x27c) == 0 {
        return;
    }
    let at: u32 = rd(queue + 0x298);
    wr32(queue + 0x29c, 0x28);
    wr32(at, 0x28);
    wr32(at + 4, if on { 0x100 } else { 0x101 });
    wr32(at + 8, 0x3f80_0000); // reference 1.0 -> 1 of 255
    lwsync();
    wr32(queue + 0x298, at + 12);
    wr32(queue + 0x294, at + 12);
    // every queue function leaves 0x400 bytes free behind it
    if rd::<u32>(queue + 0x288) < at + 12 + 0x400 {
        call2(0x57a70, GAME_TOC, queue as u64, 0);
    }
}

/// One chunk from the ring, drawn exactly as `flush` draws a batch (24-byte vertices instead of 36).
#[inline(always)]
unsafe fn draw_chunk(raster: u32, at: u32, plants: u32) {
    if plants == 0 {
        return;
    }
    call2(SET_RENDER_STATE, GAME_TOC, 1, raster as u64);
    if DEGENERATE {
        // diagnostic: every vertex of a plant at its first vertex -> same submit work, no pixels
        for plant in 0..plants {
            let first = at + plant * 32 * VSTRIDE;
            for v in 1..32u32 {
                for c in 0..3u32 {
                    wr32(first + v * VSTRIDE + 4 * c, rd::<u32>(first + 4 * c));
                }
            }
        }
    }
    if !NO_SUBMIT {
        call2(GL_MATRIX_MODE, GAME_TOC, 0x1700, 0);
        call2(ARRAYS_RESET, GAME_TOC, 0, 0);
        call4(ARRAYS_INDICES, GAME_TOC, INDICES.as_ptr() as u64, 0x1403, (plants * 48) as u64, 0);
        call4(ARRAYS_VERTEX, GAME_TOC, at as u64, (plants * 32 * VSTRIDE) as u64, (plants * 32) as u64, VSTRIDE as u64);
        call5(ARRAYS_ATTRIB, GAME_TOC, 0, 3, 0x1406, 0, 0); // position, 3 floats
        call5(ARRAYS_ATTRIB, GAME_TOC, 3, 4, 0x1401, 1, 12); // colour, 4 bytes 0..1
        call5(ARRAYS_ATTRIB, GAME_TOC, 1, 2, 0x1406, 0, 16); // uv, 2 floats
        call2(ARRAYS_DRAW, GAME_TOC, 4, 0); // GL_TRIANGLES
    }
}

/// The record of one kind on one triangle: what emit_kind computes before its random stream.
#[inline(always)]
unsafe fn make_record(tri: u32, kind: u32, light_night: f32, add: &[u32; 3], wind: f32) -> Option<SpuRecord> {
    let surface = entry(rd::<u8>(tri + 0x46))?;
    let plant = surface.plants.get_unchecked(kind as usize);
    if plant.model == 0 {
        return None;
    }
    let shape = model(plant.model)?;
    let face = rd::<u8>(tri + 0x47);
    let night = light_night;
    let light = (((face >> 4) as i32 as f32 * night + (face & 15) as i32 as f32 * (1.0 - night)) * 8.5) as i32 as u32;
    let mut v = [0.0f32; 9];
    for i in 0..9u32 {
        *v.get_unchecked_mut(i as usize) = rd::<f32>(tri + 4 * i);
    }
    let index = (shape as *const Model as usize - MODELS.as_ptr() as usize) / core::mem::size_of::<Model>();
    Some(SpuRecord {
        v,
        rgb: [shade(plant.rgb[0], add[0], light), shade(plant.rgb[1], add[1], light), shade(plant.rgb[2], add[2], light)],
        opacity: plant.alpha as i32 as f32 * (255.0 / 128.0) * SOLIDITY,
        wind,
        scale_xy: plant.scale_xy,
        scale_z: plant.scale_z,
        var_xy: plant.var_xy,
        var_z: plant.var_z,
        bend: plant.bend,
        bend_var: plant.bend_var,
        seed: rd::<u32>(tri + 0x34 + 4 * kind),
        count: ((rd::<u16>(tri + 0x40 + 2 * kind) as u32 + 8) & !7) as u16,
        model: index as u16,
        intensity: plant.intensity,
        intensity_var: plant.intensity_var,
        pad: [0; 6],
    })
}

/// The records of this frame, shared out, and the SPUs started on them.
#[inline(always)]
unsafe fn spu_kick() {
    let frame_start = timebase();
    let ctrl: u32 = rd(ST_CTRL);
    let mut frame = rd::<u32>(ST_FRAME).wrapping_add(1);
    if frame == 0 {
        frame = 1;
    }
    wr32(ST_FRAME, frame);
    // the same per-frame values emit_kind reads for every record
    let night = night_balance();
    let add = [ambient(0), ambient(1), ambient(2)];
    let wind = ps2_wind();
    let mut records = 0u32;
    let mut plants = 0u32;
    'lists: for slot in 0..4u32 {
        let mut tri: u32 = rd(USED_LISTS + 4 * slot);
        let mut left = 4096;
        while tri != 0 && left > 0 {
            if rd::<u8>(tri + 0x48) & 0x80 != 0 && in_frustum(tri) && within_fade(tri) {
                for kind in 0..3u32 {
                    if let Some(r) = make_record(tri, kind, night, &add, wind) {
                        if records == MAX_RECORDS {
                            break 'lists;
                        }
                        plants += r.count as u32;
                        core::ptr::write_volatile((ctrl + RECORDS + 96 * records) as usize as *mut SpuRecord, r);
                        records += 1;
                    }
                }
            }
            tri = rd(tri + 0x4c);
            left -= 1;
        }
    }
    wr32(ST_RECORDS, records);
    let workers: u32 = rd(ST_WORKERS);
    let share = if workers == 0 { return } else { plants / workers + 1 };
    let mut first = 0u32;
    let mut given = 0u32;
    for worker in 0..workers {
        // records until this worker's part of the plants is reached; the last one takes the rest
        let mut end = first;
        while end < records && (worker + 1 == workers || given < share * (worker + 1)) {
            given += rd::<u16>(ctrl + RECORDS + 96 * end + RECORD_COUNT) as u32;
            end += 1;
        }
        let block: u32 = rd(W_THREAD + 8 * worker + 4);
        for axis in 0..3u32 {
            wr(block + 4 * axis, rd::<f32>(CAMERA + 4 * axis));
        }
        wr(block + 12, FADE_NEAR2);
        wr(block + 16, FADE_FAR2);
        wr32(block + 20, ctrl + RECORDS + 96 * first);
        wr32(block + 24, end - first);
        wr32(block + 28, frame);
        for i in 0..RING {
            wr32(block + 32 + 4 * i, block + ring_of(worker) + i * CHUNK_BYTES);
        }
        wr32(block + 48, block + 128);
        wr32(block + 52, block + 256);
        wr32(block + 56, 2 * PER_FRAME);
        wr32(block + 256, 0);
        wr32(block + 260, frame);
        first = end;
        // sys_spu_thread_write_spu_mb(thread, frame): the stub's sync puts the records and header out first
        let err = sys(190, rd::<u32>(W_THREAD + 8 * worker) as u64, frame as u64, 0, 0, 0, 0);
        if err != 0 {
            wr32(ST_STATUS, 3);
            wr32(ST_ERROR, 5 << 24 | err & 0xff_ffff);
            return;
        }
    }
    wr32(STATE + 0x4C, timebase().wrapping_sub(frame_start) as u32);
    wr32(ST_PENDING, frame);
}

/// What the SPUs make of this frame, drawn as it comes, worker by worker (`raster` 0: only taken away). Returns the plants.
#[inline(always)]
unsafe fn spu_finish(raster: u32) -> u32 {
    let frame: u32 = rd(ST_PENDING);
    wr32(ST_PENDING, 0);
    let workers: u32 = rd(ST_WORKERS);
    let mut drawn = 0u32;
    let mut draw_ticks = 0u32;
    let mut busy = 0u32;
    let mut waited = 0u32;
    for worker in 0..workers {
        let ctrl: u32 = rd(W_THREAD + 8 * worker + 4);
        let ring = ctrl + ring_of(worker);
        // the chunks as they come; the line (produced, done, frame, plants, counts) is written by the SPU in one DMA
        let mut consumed = 0u32;
        let mut spins = 0u32;
        loop {
            if rd::<u32>(ctrl + 128 + 8) == frame {
                lwsync();
                let done: u32 = rd(ctrl + 128 + 4);
                lwsync();
                let made: u32 = rd(ctrl + 128);
                lwsync();
                while consumed < made {
                    let slot = consumed & (RING - 1);
                    if raster != 0 {
                        let d0 = timebase();
                        draw_chunk(raster, ring + slot * CHUNK_BYTES, rd(ctrl + 128 + 16 + 4 * slot));
                        draw_ticks = draw_ticks.wrapping_add(timebase().wrapping_sub(d0) as u32);
                    }
                    consumed += 1;
                    lwsync();
                    wr32(ctrl + 256, consumed);
                }
                if done == frame && consumed == made {
                    let plants: u32 = rd(ctrl + 128 + 12);
                    wr32(ST_MADE + 4 * worker, plants);
                    drawn += plants;
                    busy = busy.wrapping_add(rd(ctrl + 128 + 32));
                    waited = waited.wrapping_add(rd(ctrl + 128 + 36));
                    break;
                }
            }
            spins += 1;
            if spins > SPIN_LIMIT {
                wr32(ST_STATUS, 3);
                wr32(ST_ERROR, 6 << 24 | worker << 16 | consumed & 0xffff);
                return drawn;
            }
        }
    }
    // webMAN: +0x4C the records, +0x50 PPU drawing, +0x54 SPUs busy (sum), +0x58 SPUs waiting for a slot (sum)
    wr32(STATE + 0x50, draw_ticks);
    wr32(STATE + 0x54, busy);
    wr32(STATE + 0x58, waited);
    drawn
}

// v23, render thread only: the RSX state functions (context, ...) and the game's indexed draw
const GCM_CONTEXT: u32 = 0xc255a8;
const GCM_ALPHA_FUNC: u64 = 0x636abc; // (ctx, func, ref)
const GCM_DEPTH_MASK: u64 = 0x637194; // (ctx, on), method 0xA70 (0x6381b8 is the depth TEST, 0xA74: v23 used it, far wheat over the player)
const GCM_DRAW_INDEXED: u64 = 0x63379c; // (ctx, primitive, count, 16-bit, location, offset)
/// The GS alpha test of the PS2 grass: GEQUAL 63 (TEST 0x533fb), on the PS3 scale: 63 * 255 / 128 = 125.5.
const SOLID_ALPHA: u32 = 126;

const MODE_FRAMES: u32 = 40;

#[inline(always)]
fn measure_mode(frame: u32) -> u32 {
    (frame / MODE_FRAMES) & 7
}

#[inline(always)]
unsafe fn draw_range(ctx: u64, first: u32, count: u32, location: u64, offset: u64) {
    if count != 0 {
        let descriptor: [u64; 3] = [GCM_DRAW_INDEXED, GAME_TOC, 0];
        let f: extern "C" fn(u64, u64, u64, u64, u64, u64) = core::mem::transmute(core::hint::black_box(&descriptor).as_ptr());
        f(ctx, 5, count as u64, 1, location, offset + 2 * first as u64)
    }
}

/// v23: one chunk on the render thread (called in place of the game's draw at 0x4e26c while the grass holds the alpha
/// lock). The PS2 draws the grass with ZMSK = 0 and AFAIL = RGB_ONLY: every pixel is blended, and the ones with alpha
/// >= 63 also write depth, so near wheat hides the wheat drawn after it. A plant whose own alpha is below the limit
/// can never reach it: those go out together, without depth, as before. The others go card by card (8 cards of 6
/// indices, the PS2's order), each card in two draws that share no pixel: alpha >= limit with depth, then the rest without.
#[inline(always)]
unsafe fn draw_solid_split(count: u32, location: u64, offset: u64) {
    let ctx: u64 = rd::<u32>(GCM_CONTEXT) as u64;
    let buffer: u32 = rd(0x77edd8);
    let vertices: u32 = if buffer == 0 { 0 } else { rd(buffer + 0x10) };
    if vertices == 0 || rd::<u32>(ST_STATUS) != 1 {
        draw_range(ctx, 0, count, location, offset);
        return;
    }
    let plants = count / 48;
    if MEASURE {
        // diagnostic (PATCH_DIAG=grass-measure): another way to draw every MODE_FRAMES frames; grass_render times each
        let mode = measure_mode(rd(ST_FRAME));
        match mode {
            1 => {} // no grass at all
            2 => draw_range(ctx, 0, count, location, offset), // all in one draw, nobody writes depth (as ps2_grass_9)
            3 => {
                // vertices and triangle set-up only: both faces culled
                call2(0x637074, GAME_TOC, ctx, 0x408);
                call2(0x638098, GAME_TOC, ctx, 1);
                draw_range(ctx, 0, count, location, offset);
                call2(0x638098, GAME_TOC, ctx, 0);
                call2(0x637074, GAME_TOC, ctx, 0x405);
            }
            4 => {
                // pixels are computed but none is written (alpha test never)
                call4(GCM_ALPHA_FUNC, GAME_TOC, ctx, 0x200, 1, 0);
                draw_range(ctx, 0, count, location, offset);
                call4(GCM_ALPHA_FUNC, GAME_TOC, ctx, 0x206, 1, 0);
            }
            5 => {
                // as 2 without skipping the empty pixels (as ps2_grass_8)
                call4(GCM_ALPHA_FUNC, GAME_TOC, ctx, 0x207, 1, 0);
                draw_range(ctx, 0, count, location, offset);
                call4(GCM_ALPHA_FUNC, GAME_TOC, ctx, 0x206, 1, 0);
            }
            6 => {
                // as 2 without blending (the cost of reading the screen back)
                call2(0x637ec4, GAME_TOC, ctx, 0);
                draw_range(ctx, 0, count, location, offset);
                call2(0x637ec4, GAME_TOC, ctx, 1);
            }
            _ => {}
        }
        if mode != 0 && mode != 7 {
            return;
        }
    }
    let per_plant = MEASURE && measure_mode(rd(ST_FRAME)) == 7; // solid wheat split per plant instead of per card
    let mut first = 0u32; // first plant not drawn yet
    let mut solid = 0u32;
    for plant in 0..plants {
        // the colour's alpha byte of the plant's first vertex (x, y, z, R G B A, u, v); all 32 are equal
        if (rd::<u8>(vertices + plant * 32 * VSTRIDE + 15) as u32) < SOLID_ALPHA {
            continue;
        }
        draw_range(ctx, first * 48, (plant - first) * 48, location, offset);
        let (cards, size) = if per_plant { (1u32, 48u32) } else { (8, 6) };
        for card in 0..cards {
            let at = plant * 48 + card * size;
            call4(GCM_ALPHA_FUNC, GAME_TOC, ctx, 0x206, SOLID_ALPHA as u64, 0); // GEQUAL
            call2(GCM_DEPTH_MASK, GAME_TOC, ctx, 1);
            draw_range(ctx, at, size, location, offset);
            call4(GCM_ALPHA_FUNC, GAME_TOC, ctx, 0x201, SOLID_ALPHA as u64, 0); // LESS
            call2(GCM_DEPTH_MASK, GAME_TOC, ctx, 0);
            draw_range(ctx, at, size, location, offset);
        }
        call4(GCM_ALPHA_FUNC, GAME_TOC, ctx, 0x206, 1, 0); // back to the state skip_empty_pixels set
        first = plant + 1;
        solid += 1;
    }
    draw_range(ctx, first * 48, (plants - first) * 48, location, offset);
    wr32(STATE + 0x7c, rd::<u32>(STATE + 0x7c).wrapping_add(solid)); // webMAN: solid plants since start
}

/// `print`: address of a routine (text, length) that writes to the console. 0: called on the render thread for one
/// indexed draw (count, location, offset). 1: called at the start of the scene.
#[no_mangle]
pub unsafe extern "C" fn grass_render(print: u64, count: u64, location: u64, offset: u64) {
    if print == 0 {
        draw_solid_split(count as u32, location, offset);
        return;
    }
    if print == 1 {
        // the scene starts: the SPUs make the plants while this thread draws everything that comes before the grass
        if rd::<u32>(ST_STATUS) == 1 {
            if rd::<u32>(ST_PENDING) != 0 {
                spu_finish(0); // a scene that never came to its grass
            }
            if rd::<u32>(ST_STATUS) == 1 {
                spu_kick();
            }
        }
        return;
    }
    let start = timebase();
    if MEASURE {
        // whole frame time per mode: STATE + 0x80 + 8 * mode = (ticks / 64, frames); the first 8 frames of a mode are
        // not counted (the GPU runs behind). STATE + 0xC4 = time of the previous call.
        let frame: u32 = rd(ST_FRAME);
        let ticks = (start as u32).wrapping_sub(rd(STATE + 0xc4));
        wr32(STATE + 0xc4, start as u32);
        if frame % MODE_FRAMES >= 8 && ticks < 79_800 * 400 {
            let at = STATE + 0x80 + 8 * measure_mode(frame);
            wr32(at, rd::<u32>(at).wrapping_add(ticks / 64));
            wr32(at + 4, rd::<u32>(at + 4).wrapping_add(1));
        }
    }
    if rd::<u32>(ST_STATUS) == 0 {
        if NO_SPU {
            wr32(ST_STATUS, 2);
        } else {
            spu_start();
        }
    }
    // the PC's states: no depth write, depth test, alpha blending, fog, every alpha passes; and no culling
    // (the PS3 ignores 29/30: its alpha test is always GREATER with its own ref; grass gets no test, see --mode3-single)
    for (state, value) in [(8, 0), (6, 1), (12, 1), (10, 5), (11, 6), (14, 1), (29, 8), (30, 0), (20, 1)] {
        call2(SET_RENDER_STATE, GAME_TOC, state, value);
    }
    // 2026-12-31: patch_halfclouds.py may draw thick grass into a small picture: its two places, behind the word "HALF"
    let half: u32 = rd(HALF_AT + 8);
    if half != 0 {
        call2(half as u64, GAME_TOC, 0, 0);
    }
    skip_empty_pixels(true);
    let (drawn, records) = if rd::<u32>(ST_STATUS) == 1 {
        // the first frame, or no early start: start them now
        if rd::<u32>(ST_PENDING) == 0 {
            spu_kick();
        }
        let made = if rd::<u32>(ST_PENDING) != 0 { spu_finish(atlas_raster()) } else { 0 };
        if rd::<u32>(ST_STATUS) == 1 {
            spu_grow(); // nothing is under way now
        }
        (made, rd::<u32>(ST_RECORDS))
    } else {
        let mut drawn = 0u32;
        let mut batch = Batch { raster: atlas_raster(), verts: 0 };
        // PS2 0x489870: slot by slot, each list in its own order, triangles that make plants, frustum test, kinds 0..2.
        for slot in 0..4u32 {
            let mut tri: u32 = rd(USED_LISTS + 4 * slot);
            let mut left = 4096;
            while tri != 0 && left > 0 {
                // bit 0x80 = "creates plants" (PS3 layout of the PS2's bit 0 at +72)
                if rd::<u8>(tri + 0x48) & 0x80 != 0 && in_frustum(tri) && within_fade(tri) {
                    draw_tri(tri, &mut batch, &mut drawn);
                }
                tri = rd(tri + 0x4c);
                left -= 1;
            }
        }
        flush(&mut batch);
        (drawn, 0)
    };
    skip_empty_pixels(false);
    if half != 0 {
        call2(rd::<u32>(HALF_AT + 12) as u64, GAME_TOC, 0, 0);
    }
    call2(SET_RENDER_STATE, GAME_TOC, 1, 0);
    for (state, value) in [(8, 1), (29, 7), (30, 0), (20, 2)] {
        call2(SET_RENDER_STATE, GAME_TOC, state, value);
    }
    {
        // every frame, for webMAN reads on the console: grass time of this frame and the largest since start (ticks,
        // 79800 = 1 ms) at STATE + 0x40 / 0x44, plants drawn at STATE + 0x48
        let t = timebase().wrapping_sub(start) as u32;
        wr32(STATE + 0x40, t);
        if t > rd::<u32>(STATE + 0x44) {
            wr32(STATE + 0x44, t);
        }
        wr32(STATE + 0x48, drawn);
    }
    if rd::<u16>(SCAN_CODE) & 0x7f == 0 {
        // time base: 79.8 MHz on the PS3 (79800 = 1 ms)
        let ticks = timebase().wrapping_sub(start) as u32;
        emit(print, u32::from_be_bytes(*b"GFRM"), [
            (rd::<u8>(CLOCK_HOURS) as u32) << 8 | rd::<u8>(CLOCK_MINUTES) as u32,
            rd(CAMERA),
            rd(CAMERA + 4),
            rd(CAMERA + 8),
            drawn,
            records,
            rd::<u32>(ST_STATUS),
            rd::<u32>(ST_ERROR),
            ticks,
        ]);
        for line in 0..7u32 {
            let mut values = [0u32; 9];
            values[0] = 8 * line;
            for i in 0..8u32 {
                *values.get_unchecked_mut(1 + i as usize) = rd(COLOUR_SET + 4 * (8 * line + i));
            }
            emit(print, u32::from_be_bytes(*b"GCOL"), values);
        }
        let mut values = [0u32; 9];
        values[0] = rd(BRIGHTNESS);
        for i in 0..8u32 {
            *values.get_unchecked_mut(1 + i as usize) = rd(SCREEN_FILTER + 4 * i);
        }
        emit(print, u32::from_be_bytes(*b"GFIN"), values);
    }
}

#[panic_handler]
#[inline(always)]
fn panic(_: &core::panic::PanicInfo) -> ! {
    loop {}
}
