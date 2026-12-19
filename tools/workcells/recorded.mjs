// Exercise the same decoder and interpolation as the browser without opening a WebGL context.
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { inflateSync } from 'node:zlib';
import { Sensors } from './harness.mjs';

const site = new URL('../../functional-units/', import.meta.url);
const renderer = readFileSync(new URL('gl.js', site), 'utf8');
const { Pack, Protocol } = runInNewContext(renderer + '\n({ Pack, Protocol })', { TextDecoder });
const raw = inflateSync(readFileSync(new URL('hall.bin', site)));
const pack = new Pack(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength));
const facts = JSON.parse(readFileSync(new URL('facts.json', import.meta.url), 'utf8'));
export const H = pack.H;
export function study(id) {
  const p = new Protocol({ H, P: pack, lives: [] }, id);
  const see = new Sensors({
    names: H.names, movers: H.movers, pose: (t, out) => p.pose(t, out), plates: p.plates, facts,
  });
  return { p, see };
}
