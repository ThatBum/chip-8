// usage: node octo_ref.js <emulator.js> <archive dir> <work dir>
// Runs every ROM in Octo's own emulator with the archive's settings, writing one
// framebuffer CRC per frame, plus which keys were polled and which quirks mattered.
const fs = require('fs'), vm = require('vm'), zlib = require('zlib')
const [emuPath, archive, work] = process.argv.slice(2)
const ctx = { console: { log() {} }, localStorage: { getItem: () => null, setItem() {} }, haltBreakpoint: m => { throw new Error(m) } }
vm.createContext(ctx)
vm.runInContext(fs.readFileSync(emuPath, 'utf8') + '\nthis.Emulator = Emulator; this.keymap = keymap;', ctx)
let seed = 1234
ctx.Math_ = null
vm.runInContext('Math.random = () => 0', ctx)
const programs = JSON.parse(fs.readFileSync(archive + '/programs.json'))
const scripts = [0, 1, 2, 3].map(s => fs.readFileSync(`${work}/script${s}.txt`, 'utf8').split('\n').map(Number))
const info = {}, trace = [], steps = []
for (const [name, p] of Object.entries(programs).filter(([n]) => !process.env.ONE || n == process.env.ONE)) {
  const o = p.options || {}
  const rom = fs.readFileSync(`${archive}/roms/${name}.ch8`)
  const used = { shift: false, loadStore: false, jump: false, logic: false, clip: false, vblank: false }
  const polled = new Set(); let waits = false, error = null
  const crcs = []
  scripts.forEach(script => {
    const e = new ctx.Emulator()
    // enableXO is skipped on purpose: the Octo page ignores enableXO:false (shared.js unpackOptions),
    // so honouring it gave 4 KB of memory and bogus references for skyward and civiliz8n
    for (const k of Object.keys(o)) if (k in e && k != "enableXO") e[k] = /Quirks/.test(k) ? !!+o[k] : o[k]
    const rate = e.tickrate = +(o.tickrate || 20)
    // same generator as c8core's Cxnn
    let t = 1234
    ctx.rng = () => { t ^= (t << 7) & 0xFFFF; t ^= t >> 9; t ^= (t << 8) & 0xFFFF; return t / 256 }
    vm.runInContext('Math.random = () => rng()', ctx)
    e.importFlags = _ => e.flags      // as the Octo page does when not persisting (index.html)
    e.exportFlags = f => { e.flags = f }
    e.init({ rom: Array.from(rom), breakpoints: {}, aliases: {} })
    let latched = -1, run = [], stseq = ''
    for (let f = 0; f < script.length; f++) {
      const mask = script[f]
      e.keys = {}
      for (let k = 0; k < 16; k++) if (mask >> k & 1) e.keys[Object.keys(ctx.keymap[k])[0]] = 1
      // wait-for-key as c8core does it: latch a held key, deliver it on release
      const keyWait = () => {
        if (latched < 0) { for (let k = 0; k < 16; k++) if (mask >> k & 1) { latched = k; break } }
        else if (!(mask >> latched & 1)) { e.waiting = false; e.v[e.waitReg] = latched; latched = -1 }
      }
      let z0 = 0
      if (e.waiting) { keyWait(); if (!e.waiting) z0 = 1 }   // c8core spends a slot finishing the wait
      let draws = 0
      for (let z = z0; z < rate && !e.waiting && !e.halted; z++) {
        const hi = e.m[e.pc], lo = e.m[e.pc + 1], x = hi & 15, y = lo >> 4, n = lo & 15
        switch (hi >> 4) {
          case 8: if ((n == 6 || n == 14) && x != y) used.shift = true; if (n >= 1 && n <= 3) used.logic = true; break
          case 11: if (x) used.jump = true; break
          case 13: {
            draws++
            const w = e.hires ? 128 : 64, h = e.hires ? 64 : 32, sw = n ? 8 : 16, sh = n || 16
            if (e.v[x] % w + sw > w || e.v[y] % h + sh > h) used.clip = true
            if (e.vBlankQuirks) z = rate
            break
          }
          case 14: if (lo == 0x9E || lo == 0xA1) polled.add(e.v[x] & 15); break
          case 15: if (lo == 0x55 || lo == 0x65) used.loadStore = true; if (lo == 0x0A) waits = true; break
        }
        if (process.env.STEP && script === scripts[0] && f == +process.env.FRAME) { const sz = e.hires ? 8192 : 2048, b = Buffer.alloc(sz); for (let q = 0; q < sz; q++) b[q] = (e.p[0][q] ? 1 : 0) | (e.p[1][q] ? 2 : 0); if (steps.length == 8) console.log('octo before draw: pc', e.pc.toString(16), 'op', e.m[e.pc].toString(16), e.m[e.pc+1].toString(16), 'I', e.i, 'sprite', Buffer.from(e.m.slice(e.i, e.i+8)).toString('hex'), 'vb', e.v[11], 'vc', e.v[12], 'hires', e.hires, 'plane', e.plane);
        if (steps.length == 9) fs.writeFileSync(work + '/step9_octo.bin', b); steps.push(`${e.pc.toString(16)} ${(e.m[e.pc] << 8 | e.m[e.pc + 1]).toString(16).padStart(4, '0')} ${e.i} ${e.plane} ${zlib.crc32(b)}`) }
        e.tick()
        if (e.waiting) keyWait()
      }
      if (draws > 1) used.vblank = true
      e.dt -= e.dt > 0; e.st -= e.st > 0
      stseq += e.st > 0 ? '1' : '0'      // what Octo's border shows this frame
      const size = (e.hires ? 128 * 64 : 64 * 32)
      const fb = Buffer.alloc(size)
      for (let i = 0; i < size; i++) fb[i] = (e.p[0][i] ? 1 : 0) | (e.p[1][i] ? 2 : 0)
      run.push(zlib.crc32(fb))
      if (process.env.FRAME && script === scripts[0] && f == +process.env.FRAME) { fs.writeFileSync(work + '/mem_octo.bin', Buffer.from(e.m)); fs.writeFileSync(work + '/fb_octo.bin', Buffer.concat([Buffer.from([e.hires ? 128 : 64]), fb])) }
      if (process.env.ONE && script === scripts[0]) trace.push([f, e.pc, e.i, e.dt, Buffer.from(e.v.slice(0, 16)).toString('hex'), zlib.crc32(fb), e.waiting ? 1 : 0].join(' '))
      if (e.halted) break
    }
    crcs.push(run); if (!global.sts) global.sts = {}; (global.sts[name] = global.sts[name] || []).push(stseq)
  })
  if (process.env.STEP) fs.writeFileSync(`${work}/steps_octo.txt`, steps.join('\n') + '\n')
  if (process.env.ONE) { fs.writeFileSync(`${work}/trace_octo.txt`, trace.join('\n') + '\n'); process.exit(0) }
  fs.writeFileSync(`${work}/ref/${name}.json`, JSON.stringify(crcs))
  info[name] = { used, polled: [...polled].sort((a, b) => a - b), waits }
}
fs.writeFileSync(`${work}/st_octo.json`, JSON.stringify(global.sts))
fs.writeFileSync(`${work}/info.json`, JSON.stringify(info))
console.log('reference done:', Object.keys(info).length)
