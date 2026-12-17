import * as T from "three";

function paint(
  w: number,
  h: number,
  draw: (c: CanvasRenderingContext2D) => void,
  scale = 1,
) {
  const el = document.createElement("canvas");
  el.width = w * scale;
  el.height = h * scale;
  const c = el.getContext("2d");
  if (!c) throw Error("Texture unavailable");
  c.scale(scale, scale);
  draw(c);
  const map = new T.CanvasTexture(el);
  map.colorSpace = T.SRGBColorSpace;
  map.anisotropy = 4;
  return map;
}
export function studioLight(low: boolean) {
  const map = paint(
    1024,
    512,
    (c) => {
      const g = c.createLinearGradient(0, 0, 0, 512);
      [
        "#fffdf6",
        "#f2eee5",
        "#d0c4ae",
        "#423d34",
        "#b49d7a",
        "#eee4cc",
      ].forEach((s, i) => g.addColorStop(i / 5, s));
      c.fillStyle = g;
      c.fillRect(0, 0, 1024, 512);
      for (const [x, y, w, h] of [
        [10, 10, 295, 225],
        [490, 18, 140, 198],
        [670, 60, 90, 180],
        [829, 145, 142, 108],
        [0, 293, 1024, 17],
      ]) {
        c.fillStyle = "#fff";
        c.fillRect(x, y, w, h);
      }
      for (const x of [48, 166, 483, 790, 892]) {
        c.fillStyle = "#302417";
        c.fillRect(x, 92, 16, 248);
      }
    },
    low ? 0.5 : 1,
  );
  map.mapping = T.EquirectangularReflectionMapping;
  return map;
}
export function art(low: boolean) {
  let seed = 1285;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const sheet = (tone: string, heading: string) =>
    paint(
      512,
      680,
      (c) => {
        c.fillStyle = "#fffdf4";
        c.fillRect(0, 0, 512, 680);
        c.fillStyle = tone;
        c.strokeStyle = tone;
        c.lineWidth = 2;
        function seal(x: number, y: number) {
          c.beginPath();
          for (const r of [32, 27, 19]) {
            c.moveTo(x + r, y);
            c.arc(x, y, r, 0, Math.PI * 2);
          }
          for (let i = 0; i < 24; i++) {
            let a = (i * Math.PI) / 12;
            c.moveTo(x + 23 * Math.cos(a), y + 23 * Math.sin(a));
            c.lineTo(x + 28 * Math.cos(a), y + 28 * Math.sin(a));
          }
          c.stroke();
          c.font = "bold 36px Georgia";
          c.textAlign = "center";
          c.fillText("V", x, y + 12);
        }
        seal(256, 70);
        c.font = "bold 17px Georgia";
        c.textAlign = "center";
        c.fillText(heading, 256, 137);
        c.fillStyle = tone;
        c.beginPath();
        c.moveTo(408, 0);
        c.lineTo(449, 0);
        c.lineTo(449, 84);
        c.lineTo(428, 70);
        c.lineTo(408, 84);
        c.fill();
        c.strokeStyle = "#786f61";
        c.lineWidth = 1;
        c.strokeRect(48, 158, 412, 1);
        for (let i = 0; i < 24; i++) {
          const y = 188 + i * 14;
          let x = 54;
          c.fillStyle = i % 8 === 0 ? "#3c382f" : "#403e36";
          for (let j = 0; j < 12; j++) {
            const w = rand() * 43 + 7;
            if (x + w > (i % 8 === 6 ? 320 : 460) || i % 8 === 7) break;
            c.fillRect(x, y, w, 4);
            x += w + 4;
          }
        }
        if (tone === "#873425") {
          c.lineWidth = 3;
          c.strokeStyle = tone;
          c.strokeRect(86, 329, 255, 21);
        }
        c.fillStyle = "#3b352c";
        c.textAlign = "left";
        c.font = "italic 27px cursive";
        c.fillText("V. Archives", 58, 581);
        c.fillRect(48, 590, 171, 1);
        c.font = "11px monospace";
        c.fillText("VERITY    /    RESEARCH COPY", 50, 612);
        seal(400, 574);
      },
      low ? 0.5 : 1,
    );
  const metal = paint(128, 256, (c) => {
    for (let i = 0; i < 256; i++) {
      const v = 215 + rand() * 40;
      c.fillStyle = "rgb(" + v + "," + v + "," + v + ")";
      c.fillRect(0, i, 128, 1);
    }
  });
  const floor = paint(
    1024,
    1024,
    (c) => {
      c.fillStyle = "#f8ebd1";
      c.fillRect(0, 0, 1024, 1024);
      for (let n = 0; n < (low ? 7200 : 48000); n++) {
        c.fillStyle = rand() > 0.48 ? "#7660330a" : "#ffffff40";
        c.fillRect(rand() * 1024, rand() * 1024, rand() * 3, 1);
      }
      c.filter = "blur(28px)";
      c.fillStyle = "#78623a25";
      for (const y of [5, 103, 498, 715, 845]) {
        c.save();
        c.translate(520, y);
        c.rotate(-0.16);
        c.fillRect(-700, -14, 1400, 55);
        c.restore();
      }
    },
    low ? 0.5 : 1,
  );
  const shadow = paint(128, 128, (c) => {
    const g = c.createRadialGradient(64, 64, 0, 64, 64, 64);
    g.addColorStop(0, "#30210de8");
    g.addColorStop(0.65, "#34210f8a");
    g.addColorStop(1, "#35271800");
    c.fillStyle = g;
    c.fillRect(0, 0, 128, 128);
  });
  const standard = (
    color: string,
    metalness = 0,
    roughness = 0.55,
    map?: T.Texture,
  ) =>
    new T.MeshStandardMaterial({
      color,
      metalness,
      roughness,
      ...(map ? { map } : {}),
    });
  const badge = (kind: number) =>
    paint(380, 212, (c) => {
      c.fillStyle = "#8baea7";
      c.fillRect(0, 0, 380, 212);
      c.fillStyle = c.strokeStyle = "white";
      c.lineWidth = 5;
      c.lineCap = "round";
      if (kind) {
        for (let n = 0; n < 7; n++) {
          c.beginPath();
          c.arc(90, 100, 56 - n * 8, 0.32, Math.PI * (1.6 + n * 0.04));
          c.stroke();
        }
      } else {
        c.beginPath();
        c.moveTo(90, 42);
        c.lineTo(140, 68);
        c.quadraticCurveTo(140, 128, 90, 164);
        c.quadraticCurveTo(40, 128, 40, 68);
        c.closePath();
        c.moveTo(65, 95);
        c.lineTo(82, 115);
        c.lineTo(116, 78);
        c.stroke();
      }
      for (let j = 0; j < 6; j++)
        c.fillRect(187, 55 + j * 18, j % 3 === 1 ? 107 : 143, 4);
    });
  const titles = [
    "IGNOU · JAN 2025",
    "IGNOU · JUL 2025",
    "IGNOU · JAN 2026",
    "UGC REGULATIONS",
  ];
  return {
    floor: standard("#fff", 0, 0.95, floor),
    navy: standard("#172b3c", 0.22, 0.36),
    leather: standard("#0c1c23", 0.2, 0.38),
    gold: standard("#d5b16e", 0.9, 0.22, metal),
    bronze: standard("#a67c37", 0.78, 0.32),
    lip: standard("#ebc88c", 0.88, 0.22),
    silver: standard("#c9c9bd", 0.8, 0.29, metal),
    wood: standard("#593622", 0.04, 0.49),
    red: standard("#821e21", 0.16, 0.44),
    paper: standard("#fff9e9", 0.01, 0.9),
    edges: standard("#d7cfbb"),
    pages: [
      sheet("#524935", "Document archive"),
      sheet("#317358", "Source record"),
      sheet("#873425", "Inspection copy"),
    ].map((map) => {
      const mat = standard("#fff", 0, 0.77, map);
      mat.side = T.DoubleSide;
      return mat;
    }),
    glass: new T.MeshPhysicalMaterial({
      color: "#deeee8",
      ior: 1.48,
      transmission: 0.72,
      transparent: true,
      opacity: 0.24,
      roughness: 0.1,
      thickness: 0.09,
      depthWrite: false,
      side: T.DoubleSide,
    }),
    trim: standard("#86a79c", 0.56, 0.2),
    lens: new T.MeshPhysicalMaterial({
      color: "#b2e7d6",
      ior: 1.5,
      transmission: 0.65,
      transparent: true,
      opacity: 0.5,
      roughness: 0.08,
      thickness: 0.14,
      depthWrite: false,
    }),
    beam: new T.MeshPhysicalMaterial({
      color: "#0e4d3a",
      emissive: "#47dda4",
      emissiveIntensity: 2.25,
      transmission: 0.28,
      transparent: true,
      opacity: 0.88,
      side: T.DoubleSide,
      depthWrite: false,
    }),
    plane: new T.MeshBasicMaterial({
      color: "#7cf4ba",
      transparent: true,
      opacity: 0.29,
      side: T.DoubleSide,
      depthWrite: false,
    }),
    badges: [0, 1].map(
      (k) =>
        new T.MeshPhysicalMaterial({
          map: badge(k),
          transmission: 0.13,
          roughness: 0.22,
          opacity: 0.73,
          transparent: true,
          ior: 1.47,
          thickness: 0.07,
        }),
    ),
    shadow: new T.MeshBasicMaterial({
      map: shadow,
      transparent: true,
      depthWrite: false,
      opacity: 0.76,
    }),
    covers: ["#584033", "#172434", "#364041", "#886345", "#9d8466"].map((col) =>
      standard(col, 0.04, 0.5),
    ),
    lettering: titles.map((title) =>
      standard(
        "#fff",
        0,
        0.64,
        paint(384, 68, (c) => {
          c.fillStyle = "#362d24";
          c.fillRect(0, 0, 384, 68);
          c.fillStyle = "#e7c682";
          c.textAlign = "center";
          c.font = "bold 26px Georgia";
          c.fillText(title, 192, 44);
        }),
      ),
    ),
  };
}
