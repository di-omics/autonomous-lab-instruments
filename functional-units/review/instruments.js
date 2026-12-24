(() => {
  const paint = {
    top: "#50685c",
    body: "#334b42",
    side: "#253e35",
    dark: "#192f29",
    bezel: "#132c25",
    glass: "#234a40",
    outline: "#d0d4bc",
    muted: "#829989",
    shadow: "rgba(2,18,13,0.30)",
    mint: "#97ebc1"
  };

  globalThis.drawInstrument = function drawInstrument(canvas, cellKey) {
    const context = canvas.getContext("2d");
    if (!context) return;
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const density = Math.min(globalThis.devicePixelRatio || 1, 3);
    const width = Math.round(rect.width * density);
    const height = Math.round(rect.height * density);
    if (canvas.width !== width) canvas.width = width;
    if (canvas.height !== height) canvas.height = height;
    context.setTransform(1, 0, 0, 1, 0, 0);
    context.clearRect(0, 0, width, height);
    const scale = Math.min(width / 360, height / 206);
    context.setTransform(scale, 0, 0, scale, (width - 360 * scale) / 2, (height - 206 * scale) / 2);
    context.lineJoin = "round";
    context.lineCap = "round";

    function project([x, depth, elevation]) {
      return [70 + x + depth * 0.65, 139 + x * 0.245 - depth * 0.39 - elevation];
    }

    function path(points, fill, stroke, weight = 1, close = true) {
      const [first, ...rest] = points.map(project);
      context.beginPath();
      context.moveTo(...first);
      rest.forEach(point => context.lineTo(...point));
      if (close) context.closePath();
      if (fill) {
        context.fillStyle = fill;
        context.fill();
      }
      if (stroke) {
        context.lineWidth = weight;
        context.strokeStyle = stroke;
        context.stroke();
      }
    }

    function line(points, color = paint.muted, weight = 0.85) {
      path(points, null, color, weight, false);
    }

    // A front elevation extruded toward the back gives each enclosure its visible side and lid.
    // The profile runs along the base from left to right, then returns along the lid.
    function enclosure(profile, front, back, frontFill = paint.body, sideFill = paint.side, topFill = paint.top) {
      const point = ([x, z], depth) => [x, depth, z];
      profile.forEach((start, index) => {
        const end = profile[(index + 1) % profile.length];
        const rise = end[1] - start[1];
        const run = end[0] - start[0];
        if (rise * 0.65 - run * 0.55 <= 0) return;
        const color = -run > rise ? topFill : sideFill;
        path([point(start, front), point(start, back), point(end, back), point(end, front)],
          color, paint.outline, 0.95);
      });
      path(profile.map(p => point(p, front)), frontFill, paint.outline, 1.1);
    }

    function box(x, depth, z, w, d, h, ...colors) {
      enclosure([[x, z], [x + w, z], [x + w, z + h], [x, z + h]], depth, depth + d, ...colors);
    }

    function face(x, z, w, h, fill, stroke = paint.muted, depth = 0) {
      path([[x, depth, z], [x + w, depth, z], [x + w, depth, z + h], [x, depth, z + h]],
        fill, stroke, 0.8);
    }

    function dot(x, depth, z, radius, color) {
      const [px, py] = project([x, depth, z]);
      context.beginPath();
      context.arc(px, py, radius, 0, 2 * Math.PI);
      context.fillStyle = color;
      context.fill();
    }

    function sideSlots(x, startDepth, z, count) {
      for (let i = 0; i < count; i++) {
        const d = startDepth + i * 3.8;
        line([[x, d, z], [x, d, z + 12]], paint.dark, 1.8);
      }
    }

    function scanner() {
      enclosure([[0, 7], [176, 7], [176, 63], [155, 83], [15, 83], [0, 64]], 0, 76);
      // Broad smoked access window, with the carriage visible behind the glass.
      path([[12, 0, 57], [26, 0, 73], [127, 0, 73], [136, 0, 62], [136, 0, 36], [12, 0, 36]],
        paint.glass, paint.outline);
      line([[16, 0, 42], [130, 0, 42]], paint.muted);
      line([[26, 0, 67], [123, 0, 67]], paint.muted);
      face(69, 49, 26, 10, paint.dark);
      face(75, 45, 13, 4, paint.mint, null);
      line([[19, 0, 58], [29, 0, 69]], "#497265");
      line([[25, 0, 58], [35, 0, 69]], "#497265");
      face(18, 15, 98, 12, paint.bezel);
      box(27, -22, 14, 82, 25, 3, paint.dark, paint.side, paint.body);
      for (let i = 0; i < 3; i++) {
        const x = 33 + i * 26;
        path([[x,-19,17],[x+20,-19,17],[x+20,-1,17],[x,-1,17]], "#467463", paint.muted, 0.6);
        line([[x+3,-15,17],[x+16,-15,17]], paint.mint, 1.3);
      }
      face(147, 36, 16, 15, paint.bezel);
      line([[150,0,46],[160,0,46]], paint.mint, 1.3);
      dot(155, 0, 24, 1.8, paint.mint);
      sideSlots(176, 30, 21, 9);
    }

    function cytometer() {
      enclosure([[16,7],[154,7],[154,91],[146,101],[25,101],[16,92]], 0, 65);
      face(24, 19, 60, 68, paint.glass, paint.outline);
      face(32, 27, 44, 43, paint.bezel);
      box(37, -5, 28, 33, 5, 3, paint.dark, paint.side, paint.top);
      line([[54,0,65],[54,0,44]], paint.muted, 1.5);
      dot(54, 0, 44, 2.6, paint.mint);
      face(88, 49, 58, 37, paint.bezel, paint.outline);
      line([[94,0,80],[94,0,55],[140,0,55]], paint.muted, 0.7);
      for (let i = 0; i < 39; i++) {
        const t = i / 38;
        const x = 99 + t * 35 + 2.7 * Math.sin(i * 8.2);
        const z = 59 + t * 15 + 3.0 * Math.cos(i * 3.6);
        dot(x, 0, z, 0.85, i % 4 === 0 ? paint.outline : paint.mint);
      }
      line([[92,0,35],[139,0,35]], paint.muted);
      dot(138, 0, 25, 1.9, paint.mint);
      sideSlots(154, 20, 22, 9);
    }

    function comparisonStation() {
      box(8, 10, 7, 156, 51, 19, paint.dark, paint.side, paint.body);
      face(17, 13, 44, 5, paint.bezel, paint.muted, 10);
      dot(152, 10, 16, 1.7, paint.mint);
      box(50, 26, 26, 70, 18, 3);
      box(79, 30, 29, 13, 9, 12);
      enclosure([[10,41],[159,41],[159,98],[156,102],[13,102],[10,98]], 23, 29);
      face(16, 47, 137, 49, paint.bezel, paint.muted, 23);
      // Paired reference traces on one display with the same horizontal baseline.
      for (let i = 0; i < 2; i++) {
        const x = 22 + 65*i;
        line([[x,23,89],[x,23,53],[x+57,23,53]], paint.muted, 0.7);
        const waveform = [[0,0],[7,0],[12,3],[16,1],[22,5],[27,22],[31,10],[35,13],[39,4],[47,2],[53,2]];
        line(waveform.map(([dx,dz]) => [x+2+dx,23,57+dz]), i ? paint.outline : paint.mint, 1.65);
      }
      box(41, -21, 2, 88, 21, 3, paint.dark, paint.side, paint.body);
      for (let row = 0; row < 3; row++) {
        const d = -16 + row * 5;
        for (let col = 0; col < 12; col++) {
          const x = 47 + col * 6.35;
          line([[x,d,5],[x+3.8,d,5]], paint.muted, 1.05);
        }
      }
    }

    const draw = {genomics: scanner, flow: cytometer, screen: comparisonStation}[cellKey];
    if (typeof draw !== "function") return;
    path([[-12,-28,0],[186,-28,0],[186,80,0],[-12,80,0]], paint.shadow, null);
    enclosure([[-10,0],[182,0],[182,6],[-10,6]], -10, 81, paint.dark, paint.dark, "#314a3e");
    draw();
  };
})();
