// Produce one portable HTML file from the same page, code and recorded scene
// served by the instrument hall. Optional local links open the sibling tools
// in this checkout when the export is used on the same machine.
import { readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const args = process.argv.slice(2);
const useLocalLinks = args[1] === '--local-links';
if (!args[0]?.toLowerCase().endsWith('.html') || args.length > (useLocalLinks ? 2 : 1)) {
  throw new Error('Use node tools/workcells/build-twin-offline.mjs OUTPUT.html [--local-links]');
}

const site = new URL('../../functional-units/twins/', import.meta.url);
const published = new URL('https://di-omics.github.io/autonomous-lab-instruments/functional-units/twins/');
const template = new URL('index.html', site);
const output = resolve(args[0]);
if (output === fileURLToPath(template)) throw new Error('Choose a destination separate from the source page.');

function read(path, encoding) {
  return readFileSync(new URL(path, site), encoding);
}

function dataURL(path, type) {
  return 'data:' + type + ';base64,' + read(path).toString('base64');
}

function linkTarget(path) {
  if (!useLocalLinks) {
    // The public evidence bench is in PR 18. Its published guide has a stable
    // commit permalink that also works before the bench reaches Pages.
    if (path === '../review/index.html') {
      return 'https://github.com/di-omics/autonomous-lab-instruments/blob/7d3a8df5539176972aab605f29d59145d4cc7b04/functional-units/review/README.md';
    }
    return new URL(path, published).href;
  }
  const target = new URL(path, site);
  const local = relative(dirname(output), fileURLToPath(target)).split('/').map(encodeURIComponent).join('/');
  return local + target.search + target.hash;
}

function inlineScript(script) {
  // Scripts are parsed as HTML raw text. Keep a closing tag in a quoted JS
  // literal from terminating the surrounding inline script.
  return '<script>\n' + script.replace(/<\/script/gi, match => '<\\/' + match.slice(2)) + '\n</script>';
}

const hall = read('../hall.bin').toString('base64');
const stills = Array.from({ length: 6 }, (_, index) => dataURL('../stills/wide-' + index + '.webp', 'image/webp'));
const embedded = '<script type="application/octet-stream" id="twin-hall-bytes">' + hall + '</script>\n' +
  inlineScript('globalThis.WorkcellOfflineStills = ' + JSON.stringify(stills) + ';');

let html = readFileSync(template, 'utf8');
if (!useLocalLinks) {
  html = html.replace(/(id="review-link">)Evidence review/, (_, tag) => tag + 'Evidence review guide');
}
html = html.replace(/(<a\b[^>]*?\bhref=")(\.\.\/[^"]+)(")/g,
  (_, before, path, after) => before + linkTarget(path) + after);
html = html.replace(/(<img\b[^>]*?\bsrc=")(\.\.\/\.\.\/brand-mark\.svg)(")/g,
  (_, before, path, after) => before + dataURL(path, 'image/svg+xml') + after);
html = html.replace(/(<link rel="icon" href=")([^"]+)(")>/,
  (_, before, path, after) => before + dataURL(path, 'image/svg+xml') + after + '>');
html = html.replace(/<link rel="stylesheet" href="([^"]+)">/g,
  (_, path) => '<style>\n' + read(path, 'utf8') + '\n</style>');
html = html.replace(/<script src="([^"]+)"><\/script>/g, (_, path) => inlineScript(read(path, 'utf8')));
html = html.replace('</head>', () => embedded + '\n</head>');

const temporary = output + '.building-' + process.pid;
try {
  writeFileSync(temporary, html, { flag: 'wx' });
  renameSync(temporary, output);
} finally {
  rmSync(temporary, { force: true });
}
console.log('Built ' + output + ' (' + (Buffer.byteLength(html) / 1048576).toFixed(1) + ' MiB)');
