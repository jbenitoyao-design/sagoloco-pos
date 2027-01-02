// Syntax check: every inline <script> in the app pages must parse (catches a broken file before it goes live).
const fs = require('fs'), vm = require('vm');
let bad = 0;
for (const f of ['index.html', 'hq/index.html', 'hq/visit/index.html']) {
  const h = fs.readFileSync(f, 'utf8'); let n = 0;
  for (const m of h.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)) {
    n++; try { new vm.Script(m[1], {filename: f + ' script ' + n}) } catch (e) { bad++; console.log('FAIL', f, 'script', n, ':', e.message) }
  }
  console.log(f, n, 'inline scripts checked');
}
try { new vm.Script(fs.readFileSync('sw.js', 'utf8')); console.log('sw.js ok') } catch (e) { bad++; console.log('FAIL sw.js:', e.message) }
process.exit(bad ? 1 : 0);
