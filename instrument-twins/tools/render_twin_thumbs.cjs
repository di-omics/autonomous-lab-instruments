// Rebuild the white catalog thumbnails with Chrome and playwright-core.
// Run from the repository: node instrument-twins/tools/render_twin_thumbs.cjs
// A single renderer is reused across the collection. All requests stay in memory.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');

const root = path.resolve(__dirname, '../..');
const out = path.join(root, 'twins/thumbs');
const layout = { columns: 5, rows: 5, width: 336, height: 216 };
const entry = 'http://localhost/twins/';
const assets = /^\/(?:twins\/(?:catalog\.js|instrument-view\.js|showcase\.js|twins\.json|hall\/station-\d+\.webp)|js\/(?:three\.min|twins)\.js|data\/(?:twins|inventory)\.json)$/;

async function build() {
  const browser = await chromium.launch({
    channel: 'chrome', headless: true,
    args: ['--disable-background-networking', '--disable-extensions', '--enable-unsafe-swiftshader']
  });
  try {
    const page = await browser.newPage({ deviceScaleFactor: 1.5, viewport: {width: 420, height: 300} });
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.href === entry) {
        return route.fulfill({contentType: 'text/html', body:
          '<!doctype html><meta charset="utf-8"><link rel="icon" href="data:,">' +
          '<canvas></canvas><script src="catalog.js"></script><script src="showcase.js"></script>' +
          '<script src="instrument-view.js"></script>'});
      }
      if (url.origin !== 'http://localhost' || !assets.test(url.pathname)) return route.abort();
      return route.fulfill({path: path.join(root, url.pathname)});
    });
    page.on('console', m => { if (m.type() === 'info') console.log(m.text()); });
    await page.goto(entry);
    const {items, encoded, unique} = await page.evaluate(async ({columns, rows, width, height}) => {
      const catalog = await (await fetch('twins.json')).json();
      const featured = FEATURED.map(row => row[0]);
      const ids = [...new Set([...featured, ...catalog.twins.map(row => row[0])])];
      if (ids.length !== catalog.meta.instruments || ids.length !== catalog.twins.length)
        throw Error('Featured stations and catalog do not agree');
      // WorldCatalog loads THREE and the same drawing code used on the details page.
      await WorldCatalog.visual(ids[0]);
      const canvas = document.querySelector('canvas');
      canvas.style.cssText = 'width:' + width + 'px;height:' + height + 'px';
      const drawing = instrumentDrawing(canvas);
      if (!drawing) throw Error('WebGL unavailable');
      const surface = (w,h) => {
        const bitmap = document.createElement('canvas');
        bitmap.width = w; bitmap.height = h;
        const ctx = bitmap.getContext('2d', {alpha:false, willReadFrequently:true});
        ctx.imageSmoothingQuality = 'high';
        ctx.fillStyle = '#fff';
        return ctx;
      };
      const tile = surface(width, height);
      const atlas = surface(columns * width, rows * height);
      const capacity = columns * rows;
      const items = {}, encoded = [], pixels = new Map();
      // Make the grid and the cut edge of the workstation tables fade to white.
      const fade = (x, y) => {
        const g = tile.createLinearGradient(0, 0, x, y);
        for (const [at,opacity] of [[0,1],[.06,0],[.94,0],[1,1]]) {
          g.addColorStop(at, 'rgba(255,255,255,' + opacity + ')');
        }
        return g;
      };
      const fades = [fade(width,0),fade(0,height)];
      function ink(data) {
        let n = 0;
        for (let i=0; i<data.length; i+=4) if (data[i]<204 || data[i+1]<204 || data[i+2]<204) n++;
        return n;
      }
      // Decode each finished sheet and check every populated slot before saving it.
      async function finish(used) {
        const image = new Image();
        image.src = atlas.canvas.toDataURL('image/webp', .87);
        await image.decode();
        if (image.naturalWidth !== columns*width || image.naturalHeight !== rows*height)
          throw Error('Unexpected sheet dimensions');
        atlas.drawImage(image,0,0);
        for (let i=0; i<used; i++) {
          const data = atlas.getImageData((i%columns)*width, Math.floor(i/columns)*height, width, height).data;
          if (ink(data)<100) throw Error('Empty encoded tile '+encoded.length+'/'+i);
        }
        encoded.push(image.src.split(',')[1]);
        atlas.fillRect(0,0,columns*width,rows*height);
        console.info('Verified sheet '+(encoded.length-1)+' with '+used+' drawings');
      }
      atlas.fillRect(0,0,columns*width,rows*height);
      const genericShapes = new Map();
      for (const [order,id] of ids.entries()) {
        const spec = await WorldCatalog.visual(id);
        const generic = !!spec.generic && order >= featured.length;
        const shape = generic && JSON.stringify([spec.archetype,spec.dims_mm]);
        if (shape && genericShapes.has(shape)) {
          items[id] = genericShapes.get(shape);
          continue;
        }
        tile.fillStyle = '#fff';
        tile.fillRect(0,0,width,height);
        if (order < featured.length) {
          const photo = new Image();
          photo.src = 'hall/station-'+(order+1)+'.webp';
          await photo.decode();
          const scale = Math.min(width/photo.width,height/photo.height);
          const w = scale*photo.width, h = scale*photo.height;
          tile.drawImage(photo,(width-w)/2,(height-h)/2,w,h);
        } else {
          if (!drawing.show(spec)) throw Error('Cannot draw '+id);
          // Copy immediately while the WebGL drawing buffer is still current.
          tile.drawImage(canvas,0,0,width,height);
        }
        for (const gradient of fades) {
          tile.fillStyle = gradient;
          tile.fillRect(0,0,width,height);
        }
        const data = tile.getImageData(0,0,width,height).data;
        if (ink(data)<100) throw Error('Empty illustration for '+id);
        const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', data));
        const key = hash.join('.');
        if (!pixels.has(key)) {
          const index = pixels.size % capacity;
          pixels.set(key, {sheet:encoded.length,index});
          atlas.drawImage(tile.canvas,(index%columns)*width,Math.floor(index/columns)*height);
          if (index === capacity-1) await finish(capacity);
        }
        items[id] = {...pixels.get(key),generic};
        if (shape) genericShapes.set(shape,items[id]);
      }
      if (pixels.size % capacity) await finish(pixels.size % capacity);
      drawing.dispose();
      return {items,encoded,unique:pixels.size};
    }, layout);
    const files = encoded.map(b64 => Buffer.from(b64,'base64'));
    const index = JSON.stringify({...layout,items})+'\n';
    const bytes = files.reduce((sum,file)=>sum+file.length,Buffer.byteLength(index));
    assert(files.every(file=>file.subarray(8,12).toString()==='WEBP'));
    assert.equal(files.length,Math.ceil(unique/(layout.columns*layout.rows)));
    const total = Object.keys(items).length;
    const generic = Object.values(items).filter(item=>item.generic).length;
    console.log({total,generic,unique,sheets:files.length,bytes});
    await fs.mkdir(out,{recursive:true});
    for (const [i,file] of files.entries()) await fs.writeFile(path.join(out,i+'.webp'),file);
    await fs.writeFile(path.join(out,'index.json'),index);
  } finally {
    await browser.close();
  }
}

build().catch(error => {console.error(error); process.exitCode=1;});
