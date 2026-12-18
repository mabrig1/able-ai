// Copies browser builds of runtime libraries into frontend/vendor so the app
// works without any CDN (offline, campus LAN, or low-connectivity settings).
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const outDir = path.join(root, 'frontend', 'vendor');
fs.mkdirSync(outDir, { recursive: true });

const files = [['node_modules/chart.js/dist/chart.umd.js', 'chart.umd.min.js']];
for (const [src, dest] of files) {
  fs.copyFileSync(path.join(root, src), path.join(outDir, dest));
  console.log(`vendored ${src} -> frontend/vendor/${dest}`);
}
