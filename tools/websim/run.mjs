// MP_WEB=<path to micropython.mjs> node run.mjs <app dir> <script.json> <outdir>
// Runs the simulator copy (dist/CHIP-8-sim) the way the web simulator does: buttons come from
// self.get_pressed_buttons(), frames go to self.update_display(). Saves the listed frames as .raw
// RGB565 (topng.py turns them into PNGs and a contact sheet) and the frame rate once a second.
// script: {"press": [[fromFrame, toFrame, mask], ...], "shots": [frame, ...], "end": frame}
// MP_WEB: the micropython.mjs that setup.sh built
const { loadMicroPython } = await import(process.env.MP_WEB || "./micropython.mjs");
import fs from "fs";
import path from "path";
const [appDir, scriptFile, outDir] = process.argv.slice(2);
const script = JSON.parse(fs.readFileSync(scriptFile, "utf8"));
fs.mkdirSync(outDir, { recursive: true });
let frame = 0, mp = null, t0 = Date.now(), last = t0;
const fpsLog = [];
globalThis.self = globalThis;
self.get_pressed_buttons = () => {
  let m = 0;
  for (const [a, b, k] of script.press) if (frame >= a && frame < b) m |= k;
  return m;
};
self.main_call = () => {};
self.update_display = (ptr) => {
  frame++;
  if (frame % 60 == 0) { const now = Date.now(); fpsLog.push([frame, Math.round(60000 / (now - last))]); last = now; }
  if (script.shots.includes(frame)) {
    const heap = mp._module.HEAPU8;
    fs.writeFileSync(path.join(outDir, String(frame).padStart(5, "0") + ".raw"), heap.slice(ptr, ptr + 32768));
  }
  if (frame >= script.end) {
    fs.writeFileSync(path.join(outDir, "fps.json"), JSON.stringify(fpsLog));
    console.log("END at frame", frame, "after", (Date.now() - t0) / 1000, "s");
    process.exit(0);
  }
};
mp = await loadMicroPython({ heapsize: 2617152, stdout: (l) => process.stdout.write(l + "\n"), stderr: (l) => process.stderr.write(l + "\n") });
function copyIn(src, dst) {
  mp.FS.mkdirTree(dst);
  for (const f of fs.readdirSync(src)) {
    const s = path.join(src, f), d = dst + "/" + f;
    if (fs.statSync(s).isDirectory()) copyIn(s, d); else mp.FS.writeFile(d, fs.readFileSync(s));
  }
}
copyIn(appDir, "/Games/CHIP-8");
try {
  await mp.runPythonAsync("import os, sys\nos.chdir('/Games/CHIP-8')\nsys.path.insert(0, '')\nexec(open('main.py').read())");
} catch (e) { console.log("PY ERROR", e.message); }
fs.writeFileSync(path.join(outDir, "fps.json"), JSON.stringify(fpsLog));
console.log("exited at frame", frame);
