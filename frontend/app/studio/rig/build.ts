import * as T from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { art } from "./materials";
type V = [number, number, number];
type Parent = T.Object3D;
const half = Math.PI / 2;
export function build(low: boolean) {
  const m = art(low),
    root = new T.Group(),
    fixed = new T.Group(),
    scanner = new T.Group();
  root.add(fixed, scanner);
  const mesh = (
    parent: Parent,
    geo: T.BufferGeometry,
    mat: T.Material,
    x: number,
    y: number,
    z: number,
  ) => {
    const o = new T.Mesh(geo, mat);
    o.position.set(x, y, z);
    o.receiveShadow = true;
    o.castShadow = !mat.transparent;
    parent.add(o);
    return o;
  };
  const box = (
    p: Parent,
    mat: T.Material,
    v: V,
    x: number,
    y: number,
    z: number,
    r = 0,
  ) =>
    mesh(
      p,
      r
        ? new RoundedBoxGeometry(...v, low ? 1 : 2, r)
        : new T.BoxGeometry(...v),
      mat,
      x,
      y,
      z,
    );
  const cylinder = (
    p: Parent,
    mat: T.Material,
    r: number,
    h: number,
    x: number,
    y: number,
    z: number,
  ) => mesh(p, new T.CylinderGeometry(r, r, h, low ? 20 : 36), mat, x, y, z);
  function group(x: number, y: number, z: number, p: Parent = fixed) {
    const g = new T.Group();
    p.add(g);
    g.position.set(x, y, z);
    return g;
  }
  function plane(
    p: Parent,
    mat: T.Material,
    w: number,
    h: number,
    x: number,
    y: number,
    z: number,
  ) {
    const o = mesh(p, new T.PlaneGeometry(w, h), mat, x, y, z);
    o.rotation.x = -half;
    o.castShadow = false;
    return o;
  }
  function shade(
    p: Parent,
    x: number,
    z: number,
    y: number,
    w: number,
    d: number,
  ) {
    const o = plane(p, m.shadow, w, d, x, y + 0.008, z);
    o.receiveShadow = false;
  }
  function stack(
    p: Parent,
    x: number,
    y: number,
    z: number,
    w: number,
    d: number,
    h: number,
    type = 0,
    rot = 0,
  ) {
    const g = group(x, y, z, p);
    g.rotation.y = rot;
    if (h > 0.03) {
      box(g, m.edges, [w, h, d], 0, h / 2, 0, 0.008);
      for (let i = 0; i < (low ? 3 : 8); i++) {
        box(
          g,
          m.paper,
          [w + 0.011, 0.015, d + 0.008],
          0,
          (h * i) / (low ? 3 : 8) + 0.01,
          0,
        ).rotation.y = Math.sin(i * 42) * 0.012;
      }
    }
    plane(g, m.pages[type], w, d, 0, h + 0.012, 0);
  }
  function magnify(
    p: Parent,
    x: number,
    y: number,
    z: number,
    r: number,
    handle = false,
  ) {
    const g = group(x, y, z, p);
    mesh(
      g,
      new T.TorusGeometry(r, 0.03, 10, 42),
      m.lip,
      0,
      0.035,
      0,
    ).rotation.x = half;
    mesh(
      g,
      new T.CylinderGeometry(r + 0.024, r + 0.024, 0.1, 42, 1, true),
      m.bronze,
      0,
      0,
      0,
    );
    cylinder(g, m.lens, r - 0.017, 0.046, 0, 0.016, 0);
    if (handle) {
      box(g, m.gold, [0.22, 0.061, 0.061], r + 0.09, 0, 0, 0.02);
      box(g, m.wood, [0.64, 0.081, 0.093], r + 0.45, 0, 0, 0.02);
      g.rotation.y = -0.25;
    }
  }
  // A continuous rounded casing, end rollers and inset belt.
  const floor = plane(fixed, m.floor, 44, 44, 0, -0.89, 0);
  floor.name = "Limestone";
  shade(fixed, 0, 0, -0.89, 10, 5.9);
  box(fixed, m.silver, [7.45, 0.4, 3.39], 0, -0.24, 0, 0.19);
  box(fixed, m.navy, [7.34, 0.107, 3.24], 0, -0.044, 0, 0.052);
  for (const side of [-1, 1]) {
    const x = 3.53 * side;
    cylinder(fixed, m.silver, 0.211, 3.43, x, -0.213, 0).rotation.x = half;
    cylinder(fixed, m.navy, 0.188, 3.27, x, -0.186, 0).rotation.x = half;
    for (const j of [-1, 1]) {
      const z = 1.28 * j;
      cylinder(fixed, m.lip, 0.159, 0.084, side * 2.96, -0.53, z);
      cylinder(fixed, m.gold, 0.129, 0.49, side * 2.96, -0.64, z);
      cylinder(fixed, m.bronze, 0.22, 0.065, side * 2.96, -0.842, z);
      shade(fixed, side * 2.96, z, -0.885, 0.82, 0.69);
      cylinder(fixed, m.lip, 0.115, 0.023, x, -0.213, j * 1.724).rotation.x =
        half;
      cylinder(fixed, m.bronze, 0.068, 0.027, x, -0.213, j * 1.739).rotation.x =
        half;
    }
    box(fixed, m.lip, [7.08, 0.019, 0.021], 0, -0.1, side * 1.698, 0.008);
    box(fixed, m.silver, [7.11, 0.045, 0.087], 0, -0.027, side * 1.666, 0.02);
  }
  stack(fixed, -2.05, 0.005, 0, 1.74, 2.23, 0.19);
  stack(fixed, 2.09, 0.005, 0.01, 1.66, 2.2, 0.117, 1);
  stack(fixed, 4.77, -0.87, -0.04, 1.85, 2.35, 0.26, 1, 0.07);
  shade(fixed, 4.77, 0, -0.89, 2.7, 3.4);
  for (let i = 0; i < 2; i++)
    stack(
      fixed,
      -5.5 - i * 1.13,
      -0.875 + i * 0.012,
      0,
      1.55,
      2.06,
      0.01,
      0,
      0.04 * i,
    );
  // A curved document feeds up through the optical rail.
  const paper = new T.PlaneGeometry(1.65, 2.65, 2, 42);
  const a = paper.attributes.position;
  for (let i = 0; i < a.count; i++) {
    const u = (1.325 - a.getY(i)) / 2.65;
    a.setXYZ(
      i,
      -0.76 + u * 1.08 + Math.pow(u, 4) * 0.85,
      0.062 + 1.62 * Math.pow(1 - u, 2),
      a.getX(i),
    );
  }
  paper.computeVertexNormals();
  mesh(fixed, paper, m.pages[0], 0, 0, 0);
  for (const side of [-1, 1]) {
    const z = side * 1.76;
    box(fixed, m.bronze, [0.64, 0.12, 0.44], 0.05, -0.4, z, 0.036);
    box(fixed, m.gold, [0.58, 1.29, 0.257], 0.05, 0.19, z, 0.105);
    cylinder(fixed, m.gold, 0.28, 0.255, 0.05, 0.744, z).rotation.x = half;
    for (const [i, r] of [0.19, 0.145, 0.09].entries())
      cylinder(
        fixed,
        [m.bronze, m.lip, m.gold][i],
        r,
        0.04,
        0.05,
        0.744,
        z + side * (0.141 + i * 0.028),
      ).rotation.x = half;
  }
  cylinder(fixed, m.lip, 0.063, 3.47, 0.05, 0.744, 0).rotation.x = half;
  cylinder(fixed, m.beam, 0.04, 3.22, 0.106, 0.737, 0).rotation.x = half;
  const field = plane(scanner, m.plane, 0.13, 2.06, 0, 0, 0);
  field.rotation.z = 0;
  cylinder(scanner, m.beam, 0.013, 1.69, 0, 0.014, 0).rotation.x = half;
  const green = new T.PointLight("#40ffaf", 1.55, 1.83, 1.45);
  green.position.set(0.03, 0.27, 0.03);
  scanner.add(green);
  const optical = group(-0.35, 0, -1.41);
  cylinder(optical, m.bronze, 0.16, 1.07, 0, 0.547, 0);
  cylinder(optical, m.gold, 0.078, 0.52, 0, 1.28, 0);
  cylinder(optical, m.bronze, 0.11, 0.31, 0, 1.55, 0).rotation.z = half;
  box(optical, m.gold, [0.085, 0.09, 0.7], 0, 1.55, 0.34, 0.025);
  magnify(optical, 0, 1.55, 0.73, 0.155);
  magnify(optical, 0, 1.14, 0.76, 0.345);
  box(optical, m.gold, [0.085, 0.09, 0.52], 0, 1.14, 0.23, 0.025);
  // The glazed archive stands behind the belt, with bevelled shelves and book spines.
  const cab = group(0.22, -0.89, -3.98);
  shade(cab, 0, 0, 0, 7.35, 2.85);
  for (const side of [-1, 1]) {
    box(cab, m.glass, [0.046, 2.93, 1.56], side * 2.49, 1.6, 0, 0.018);
    box(cab, m.glass, [4.99, 2.93, 0.035], 0, 1.6, side * 0.763, 0.015);
    box(cab, m.gold, [0.064, 2.94, 0.054], side * 2.42, 1.59, -0.74, 0.015);
    box(cab, m.trim, [5, 0.038, 0.036], 0, 3.06, side * 0.76, 0.014);
    box(cab, m.trim, [0.035, 0.038, 1.52], side * 2.49, 3.06, 0, 0.014);
  }
  box(cab, m.gold, [4.88, 0.081, 0.088], 0, 3.047, -0.72, 0.02);
  box(cab, m.glass, [5, 0.035, 1.53], 0, 3.054, 0, 0.012);
  for (const y of [0.104, 1.52])
    box(cab, m.wood, [4.96, 0.167, 1.52], 0, y, 0, 0.074);
  function volume(x: number, y: number, i: number) {
    const g = group(x, y, 0.084, cab);
    const h = 1.025 + 0.111 * Math.sin(i * 37);
    box(g, m.covers[i % 5], [0.208, h, 0.99], 0, h / 2, 0, 0.028);
    box(g, m.edges, [0.164, 0.025, 0.864], 0, h / 2 + h / 2 - 0.012, 0);
    for (const frac of [0.108, 0.17, 0.81, 0.86])
      box(g, m.lip, [0.187, 0.012, 0.01], 0, h * frac, 0.5);
    const s = mesh(
      g,
      new T.PlaneGeometry(0.53, 0.093),
      m.lettering[i % 4],
      0,
      h * 0.49,
      0.504,
    );
    s.rotation.z = half;
  }
  for (let i = 0; i < 11; i++) volume(-2.2 + 0.218 * i, 1.612, i);
  const leaning = group(0.33, 1.63, 0, cab);
  leaning.rotation.z = -0.28;
  box(leaning, m.navy, [0.19, 1.11, 1.05], 0, 0.55, 0, 0.025);
  box(leaning, m.lip, [0.185, 0.034, 0.022], 0, 0.22, 0.53);
  for (let i = 0; i < 7; i++) volume(2.16 - 0.219 * i, 0.195, i + 5);
  for (let i = 0; i < 3; i++)
    for (let j = 0; j < 2; j++) {
      const g = group(-1.56 + 1.43 * j, 0.32 + i * 0.235, 0, cab);
      g.rotation.y = 0.064 * Math.cos(i + j);
      box(g, m.covers[(j * 3 + i) % 5], [1.32, 0.238, 1], 0, 0, 0, 0.045);
      box(g, m.edges, [1.21, 0.156, 0.89], 0.06, 0, -0.046);
      box(g, m.lip, [0.025, 0.213, 0.01], -0.47, 0, 0.5);
    }
  stack(cab, 1.44, 1.62, 0.03, 1.44, 1.11, 0.31, 0, -0.061);
  box(cab, m.gold, [0.022, 0.016, 1.17], 1.4, 1.969, 0.026);
  // Separate quarantine tray, brass base, translucent walls and hand lens.
  const tray = group(-0.93, -0.889, 3.61);
  shade(tray, 0, 0, 0, 4.28, 3.3);
  box(tray, m.gold, [3.14, 0.204, 2.14], 0, 0.11, 0, 0.09);
  box(tray, m.red, [2.98, 0.083, 1.99], 0, 0.232, 0, 0.039);
  for (const s of [-1, 1]) {
    box(tray, m.silver, [3.06, 0.028, 0.039], 0, 0.785, s * 1.015, 0.012);
    box(tray, m.silver, [0.036, 0.028, 2.03], s * 1.513, 0.785, 0, 0.012);
    box(tray, m.glass, [3.06, 0.58, 0.052], 0, 0.497, s * 1.015, 0.026);
    box(tray, m.glass, [0.049, 0.58, 2.03], s * 1.513, 0.497, 0, 0.024);
    box(tray, m.red, [0.58, 0.14, 0.07], -0.84, 0.744, s * 1.015, 0.028);
    for (const j of [-1, 1])
      cylinder(tray, m.lip, 0.027, 0.528, 1.51 * j, 0.464, s * 1.014);
  }
  stack(tray, -0.04, 0.274, 0, 2.19, 1.66, 0.048, 2, -0.114);
  magnify(tray, 0.02, 0.386, 0.03, 0.41, true);
  for (const i of [0, 1]) {
    const g = group(1.95 + i * 0.126, -0.878, 3.97 - i * 1.04);
    box(g, m.trim, [1.83, 0.039, 0.951], 0, 0.024, 0, 0.017);
    const panel = box(g, m.badges[i], [1.839, 0.066, 0.96], 0, 0.06, 0, 0.03);
    panel.castShadow = false;
    shade(g, 0, 0, 0, 2.7, 1.3);
  }
  magnify(fixed, 3.37, -0.832, 2.58, 0.31);
  magnify(fixed, 3.48, -0.832, 3.34, 0.187);
  magnify(fixed, -4.34, -0.832, -1.96, 0.36);
  cylinder(fixed, m.glass, 0.202, 0.32, -3.8, -0.72, -2.54);
  // Batch static parts per material to avoid individual draws for brasswork and books.
  fixed.updateMatrixWorld(true);
  const batches = new Map<T.Material, T.BufferGeometry[]>();
  fixed.traverse((o) => {
    if (
      !(o instanceof T.Mesh) ||
      o.name ||
      o.material.transparent ||
      o.material === m.pages[0]
    )
      return;
    const g = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone();
    g.applyMatrix4(o.matrixWorld);
    const items = batches.get(o.material) || [];
    items.push(g);
    batches.set(o.material, items);
    o.visible = false;
    o.geometry.dispose();
  });
  for (const [mat, items] of batches) {
    const geo = mergeGeometries(items);
    if (geo) {
      mesh(root, geo, mat, 0, 0, 0);
      items.forEach((g) => g.dispose());
    }
  }
  return { root, scanner, green };
}
