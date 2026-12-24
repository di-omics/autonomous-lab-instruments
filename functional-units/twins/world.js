// The twin clock supplies recording seconds. All arm, carrier and door poses
// come from the same packed scene used by the original instrument hall.
globalThis.WorkcellWorld = (() => {
  "use strict";

  const ids = ["cell", "small", "paint", "seq", "flow"];
  const roomTarget = [0, 0.7, -0.2];
  const originalEye = [-0.7282, 9.4384, 14.364];
  const defaultOffset = V3.sub(originalEye, roomTarget);
  const roomRadius = V3.len(defaultOffset);
  const initialYaw = Math.atan2(defaultOffset[0], defaultOffset[2]);
  const initialPitch = Math.asin(defaultOffset[1] / roomRadius);

  function create({ canvas, onStatus = () => {} }) {
    let unit = "small";
    let view = "room";
    let seconds = 0;
    let requestedJob = -1;
    let hall;
    let protocol;
    let pose;
    let mobileIndex;
    let chosenFile;
    let generation = 0;
    let pending = 0;
    let settling = 0;
    let ready = false;
    let lastLighting;
    let orbit = { yaw: initialYaw, pitch: initialPitch, zoom: 1 };
    let drag = null;
    const base = new URL("../hall.bin", document.baseURI);

    function disable(message) {
      ready = false;
      hall = null;
      protocol = null;
      cancelAnimationFrame(pending);
      pending = 0;
      canvas.style.opacity = "0";
      onStatus("unavailable", message);
    }

    function bindUnit() {
      protocol = new Protocol(hall, unit);
      hall.setLight([[hall.H.units.findIndex(item => item.id === unit), 1]], 0.86);
      lastLighting = undefined;
      hall.lastVP = null;
    }

    function schedule() {
      if (hall && !pending) pending = requestAnimationFrame(render);
    }

    function refresh() {
      settling = 0;
      schedule();
    }

    function roomCamera(width, height) {
      const { yaw, pitch, zoom } = orbit;
      const distance = roomRadius * zoom;
      const c = Math.cos(pitch);
      const eye = V3.add(roomTarget, [
        distance * Math.sin(yaw) * c,
        distance * Math.sin(pitch),
        distance * Math.cos(yaw) * c
      ]);
      // These are the normalized projected bounds of the hall from its
      // original overview. The shorter viewport dimension limits the fit.
      const scale = Math.min(width * 0.95 / 0.886, height * 0.93 / 0.336);
      return camera(eye, roomTarget, 2 * Math.atan(height / (2 * scale)) * 180 / Math.PI, width, height);
    }

    function followCamera(job, index, time, width, height) {
      const offset = protocol.plates[job.plate].node * 8;
      const target = Array.from(pose.subarray(offset, offset + 3));
      const views = globalThis.WorkcellCameras?.[unit]?.[index];
      let fraction = ease(clamp((time - job.pick) / (job.set - job.pick)));
      let direction = [-0.4, 0.72, 0.48];
      if (views) {
        const source = views.pick.slice(3), destination = views.set.slice(3);
        const dx = destination[0] - source[0], dz = destination[2] - source[2];
        const planarSpan = dx * dx + dz * dz;
        // Recorded grabs include a dwell with the plate still over its nest.
        // Change access sides as the carrier physically traverses the gap.
        if (time > job.pick && time < job.set && planarSpan > 0.01) {
          fraction = ease(clamp(((target[0] - source[0]) * dx + (target[2] - source[2]) * dz) / planarSpan));
        }
        const pick = V3.sub(views.pick.slice(0, 3), source);
        const set = V3.sub(views.set.slice(0, 3), destination);
        direction = V3.mix(pick, set, fraction);
        // The two access faces can point in opposite directions. Lift the
        // sightline between them to keep the carried plate above the rail.
        direction[1] += 0.24 * Math.sin(Math.PI * fraction);
      }
      const eye = V3.add(target, V3.mul(direction, 1.23 + 0.3 * Math.sin(Math.PI * fraction)));
      const fov = 2 * Math.atan(Math.tan(42 * Math.PI / 360) * Math.max(1, 1.18 * height / width)) * 180 / Math.PI;
      return camera(eye, target, fov, width, height);
    }

    function render() {
      pending = 0;
      if (!hall || !protocol) return;
      const width = canvas.clientWidth, height = canvas.clientHeight;
      if (!width || !height) return;
      try {
        const ratio = Math.min(devicePixelRatio || 1, 1.6, Math.sqrt(1250000 / (width * height)));
        const w = Math.max(1, Math.round(width * ratio)), h = Math.max(1, Math.round(height * ratio));
        if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
        const time = clamp(seconds, 0, protocol.len);
        const fallback = protocol.jobs.findIndex(job => time <= job.lines.at(-1).t1);
        const index = requestedJob >= 0 && requestedJob < protocol.jobs.length
          ? requestedJob : fallback >= 0 ? fallback : protocol.jobs.length - 1;
        const job = protocol.jobs[index];
        protocol.pose(time, pose);
        protocol.fill(time);
        writeNodes(hall, pose);
        const m = mobileIndex * 8;
        const turn = 2 * Math.atan2(pose[m + 4], pose[m + 6]);
        hall.bot = [pose[m], pose[m + 2], Math.cos(turn), Math.sin(turn)];
        if (lastLighting !== index) {
          lastLighting = index;
          hall.accent({ [job.from.split(".")[0]]: 1.25, [job.to.split(".")[0]]: 1.35, rail: job.by === "arm" ? 1 : 0 });
        }
        hall.rail[0] = hall.nodes[(hall.car + 1) * 16 + 3];
        const cam = view === "room" ? roomCamera(width, height) : followCamera(job, index, time, width, height);
        if (view === "follow") {
          const nearest = Object.keys(hall.boxes).map(Number).filter(i => pose[i * 8 + 7] > 0.5)
            .map(i => [i, V3.len(V3.sub(pose.subarray(i * 8, i * 8 + 3), cam.target))])
            .sort((a, b) => a[1] - b[1]).slice(0, 8).map(item => item[0]);
          hall.shadows(nearest, true);
        } else {
          hall.shadows([], false);
        }
        hall.draw(cam, protocol, { quiet: settling > 0, fresh: settling === 0 });
        if (!ready) {
          ready = true;
          canvas.style.opacity = "1";
          onStatus("ready", "Recorded 3D workcell loaded.");
        }
        if (++settling < 4) schedule();
      } catch (error) {
        console.warn("Workcell rendering failed", error);
        disable("The 3D view could not be drawn on this device.");
      }
    }

    async function load(file) {
      const token = ++generation;
      if (file) chosenFile = file;
      canvas.style.opacity = "0";
      onStatus("loading", "Loading the recorded 3D hall.");
      try {
        if (!canvas.getContext("webgl2", { antialias: false, alpha: false, depth: false, powerPreference: "high-performance" })) {
          return disable("WebGL 2 is unavailable on this device.");
        }
        const embedded = document.getElementById("twin-hall-bytes");
        if (!file && !embedded && location.protocol === "file:") {
          return disable("Choose hall.bin from the functional-units folder to open the 3D hall.");
        }
        let stream;
        if (file) {
          stream = file.stream();
        } else if (embedded) {
          // Decode bounded chunks so even a mobile browser can open the offline file.
          const encoded = embedded.textContent;
          const chunks = [];
          for (let i = 0; i < encoded.length; i += 65536) {
            const bytes = atob(encoded.slice(i, i + 65536));
            chunks.push(Uint8Array.from(bytes, byte => byte.charCodeAt(0)));
          }
          stream = new Blob(chunks).stream();
        } else {
          const response = await fetch(base);
          if (!response.ok) throw new Error("The hall recording could not be loaded.");
          stream = response.body;
        }
        const raw = await new Response(stream.pipeThrough(new DecompressionStream("deflate"))).arrayBuffer();
        if (token !== generation) return;
        const packed = new Pack(raw);
        if (!ids.every(id => packed.H.shows?.[id]?.jobs?.length)) throw new Error("This file does not contain the five workcell recordings.");
        const next = new Hall(canvas, packed, sceneData.boxes);
        await next.ready;
        if (token !== generation) return;
        hall = next;
        mobileIndex = hall.H.names.indexOf("mobile");
        pose = new Float32Array(hall.nN * 8);
        ready = false;
        bindUnit();
        refresh();
      } catch (error) {
        if (token !== generation) return;
        console.warn("Workcell recording unavailable", error);
        disable(file ? "Choose a valid hall.bin recording to open the 3D hall." : "The hall recording could not be loaded. Choose a local copy of hall.bin.");
      }
    }

    canvas.addEventListener("webglcontextlost", event => {
      event.preventDefault();
      generation++;
      disable("The browser paused 3D rendering. Waiting for the graphics context.");
    });
    canvas.addEventListener("webglcontextrestored", () => load(chosenFile));
    new ResizeObserver(refresh).observe(canvas);

    function moveOrbit(dx, dy) {
      orbit.yaw -= dx;
      orbit.pitch = clamp(orbit.pitch + dy, 0.14, 1.43);
      refresh();
    }
    canvas.addEventListener("pointerdown", event => {
      if (!ready || view !== "room" || event.button !== 0 || !event.isPrimary) return;
      drag = { id: event.pointerId, x: event.clientX, y: event.clientY };
      canvas.setPointerCapture(event.pointerId);
    });
    canvas.addEventListener("pointermove", event => {
      if (!drag || drag.id !== event.pointerId) return;
      moveOrbit((event.clientX - drag.x) * 0.006, (event.clientY - drag.y) * 0.006);
      drag.x = event.clientX;
      drag.y = event.clientY;
    });
    canvas.addEventListener("lostpointercapture", () => { drag = null; });
    canvas.addEventListener("wheel", event => {
      if (!ready || view !== "room" || event.ctrlKey || event.metaKey) return;
      event.preventDefault();
      orbit.zoom = clamp(orbit.zoom * Math.exp(clamp(event.deltaY, -100, 100) * 0.002), 0.55, 1.5);
      refresh();
    }, { passive: false });
    canvas.addEventListener("keydown", event => {
      if (!ready || view !== "room" || event.altKey || event.ctrlKey || event.metaKey) return;
      const byKey = { ArrowLeft: [-0.12, 0], ArrowRight: [0.12, 0], ArrowUp: [0, 0.08], ArrowDown: [0, -0.08] };
      const turn = byKey[event.key];
      if (turn) moveOrbit(...turn);
      else if (["+", "=", "-"].includes(event.key)) {
        orbit.zoom = clamp(orbit.zoom * (event.key === "-" ? 1.12 : 0.88), 0.55, 1.5);
        refresh();
      } else return;
      event.preventDefault();
    });

    queueMicrotask(() => { if (!generation) load(); });
    return {
      select(id) {
        if (!ids.includes(id) || id === unit) return;
        unit = id; seconds = 0; requestedJob = -1;
        orbit = { yaw: initialYaw, pitch: initialPitch, zoom: 1 };
        if (hall) bindUnit();
        refresh();
      },
      seek(time, job = -1) {
        if (!Number.isFinite(time) || (seconds === time && requestedJob === job)) return;
        seconds = time;
        requestedJob = Number.isInteger(job) ? job : -1;
        refresh();
      },
      setView(next) {
        if (!["follow", "room"].includes(next) || next === view) return;
        view = next;
        drag = null;
        refresh();
      },
      loadFile(file) {
        if (file && !ready) return load(file);
      }
    };
  }

  return Object.freeze({ create });
})();
