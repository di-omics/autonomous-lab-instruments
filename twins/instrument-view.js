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
      colors.push(1 - .072 * strength, 1 - .054 * strength, 1 - .04 * strength);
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

  // Visual study only. Exterior proportions follow the LFXW data sheet
  // (Agilent 5994-3591EN, 455 x 465 mm, 698 mm high with the cover open).
  // Panel, hinge and internal shapes are approximate. No motion or control data.
  function lionheart(THREE, TW, spec) {
    const k = TW.begin(spec);
    const shell = '#f1f2f3', trim = '#c3c7cb', carbon = '#272a30', rubber = '#17191e';
    const flat = { edge: false };
    const block = (w, d, r, h, x, y, z, tint) =>
      k.ext(TW.rrect(w, d, r, 12), h, x, y, z - d / 2, tint,
        { axis: 'y', edge: false, smooth: true });
    const front = (w, h, r, d, x, y, z, tint) =>
      k.ext(TW.rrect(w, h, r, 12), d, x, y, z, tint,
        { axis: 'z', edge: false, smooth: true });
    for (const x of [-.194, .194]) {
      for (const z of [-.18, .196]) {
        k.cyl(.024, .006, x, 0, z, rubber, flat);
        k.cyl(.029, .022, x, .006, z, trim, { ...flat, r2: .031, seg: 42 });
      }
    }
    block(.443, .413, .025, .162, 0, .02, -.016, '#e5e7eb');
    for (const x of [-.19, .19]) block(.072, .099, .029, .162, x, .02, .182, shell);
    front(.317, .136, .006, .022, 0, .027, .195, '#717880');
    front(.313, .132, .005, .023, 0, .029, .196, shell);
    front(.259, .011, .005, .015, 0, .126, .213, trim);
    front(.26, .014, .006, .017, 0, .131, .214, shell);
    for (const [y, tint] of [[.064, '#4a73aa'], [.141, '#6eafb5']]) {
      for (const [r, length, color] of [[.014, .005, '#696f77'], [.012, .006, '#d5dcde'],
        [.01, .007, tint], [.008, .008, '#394854']]) {
        k.cyl(r, length, .19, y, .229, color, { ...flat, seg: 40, axis: 'z' });
      }
    }
    block(.455, .465, .029, .024, 0, .182, 0, carbon);
    block(.451, .461, .028, .004, 0, .206, 0, '#46494f');
    for (let i = 0; i < 18; i++) k.box(.002, .047, .003, .222, .111, -.155 + i * .007, carbon, flat);
    // Raised stage with nested edge rails, fasteners and a recessed window.
    block(.361, .278, .009, .012, .006, .21, .046, rubber);
    block(.314, .252, .005, .01, .022, .222, .05, '#454952');
    block(.259, .198, .007, .009, .03, .232, .049, '#1a1e23');
    block(.17, .124, .005, .002, .03, .241, .049, '#56606e');
    block(.16, .114, .003, .003, .03, .243, .049, '#252a30');
    for (const x of [-.133, .174]) {
      k.box(.006, .004, .246, x, .232, .051, trim, flat);
      for (const z of [-.057, .16]) k.cyl(.003, .002, x, .236, z, '#83868e', flat);
    }
    block(.17, .155, .02, .193, 0, .21, -.147, carbon);
    for (const x of [-.16,.16]) {
      k.cyl(.009, .213, x, .21, -.19, '#b6bbc4', {seg: 22, edge: false});
      k.cyl(.018, .038, x, .21, -.19, rubber, flat);
    }
    // The imaging head sits in the open center of the raised cover.
    block(.185, .236, .065, .065, 0, .31, -.047, rubber);
    k.cyl(.093, .063, 0, .31, .008, carbon, {seg: 64, edge: false});
    k.cyl(.048, .016, 0, .294, .008, '#444951', flat);
    k.cyl(.032, .006, 0, .288, .008, '#202833', flat);
    block(.207, .252, .074, .043, 0, .375, -.022, shell);
    for (const x of [-.168, .168]) {
      block(.04, .038, .009, .05, x, .21, -.209, carbon);
    }
    k.at([0, .25, -.219], [-1.16, 0, 0], () => {
      for (const side of [-1, 1]) {
        const x = side * .177;
        block(.101, .445, .026, .089, x, .006, .224, shell);
        block(.102, .445, .026, .012, x, -.005, .224, carbon);
        block(.086, .432, .023, .004, x, -.008, .224, '#474a50');
        for (const z of [.023, .392]) k.cyl(.003, .002, x, -.01, z, '#a5a9ae', flat);
      }
      block(.455, .115, .026, .09, 0, .006, .389, shell);
      block(.454, .117, .026, .012, 0, -.006, .389, carbon);
      block(.446, .11, .024, .003, 0, -.008, .389, '#494d53');
      front(.228, .019, .009, .003, 0, .051, .447, '#94999e');
      front(.219, .014, .007, .004, 0, .05, .447, trim);
    });
    const root = k.done();
    // Soft radiused crown. Its base sits flush with the rounded head below.
    const shape = new THREE.Shape(TW.rrect(.151, .196, .046, 12)
      .map(([x, z]) => new THREE.Vector2(x, z - .098)));
    const crown = new THREE.ExtrudeGeometry(shape, {
      depth: .017, bevelThickness: .03, bevelSize: .028, bevelSegments: 18
    });
    crown.rotateX(-Math.PI / 2);
    crown.translate(0, .418, -.022);
    const rgb = new Float32Array(crown.attributes.position.count * 3);
    const color = new THREE.Color(shell);
    for (let i = 0; i < rgb.length; i += 3) color.toArray(rgb, i);
    crown.setAttribute('color', new THREE.BufferAttribute(rgb, 3));
    const top = new THREE.Mesh(crown, TW.mat.solid);
    top.userData.tw = 'solid';
    root.add(top);
    return root;
  }

  function studio(THREE, view) {
    const { renderer, scene, sun, hemi } = view;
    const shadows = renderer.shadowMap;
    shadows.enabled = true;
    shadows.type = THREE.PCFSoftShadowMap;
    shadows.autoUpdate = false;
    sun.castShadow = true;
    sun.intensity = .49;
    hemi.intensity = .59;
    hemi.groundColor.setHex(0xd0d8e0);
    const rim = new THREE.DirectionalLight(0xe8f3ff, .285);
    rim.position.set(3.2, 1, -4);
    scene.add(rim);
    sun.shadow.mapSize.set(1024, 1024);
    sun.shadow.bias = -.00025;
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(1, 1),
      new THREE.ShadowMaterial({ color: 0x536072, opacity: .105, depthWrite: false }));
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    floor.renderOrder = -2;
    // Spread the footprint on the white base without blurring panel edges.
    floor.material.onBeforeCompile = shader => {
      shader.fragmentShader = shader.fragmentShader.replace('#include <shadowmask_pars_fragment>', `
        float getShadowMask() {
          #if defined(USE_SHADOWMAP) && NUM_DIR_LIGHT_SHADOWS > 0
            vec3 uvz = vDirectionalShadowCoord[0].xyz / vDirectionalShadowCoord[0].w;
            if (any(lessThan(uvz, vec3(0.))) || any(greaterThan(uvz, vec3(1.)))) return 1.;
            vec2 v = vec2(.0037, .0);
            float sum = 0.;
            for (int i = 0; i < 20; ++i) {
              vec2 d = v * sqrt(float(i) + .5);
              sum += texture2DCompare(directionalShadowMap[0], uvz.xy+d, uvz.z-.0002);
              v = mat2(-.7374, .6755, -.6755, -.7374) * v;
            }
            return sum / 20.;
          #else
            return 1.;
          #endif
        }`);
    };
    scene.add(floor);

    const surface = { vertexColors: true, polygonOffset: true, polygonOffsetUnits: 1,
      polygonOffsetFactor: 1, specular: 0x252525, shininess: 44 };
    const materials = {
      solid: new THREE.MeshPhongMaterial(surface),
      glass: new THREE.MeshPhongMaterial({ ...surface, transparent: true, opacity: .69,
        depthWrite: false, shininess: 80, specular: 0xa4b8c9 }),
      line: new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: .26, depthWrite: false })
    };
    // Gentle ground bounce and broad studio strip reflections in view space.
    const height = { value: 1 };
    for (const panel of [false, true]) {
      const mat = panel ? materials.glass : materials.solid;
      mat.customProgramCacheKey = () => 'studio-' + mat.type + '-' + panel;
      mat.onBeforeCompile = shader => {
        shader.uniforms.bodyHeight = height;
        shader.vertexShader = 'varying float level; uniform float bodyHeight;\n' +
          shader.vertexShader.replace('#include <project_vertex>', `
            #include <project_vertex>
            level = clamp((modelMatrix * vec4(transformed, 1.)).y / bodyHeight, 0., 1.);`);
        shader.fragmentShader = 'varying float level;\n' +
          shader.fragmentShader.replace('#include <tonemapping_fragment>', `
            vec3 eye = normalize(vViewPosition);
            vec3 refl = reflect(-eye, normal);
            float angle = 1. - clamp(dot(normal, eye), 0., 1.);
            float lightbox = 1. - smoothstep(.12,.24,abs(refl.x - .22*refl.y + .73));
            float strip = smoothstep(.66,.71,refl.y) * (1. - smoothstep(.82,.94,refl.y));
            gl_FragColor.rgb *= .83 + .17 * sqrt(level);
            gl_FragColor.rgb += vec3(.91,.96,1.) * (${panel ? '.3' : '.062'} *
              (lightbox + strip) + ${panel ? '.28' : '.12'} * pow(angle,3.));
            #include <tonemapping_fragment>`);
      };
    }
    function light(root) {
      const { size, bounds } = root.userData;
      height.value = size.h;
      const scale = Math.max(size.w, size.d, size.h);
      const center = new THREE.Vector3().fromArray(bounds.min)
        .lerp(new THREE.Vector3().fromArray(bounds.max), .5);
      sun.target.position.copy(center);
      sun.position.set(-1.8, 3.2, 2.35).multiplyScalar(scale).add(center);
      const span = scale * .93;
      Object.assign(sun.shadow.camera, {left:-span, right:span, top:span,
        bottom:-span, near:scale, far:7 * scale});
      sun.shadow.normalBias = scale * .0015;
      sun.shadow.camera.updateProjectionMatrix();
      floor.scale.setScalar(scale * 5);
      floor.position.set(center.x, -.0001 * scale, center.z);
      root.traverse(o => {
        const part = o.userData.tw;
        if (!materials[part]) return;
        o.material = materials[part];
        o.castShadow = o.receiveShadow = part === 'solid';
      });
      shadows.needsUpdate = true;
    }
    function dispose() {
      floor.geometry.dispose();
      floor.material.dispose();
      sun.shadow.map?.dispose();
      Object.values(materials).forEach(m => m.dispose());
    }
    return { light, dispose };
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
    const lighting = studio(THREE, view);
    view.scene.add(grid);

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
          const display = { ...spec, colors: {
            ...spec.colors, body: '#fafbfc', body2: '#e5edf2', base: '#cbd7e0',
            dark: '#253342', glass: '#adcbe0', accent: '#628cb6', metal: '#afbfce',
            deck: '#cfdee4', edge: '#617789', soft: '#a2b7c3'
          } };
          const next = spec.twin_id === 'agilent-lionheart-fx' ? lionheart(THREE, TW, display) : TW.build(display);
          if (next.userData.fallback || next.userData.error) {
            TW.dispose(next);
            return false;
          }
          if (model) view.remove(model);
          model = view.add(next);
          const { size } = model.userData;
          lighting.light(model);
          grid.scale.setScalar(Math.max(size.w, size.d, size.h) / 7);
        }
        view.frame(model, { fit: 'rest', pad: 1.12,
          az: home ? .51 : view.goal.az, el: home ? .34 : view.goal.el });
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
      view.renderer.shadowMap.needsUpdate = true;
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
      grid.geometry.dispose();
      grid.material.dispose();
      lighting.dispose();
      view.dispose();
      pending = model = null;
    }
    return { show, reset, resize, dispose };
  };
})(window);
