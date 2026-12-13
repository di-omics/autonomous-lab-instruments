/* Single, static instrument study. Load after three.min.js and twins.js.
   TW.Viewer handles pointer gestures and draws on input without an animation loop. */
(function (global) {
  'use strict';

  function floorGrid(THREE) {
    // Fade the lines into the paper, leaving the edges of the canvas white.
    const positions = [], colors = [];
    function point(x, z) {
      const strength = Math.max(0, 1 - (x * x + z * z) / 225);
      positions.push(x, 0, z);
      colors.push(1 - .15 * strength, 1 - .10 * strength, 1 - .08 * strength);
    }
    for (let i = -14; i <= 14; i++) {
      for (let j = -15; j < 15; j++) {
        point(i, j); point(i, j + 1);
        point(j, i); point(j + 1, i);
      }
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
    const grid = new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({ vertexColors: true }));
    grid.position.y = -.001;
    return grid;
  }

  global.instrumentDrawing = function (canvas) {
    const { THREE, TW } = global;
    if (!canvas || !THREE || !TW || !TW.build || !TW.Viewer) return null;
    let view;
    try {
      view = new TW.Viewer(canvas, { fov: 17, background: '#ffffff', scrollSafe: true });
    } catch (_) {
      return null;
    }
    const grid = floorGrid(THREE);
    const pad = new THREE.Mesh(new THREE.PlaneGeometry(1, 1),
      new THREE.MeshBasicMaterial({ color: 0x9ad4d0, transparent: true, opacity: .18, depthWrite: false }));
    pad.rotation.x = -Math.PI / 2;
    pad.renderOrder = -2;
    view.scene.add(grid, pad);

    let model = null, pending = null, home = true, width = 0, height = 0;
    function resize() {
      if (view.disposed) return false;
      if (document.hidden || (!model && !pending)) return true;
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (!w || !h) return true;
      const box = canvas.getBoundingClientRect();
      if (box.bottom <= 0 || box.top >= global.innerHeight ||
          box.right <= 0 || box.left >= global.innerWidth) return true;
      if (!pending && !home && w === width && h === height) return true;
      try {
        if (pending) {
          const spec = pending;
          pending = null;
          const next = TW.build({ ...spec, colors: {
            ...spec.colors, body: '#fafcfd', body2: '#e5edf2', base: '#cbd7e0',
            dark: '#425669', glass: '#b1d6dc', accent: '#5b9ca3', metal: '#afbfce',
            deck: '#cfdee4', edge: '#617789', soft: '#a2b7c3'
          } });
          if (next.userData.fallback || next.userData.error) {
            TW.dispose(next);
            return false;
          }
          if (model) view.remove(model);
          model = view.add(next);
          const { size, bounds } = model.userData;
          grid.scale.setScalar(Math.max(size.w, size.d, size.h) / 7);
          pad.scale.set(size.w * 1.14, size.d * 1.14, 1);
          pad.position.set((bounds.min[0] + bounds.max[0]) / 2, -.0005,
            (bounds.min[2] + bounds.max[2]) / 2);
        }
        view.frame(model, { fit: 'rest', pad: 1.12,
          az: home ? .51 : view.goal.az, el: home ? .39 : view.goal.el });
        view.render();
        width = w; height = h; home = false;
        return true;
      } catch (_) {
        return false;
      }
    }

    function show(spec) {
      if (view.disposed || !spec || !TW.arch[spec.archetype]) return false;
      pending = spec;
      return reset();
    }
    function reset() {
      home = true;
      return resize();
    }
    const sizeObserver = global.ResizeObserver && new ResizeObserver(resize);
    const visibility = global.IntersectionObserver && new IntersectionObserver(resize);
    if (sizeObserver) sizeObserver.observe(canvas);
    if (visibility) visibility.observe(canvas);
    document.addEventListener('visibilitychange', resize);
    canvas.addEventListener('webglcontextrestored', reset);
    function dispose() {
      if (view.disposed) return;
      if (sizeObserver) sizeObserver.disconnect();
      if (visibility) visibility.disconnect();
      document.removeEventListener('visibilitychange', resize);
      canvas.removeEventListener('webglcontextrestored', reset);
      for (const item of [grid, pad]) {
        item.geometry.dispose();
        item.material.dispose();
      }
      view.dispose();
      pending = model = null;
    }
    return { show, reset, resize, dispose };
  };
})(window);
