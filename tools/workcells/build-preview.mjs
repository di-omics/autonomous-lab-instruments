// Node 24. Bundle the local workflow without changing the website or running a server.
// node tools/workcells/build-preview.mjs /path/to/OpenRSI-v3.html
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'

const workflow = new URL('../../functional-units/workflow/', import.meta.url)
const online = 'https://di-omics.github.io/autonomous-lab-instruments/functional-units/workflow/'
const bytes = file => readFileSync(new URL(file, workflow))
const text = file => bytes(file).toString('utf8')
const uri = (type, data) => 'data:' + type + ';base64,' + data.toString('base64')
const marker = '<!-- OpenRSI standalone workflow preview -->'

// Preserve in-file navigation and the user's query string. Only links to the
// parent pages (including catalog cards created by app.js) require a browser online.
function navigation(source) {
  return source.replace('"../assay-tour.mp4"','"'+new URL('../assay-tour.mp4',online).href+'"').replace(/(["'])((?:\.\.\/){1,2}index\.html)/g,
    (_, quote, path) => quote + new URL(path, online).href)
}

function replaceOnce(source, token, replacement) {
  if (source.indexOf(token) < 0 || source.indexOf(token) !== source.lastIndexOf(token)) {
    throw Error('Check the workflow preview template for ' + token)
  }
  return source.replace(token, () => replacement)
}

// The compressed hall stays outside the module URLs. Loading it as bytes keeps
// the normal deflate, WebGL fallback and context restoration paths intact.
function hallResponse() {
  const data = document.getElementById('offline-hall').textContent
  if (Uint8Array.fromBase64) return new Response(Uint8Array.fromBase64(data))
  const raw = atob(data)
  const result = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) result[i] = raw.charCodeAt(i)
  return new Response(result)
}

function modules() {
  // These modules only use static sibling imports. Walk just the reachable
  // graph, preserving a single module instance even for shared dependencies.
  const queue = new Set(['app.js'])
  const imports = {}
  for (const file of queue) {
    let source = navigation(text(file))
    if (file === 'world.js') {
      source = replaceOnce(source, "fetch('../hall.bin?v='+sceneData.version)", 'hallResponse()')
      source += '\n' + hallResponse.toString()
    }
    if (file === 'inspector.js') {
      source = replaceOnce(source, "fetch(new URL('protocol.py',import.meta.url))",
        'new Response(' + JSON.stringify(text('protocol.py')) + ')')
    }
    source = source.replace(/^(\s*(?:import|export)\s+(?:[^'"\n]+?\s+from\s*)?)['"]\.\/([\w.-]+\.js)['"]/gm,
      (_, prefix, name) => {
        queue.add(name)
        return prefix + "'openrsi/" + name + "'"
      })
    if (/\bfetch\s*\(|\bimport\.meta\.url|^\s*import\s+.*['"]\.\//m.test(source)) {
      throw Error('Unbundled dependency in ' + file)
    }
    imports['openrsi/' + file] = uri('text/javascript', Buffer.from(source))
  }
  return '<script type="importmap">' + JSON.stringify({imports}) +
    '</script>\n<script type="module">import "openrsi/app.js"</script>'
}

export function buildPreview() {
  let page = navigation(text('index.html'))
  // No external requests, even if a future module references a new asset.
  const policy = "default-src 'none'; script-src 'unsafe-inline' data:; style-src 'unsafe-inline'; img-src data: blob:; base-uri 'none'"
  page = replaceOnce(page, '<head>', '<head>\n' + marker +
    '\n<meta name="referrer" content="no-referrer">\n<meta http-equiv="Content-Security-Policy" content="' + policy + '">')
  page = replaceOnce(page, '<link rel="stylesheet" href="style.css">',
    '<style>\n' + text('style.css').replace(/<\/style/gi, '<\\/style') + '\n</style>')
  for (const file of ['../../favicon.svg', '../../brand-mark.svg']) {
    page = replaceOnce(page, '"' + file + '"',
      '"' + uri('image/svg+xml', bytes(file)) + '"')
  }
  for (const file of ['../layouts.js', '../scene-data.js', '../gl.js']) {
    page = replaceOnce(page, '<script src="' + file + '"></script>',
      '<script>\n' + text(file).replace(/<\/script/gi, '<\\/script') + '\n</script>')
  }
  if (/<(?:img|link|script)\b[^>]*\b(?:href|src)="(?!data:|app\.js")/i.test(page)) {
    throw Error('Unbundled workflow asset')
  }
  const hall = '<script id="offline-hall" type="application/octet-stream">' +
    bytes('../hall.bin').toString('base64') + '</script>\n'
  return replaceOnce(page, '<script type="module" src="app.js"></script>', hall + modules())
}

if (import.meta.main) {
  const output = process.argv[2]
  if (process.argv.length !== 3 || !/\.html$/i.test(output)) {
    throw Error('Usage: node tools/workcells/build-preview.mjs /path/to/OpenRSI-v3.html')
  }
  if (existsSync(output) && !readFileSync(output, 'utf8').includes(marker)) {
    throw Error('The output path already contains a different document')
  }
  const html = buildPreview()
  writeFileSync(output, html)
  console.log('Offline workflow · ' + Buffer.byteLength(html) + ' bytes · ' + resolve(output))
}
