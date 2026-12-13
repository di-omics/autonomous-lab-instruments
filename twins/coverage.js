/* One square per catalog ID. Keep file readers and limited readbacks distinct. */
function showCoverage(data, select) {
  'use strict';
  const $ = id => document.getElementById(id);
  const roles = ['adapter', 'readback', 'data', 'gap'];
  const names = ['Broader adapters', 'Limited readbacks', 'Data only', 'Adapter gaps'];
  const tiles = data.twins.slice().sort((a, b) => roles.indexOf(a[7]) - roles.indexOf(b[7]));
  const tested = t => t[9] === t[10] && t[10] > 0 && t[11] > 0 && t[12] > 0;
  const totals = key => tiles.reduce((sum, t) => sum + t[key], 0).toLocaleString('en-US');
  const complete = tiles.filter(tested).length;
  const coded = tiles.filter(t => t[7] !== 'gap' && t[8] > 0).length;
  const views = [
    ['Simulation', complete, totals(9) + ' scripted world cases passed. Separate checks covered ' +
        totals(11) + ' reference trials and ' + totals(12) + ' imports of synthetic records.'],
    ['Dedicated code', coded, totals(8) + ' adapter checks passed. Some entries share code. Readbacks can be limited to a cached field.'],
    ['Hardware validation', 0, 'No hardware trials are scored in this benchmark. A passing simulation cannot establish performance on a physical unit.']
  ];
  const matrix = $('matrix'), legend = $('legend'), buttons = [], squares = [];
  const hint = 'Select a square or search the catalog below.';
  let active = 0;
  function focusTile(i) {
    squares[active].tabIndex = -1;
    active = Math.max(0, Math.min(i, squares.length - 1));
    squares[active].tabIndex = 0;
    squares[active].focus({preventScroll:true});
  }
  tiles.forEach((t, index) => {
    const square = document.createElement('button');
    const title = t[1] + ' ' + t[2] + ' · ' + names[roles.indexOf(t[7])];
    square.setAttribute('aria-label', title);
    square.dataset.kind = t[7];
    square.dataset.sim = String(tested(t));
    square.tabIndex = index === 0 ? 0 : -1;
    square.onclick = () => select(t);
    square.onpointerenter = square.onfocus = () => { $('hoverName').textContent = title; };
    square.onkeydown = event => {
      const delta = {ArrowDown:31, ArrowUp:-31, ArrowLeft:-1, ArrowRight:1, Home:-index, End:tiles.length-index-1};
      if (!Object.prototype.hasOwnProperty.call(delta,event.key)) return;
      event.preventDefault();
      focusTile(index + delta[event.key]);
    };
    squares.push(square);
    matrix.appendChild(square);
  });
  $('hoverName').textContent = hint;
  matrix.onpointerleave = matrix.onfocusout = () => { $('hoverName').textContent = hint; };
  function show(i) {
    buttons.forEach((b, j) => b.setAttribute('aria-pressed', String(i === j)));
    matrix.dataset.mode = String(i);
    $('scopeNote').textContent = views[i][2];
    legend.textContent = '';
    const labels = i === 1 ? roles.map((role,j) => [role, data.meta.software[role], names[j]]) :
      (i === 0 ? [['sim',complete,'Passed all three simulation suites'],['gap',tiles.length-complete,'Incomplete']] :
        [['gap',tiles.length,'Awaiting hardware validation']]);
    labels.forEach(([kind, count, label]) => {
      if (!count) return;
      const item = document.createElement('span');
      item.dataset.kind = kind;
      item.textContent = count + ' ' + label.toLowerCase();
      legend.appendChild(item);
    });
  }
  views.forEach(([label,count],i) => {
    const button = document.createElement('button'), total = document.createElement('b');
    total.textContent = count + ' / ' + tiles.length;
    button.append(label, total);
    button.onclick = () => show(i);
    buttons.push(button);
    $('views').appendChild(button);
  });
  show(1);
  $('coverage').hidden = false;
}
