'use strict';

const {units, models} = window.workcells;
const $ = selector => document.querySelector(selector);
const mobile = matchMedia('(max-width:820px)');
const scene = $('#scene');
const images = $('#images');
const stations = $('#stations');
const theater = $('#theater');
const movie = $('video');
const catalog = location.protocol === 'file:'
  ? 'https://di-omics.github.io/autonomous-lab-instruments/'
  : '../';

// Percentages in the illustrations. Each entry gives x, wide y, tall y, stem height.
// Stagger nearby captions in the wide views so they never cover one another.
const coords={stx220:[33.5,32,36,14],el406:[39.3,38,40,23],star:[46.6,24,29,17],hotel:[56.4,30,34,19],pherastar:[59,30,33,29],lcms:[64,28,33,20],cytation10:[16.5,55,57,14],imagexpress:[20.8,43,48,19],aviti:[75,32,37,22],nextseq:[78.4,38,41,14],sh800:[82,44,50,27],cytoflex:[85,54,58,23],vspin:[53.5,34,39,17]};
const place={cell:{stx220:13,el406:29,star:25,hotel:11,pherastar:21,lcms:29},small:{stx220:13,el406:29,star:25,cytation10:16,imagexpress:14},paint:{stx220:13,imagexpress:14},seq:{pherastar:12,aviti:21},flow:{sh800:23,cytoflex:18}};

function make(tag, className, text = '') {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

let current = 0;
let focusKey = null;
const frames = units.map((study, index) => {
  const img = make('img', '');
  img.draggable = false;
  img.alt = '';
  img.onload = () => {
    if (current === index) images.classList.add('loaded');
  };
  img.onerror = () => {
    if (current === index) images.classList.remove('loaded');
  };
  images.insertBefore(img, stations);
  return img;
});

const groups = units.map((study, index) => {
  const wrapper = make('div', 'unit');
  const btn = make('button', 'select', study.name);
  const desc = make('div', 'desc', study.purpose);
  const parts = make('div', 'parts');
  wrapper.style.setProperty('--accent', study.color);
  btn.dataset.id = study.id;
  btn.onclick = () => select(index);
  desc.id = study.id + '-list';
  btn.setAttribute('aria-controls', desc.id);
  for (const key of study.keys) {
    const row = make('span', '');
    const part = make('button', 'model', models[key].label);
    part.dataset.key = key;
    part.onclick = () => inspect(key);
    row.append(part);
    parts.append(row);
  }
  desc.append(parts);
  wrapper.append(btn, desc);
  $('#studies').append(wrapper);
  return wrapper;
});

function resize() {
  const size = mobile.matches ? 'tall' : 'wide';
  frames.forEach((img, i) => img.src = 'stills/' + units[i].id + '-' + size + '.webp');
  if (focusKey) zoom(focusKey);
}

function zoom(key) {
  const [x, wideY, tallY] = coords[key];
  const k = mobile.matches ? 2 : 1.82;
  const shift = p => 100 * Math.max(1 - k, Math.min(0, 0.5 - p * k / 100));
  const y = (mobile.matches ? tallY : wideY) + 7;
  images.style.transform = 'translate(' + shift(x) + '%,' + shift(y) + '%) scale(' + k + ')';
}

function inspect(key) {
  focusKey = key === focusKey ? null : key;
  scene.classList.toggle('inspect', Boolean(focusKey));
  $('#inspectrow').hidden = !focusKey;
  document.querySelectorAll('.model').forEach(btn =>
    btn.setAttribute('aria-pressed', btn.dataset.key === focusKey));
  if (!focusKey) {
    images.style.transform = '';
    return;
  }
  zoom(focusKey);
  const model = models[focusKey];
  $('#spot').textContent = model.label;
  $('#record').href = catalog + '?inst=' + encodeURIComponent(model.catalogId) + '#hall';
  const uses = units.filter(study => study.keys.includes(key));
  $('#uses').textContent = uses.length === units.length
    ? 'Shared by all five studies' : uses.map(study => study.name).join(' · ');
}

function select(index, save = true) {
  current = units[index] ? index : 0;
  inspect(null);
  const item = units[current];
  document.documentElement.style.setProperty('--hue', item.color);
  frames.forEach((img, j) => {
    img.classList.toggle('on', j === current);
    img.alt = j === current ? 'Simulated ' + item.name + ' layout for ' + item.purpose.toLowerCase() + '.' : '';
  });
  images.classList.toggle('loaded', frames[current].naturalWidth > 0);
  $('#fallback').setAttribute('aria-hidden', 'true');
  groups.forEach((el, j) => {
    el.querySelector('.select').setAttribute('aria-pressed', j === current);
    el.querySelector('.desc').hidden = j !== current;
  });
  stations.replaceChildren();
  for (const key of item.keys) {
    const [x, y, , normal] = coords[key];
    const stem = place[item.id]?.[key] || normal;
    const tag = make('button', 'flag');
    tag.style.left = x + '%';
    tag.style.top = (y - stem) + '%';
    tag.style.setProperty('--stem', stem + '%');
    tag.append(make('span', '', models[key].label));
    tag.onclick = () => {
      inspect(key);
      $('#whole').focus({preventScroll: true});
    };
    tag.dataset.key = key;
    stations.append(tag);
  }
  if (save && location.hash.slice(1) !== item.id) history.replaceState(null, '', '#' + item.id);
}

$('#whole').onclick = () => {
  const key = focusKey;
  inspect(null);
  groups[current].querySelector('[data-key="' + key + '"]')?.focus({preventScroll:true});
};
$('.window').onclick = event => {
  if (focusKey && !event.target.closest('.flag')) inspect(null);
};
$('#labels').hidden = false;
$('#labels').onclick = () => {
  stations.hidden = !stations.hidden;
  $('#labels').setAttribute('aria-pressed', !stations.hidden);
  $('#labels').textContent = stations.hidden ? 'Show labels' : 'Hide labels';
};
$('#watch').onclick = event => {
  if (!theater.showModal) return;
  event.preventDefault();
  theater.showModal();
  movie.currentTime = 0;
  movie.play().catch(() => {});
};
theater.onclose = () => movie.pause();
$('#close').onclick = () => theater.close();
theater.onclick = e => { if (e.target === theater) theater.close(); };
document.addEventListener('keydown', e => {
  if (theater.open) return;
  if (e.key === 'Escape' && focusKey) $('#whole').click();
  if (e.target.matches('.select') && ['ArrowDown', 'ArrowUp'].includes(e.key)) {
    e.preventDefault();
    const next = (current + (e.key === 'ArrowDown' ? 1 : -1) + units.length) % units.length;
    select(next);
    groups[next].querySelector('button').focus();
  }
});

if (location.protocol === 'file:') {
  $('footer a').href = catalog + '#hall';
}
function loadStudy() {
  select(units.findIndex(study => study.id === location.hash.slice(1)), false);
}
addEventListener('hashchange', loadStudy);
mobile.addEventListener('change', resize);
resize();
loadStudy();
