// node extract_fonts.js <Octo emulator.js> <out fonts.json>
// Dumps Octo's built-in font tables ({small, big} byte arrays per style: octo, vip, dream6800, eti660, schip, fish).
const fs = require('fs'), vm = require('vm')
const ctx = { console, localStorage: { getItem: () => null, setItem() {} }, haltBreakpoint() {} }
vm.createContext(ctx)
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8') + '\nthis.F = fontsets', ctx)
const o = {}
for (const [k, v] of Object.entries(ctx.F)) o[k] = { small: Array.from(v.small), big: Array.from(v.big) }
fs.writeFileSync(process.argv[3], JSON.stringify(o))
