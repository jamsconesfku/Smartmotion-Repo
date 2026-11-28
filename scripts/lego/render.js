// Renders pictures of a LEGO model mesh (.bin from scene.write_bin) with three.js
// in headless Chromium.
// Usage: node scripts/lego/render.js <mesh.bin> <out-prefix> [views.json]
// views.json: [{"name":"front","dir":[x,y,z],"w":1200,"h":900,"fov":24,"bg":"#fff"|null,"target":[x,y,z]?,"zoom":1}]
//   dir is where the camera sits, seen from the model, in the kit frame (x right, y back, z up).
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
(async () => {
  const [inp, outp, viewsArg] = process.argv.slice(2);
  const views = viewsArg ? JSON.parse(fs.readFileSync(viewsArg, 'utf8')) : [{ name: 'preview', dir: [1, -1.3, 0.9] }];
  const buf = fs.readFileSync(inp);
  const b64 = buf.toString('base64');
  const br = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist'] });
  const W = Math.max(...views.map(v => v.w || 1200)), H = Math.max(...views.map(v => v.h || 900));
  const p = await br.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
  await p.setContent('<html><body style="margin:0;background:transparent"></body></html>');
  await p.addScriptTag({ path: path.join(__dirname, '..', '..', 'dashboard', 'vendor', 'three.min.js') });
  await p.evaluate(async (b64) => {
    const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer;
    const dv = new DataView(bin);
    const n = dv.getUint32(4, true), sc = dv.getFloat32(8, true);
    const q = new Int16Array(bin, 12, n * 9), c8 = new Uint8Array(bin, 12 + n * 18, n * 3);
    const pos = new Float32Array(n * 9), col = new Float32Array(n * 9);
    for (let i = 0; i < n * 9; i++) pos[i] = q[i] * sc;
    for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) for (let j = 0; j < 3; j++) col[i * 9 + k * 3 + j] = Math.pow(c8[i * 3 + j] / 255, 2.2);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    g.computeVertexNormals();
    const r = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    r.outputEncoding = THREE.sRGBEncoding;
    r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
    document.body.appendChild(r.domElement);
    const scene = new THREE.Scene();
    const group = new THREE.Group(); group.rotation.x = -Math.PI / 2; scene.add(group);
    const mesh = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.42, metalness: 0.0, side: THREE.DoubleSide }));
    mesh.castShadow = true; mesh.receiveShadow = true; group.add(mesh);
    scene.add(new THREE.HemisphereLight(0xffffff, 0x50566e, 0.75));
    const sun = new THREE.DirectionalLight(0xffffff, 0.75); sun.castShadow = true; scene.add(sun); scene.add(sun.target);
    const fill = new THREE.DirectionalLight(0xffffff, 0.25); scene.add(fill);
    const box = new THREE.Box3().setFromObject(group);
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShadowMaterial({ opacity: 0.2 }));
    ground.rotation.x = -Math.PI / 2; ground.position.y = box.min.y - 0.5; ground.receiveShadow = true; scene.add(ground);
    window.shoot = (v) => {
      const W = v.w || 1200, H = v.h || 900, fov = v.fov || 24;
      r.setSize(W, H);
      r.setClearColor(v.bg ? new THREE.Color(v.bg) : 0x000000, v.bg ? 1 : 0);
      const size = box.getSize(new THREE.Vector3()), ctr = box.getCenter(new THREE.Vector3());
      const t = v.target ? new THREE.Vector3(v.target[0], v.target[2], -v.target[1]) : ctr;
      const R = size.length() / 2 / (v.zoom || 1);
      ground.scale.set(R * 8, R * 8, 1); ground.position.x = ctr.x; ground.position.z = ctr.z;
      const d = new THREE.Vector3(v.dir[0], v.dir[2], -v.dir[1]).normalize();
      let cam;
      if (v.ortho) { const a = W / H; cam = new THREE.OrthographicCamera(-R * a, R * a, R, -R, 0.1, R * 20); cam.position.copy(t).addScaledVector(d, R * 6); }
      else { cam = new THREE.PerspectiveCamera(fov, W / H, R * 0.05, R * 40); const dist = R / Math.sin(fov * Math.PI / 360) * (W < H ? H / W : 1) * 1.0; cam.position.copy(t).addScaledVector(d, dist); }
      if (Math.abs(d.y) > 0.99) cam.up.set(0, 0, -1);
      cam.lookAt(t);
      sun.position.copy(t).add(new THREE.Vector3(-R * 1.2, R * 3, R * 1.6)); sun.target.position.copy(t);
      Object.assign(sun.shadow.camera, { left: -R * 1.6, right: R * 1.6, top: R * 1.6, bottom: -R * 1.6, near: 0.5, far: R * 10 });
      sun.shadow.camera.updateProjectionMatrix(); sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0005;
      if (sun.shadow.map) { sun.shadow.map.dispose(); sun.shadow.map = null; }
      fill.position.copy(cam.position);
      r.render(scene, cam);
    };
  }, b64);
  for (const v of views) {
    await p.setViewportSize({ width: v.w || 1200, height: v.h || 900 });
    await p.evaluate(v => window.shoot(v), v);
    await p.locator('canvas').screenshot({ path: `${outp}${v.name}.png`, omitBackground: !v.bg });
  }
  await br.close();
})();
