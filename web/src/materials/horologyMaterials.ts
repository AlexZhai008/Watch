import * as THREE from 'three';

export type HorologyMaterialKey =
  | 'black_polished_steel'
  | 'brushed_rhodium'
  | 'pink_gold_5n'
  | 'pink_gold_5n_polished'
  | 'case_caseback_engraved'
  | 'gold_22k_rotor'
  | 'satin_brass'
  | 'synthetic_ruby'
  | 'cap_jewel'
  | 'blued_steel'
  | 'hairspring_alloy'
  | 'escapement_steel'
  | 'cotes_de_geneve'
  | 'perlage'
  | 'silver_opaline_dial'
  | 'sapphire_crystal'
  | 'leather' | 'thread' | 'enamel' | 'ink' | 'letters' | 'inlay' | 'mass' | 'screw'
  | 'xray_metal'
  | 'xray_ruby';

export interface HorologyMaterialSet {
  materials: Record<HorologyMaterialKey, THREE.MeshPhysicalMaterial>;
  textures: THREE.Texture[];
  dispose: () => void;
}

/**
 * Helper to draw curved text cleanly along a circular arc on a 2D Canvas.
 */
function drawArcText(
  ctx: CanvasRenderingContext2D,
  text: string,
  cx: number,
  cy: number,
  radius: number,
  centerAngleRad: number,
  charSpacingRad: number,
  bottomUp = false,
): void {
  const chars = [...text];
  const totalSpan = charSpacingRad * Math.max(0, chars.length - 1);
  for (let i = 0; i < chars.length; i++) {
    const offset = -totalSpan / 2 + i * charSpacingRad;
    const angle = bottomUp ? centerAngleRad - offset : centerAngleRad + offset;
    ctx.save();
    ctx.translate(cx + radius * Math.cos(angle), cy + radius * Math.sin(angle));
    ctx.rotate(bottomUp ? angle - Math.PI / 2 : angle + Math.PI / 2);
    ctx.fillText(chars[i], 0, 0);
    ctx.restore();
  }
}

/**
 * Fine directional satin-brushed CanvasTexture (for roughness + bump).
 */
function createLinearBrushTexture(size = 512, contrast = 0.35): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');

  if (ctx) {
    ctx.fillStyle = '#808080';
    ctx.fillRect(0, 0, size, size);

    let seed = 1337;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };

    for (let y = 0; y < size; y++) {
      const base = 128 + (rand() - 0.5) * 255 * contrast;
      const clamped = Math.max(0, Math.min(255, Math.round(base)));
      ctx.fillStyle = `rgb(${clamped},${clamped},${clamped})`;
      ctx.fillRect(0, y, size, 1);
    }

    for (let i = 0; i < 650; i++) {
      const y = Math.floor(rand() * size);
      const x = Math.floor(rand() * size);
      const w = Math.floor(size * (0.2 + rand() * 0.6));
      const v = Math.round(128 + (rand() - 0.5) * 140 * contrast);
      ctx.fillStyle = `rgba(${v},${v},${v},0.35)`;
      ctx.fillRect(x, y, w, 1);
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(3, 3);
  tex.anisotropy = 8;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Concentric circular-grained (lathe-turned) CanvasTexture for wheels & rims.
 */
function createRadialBrushTexture(size = 512, contrast = 0.38): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');

  if (ctx) {
    const cx = size / 2;
    const cy = size / 2;
    ctx.fillStyle = '#808080';
    ctx.fillRect(0, 0, size, size);

    let seed = 4242;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };

    for (let r = 2; r < size * 0.72; r += 1) {
      const v = Math.max(0, Math.min(255, Math.round(128 + (rand() - 0.5) * 240 * contrast)));
      ctx.strokeStyle = `rgb(${v},${v},${v})`;
      ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.stroke();
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.anisotropy = 8;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Satin Calibre 2160 Côtes de Genève + Engraved Bridge Inscriptions (1024x1024),
 * planar-mapped 1:1 onto the Ø31.0 mm movement caseback view (matching 03_2160_caseback.png).
 */
function createCotesDeGeneveBridgeTextures(size = 1024): {
  colorMap: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
} {
  const bumpCanvas = document.createElement('canvas');
  bumpCanvas.width = size;
  bumpCanvas.height = size;
  const bctx = bumpCanvas.getContext('2d');

  const colorCanvas = document.createElement('canvas');
  colorCanvas.width = size;
  colorCanvas.height = size;
  const cctx = colorCanvas.getContext('2d');

  if (bctx && cctx) {
    // The three bridges share one millimetre-aligned tool path. A light
    // circular brush pass ends at each overlap, without modelling corrugations.
    const pitch = size * 1.74 / 31;
    const bumpImg = bctx.createImageData(size, size);
    const colImg = cctx.createImageData(size, size);
    const bd = bumpImg.data;
    const cd = colImg.data;
    let seed = 2160;
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        const u = x / pitch;
        const v = y / pitch;
        const pass = u - Math.floor(u);
        const arc = v + Math.sqrt(1.22 - (pass - 0.5) ** 2);
        seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
        const grain = Math.sin(arc * 146) * 0.55 + Math.sin(arc * 87) * 0.2 +
          (seed / 4294967296 - 0.5) * 0.5;
        const edge = Math.exp(-pass * 17);
        const cVal = 158 + 12 * grain - 11 * edge + 57 * pass;
        const idx = (y * size + x) * 4;
        // Three samples red for microscopic height, green for roughness.
        bd[idx] = 128 + 14 * grain;
        bd[idx + 1] = 147 + 61 * pass + 14 * grain + 17 * edge;
        bd[idx + 2] = 128;
        bd[idx + 3] = 255;

        cd[idx] = cVal;
        cd[idx + 1] = Math.min(255, cVal + 2);
        cd[idx + 2] = Math.min(255, cVal + 6);
        cd[idx + 3] = 255;
      }
    }

    bctx.putImageData(bumpImg, 0, 0);
    cctx.putImageData(colImg, 0, 0);

    // Subtle recessed Calibre 2160 bridge engravings (matching 03_2160_caseback.png)
    const cx = size / 2;
    const cy = size / 2;
    const pxPerMm = size / 31.0;

    const stampEngraving = (
      ctx: CanvasRenderingContext2D,
      fill: string,
      stroke: string,
    ) => {
      ctx.fillStyle = fill;
      ctx.strokeStyle = stroke;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';

      // Barrel bridge top-left inscriptions
      ctx.font = '600 18px Inter, Arial, sans-serif';
      drawArcText(ctx, 'THIRTY (30) JEWELS', cx, cy, 10.6 * pxPerMm, -Math.PI * 0.34, 0.042);
      ctx.font = '600 16px Inter, Arial, sans-serif';
      drawArcText(ctx, 'ADJUSTED FIVE (5) POSITIONS', cx, cy, 9.5 * pxPerMm, -Math.PI * 0.66, 0.031);

      // Barrel signature inside the upper inscription band
      ctx.font = '600 18px Georgia, serif';
      drawArcText(ctx, 'VACHERON  ✠  CONSTANTIN', cx, cy, 8.42 * pxPerMm, -Math.PI * 0.49, 0.047);

      // Calibre stamp & subtle Geneva Seal shield on right-lower train bridge
      ctx.save();
      ctx.translate(cx - 7.65 * pxPerMm, cy + 7.95 * pxPerMm);
      ctx.rotate(-0.35);
      ctx.font = '600 18px Inter, Arial, sans-serif';
      ctx.fillText('2160', 0, 0);
      ctx.lineWidth = 2.0;
      ctx.beginPath();
      ctx.moveTo(-14, -38);
      ctx.lineTo(14, -38);
      ctx.quadraticCurveTo(15, -13, 0, -9);
      ctx.quadraticCurveTo(-15, -13, -14, -38);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, -38);
      ctx.lineTo(0, -10);
      ctx.stroke();
      ctx.font = '700 14px Georgia, serif';
      // Split shield with a key and a stylised half-eagle.
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(6, -31, 3, 0, Math.PI * 2);
      ctx.moveTo(6, -28); ctx.lineTo(6, -17); ctx.lineTo(9, -17);
      ctx.moveTo(6, -21); ctx.lineTo(10, -21);
      ctx.moveTo(-2, -17); ctx.lineTo(-5, -31); ctx.lineTo(-2, -33);
      for (let i = 0; i < 3; i++) {
        ctx.moveTo(-4, -24 + i * 3); ctx.lineTo(-11, -32 + i * 4);
      }
      ctx.stroke();
      ctx.restore();
    };

    stampEngraving(cctx, 'rgba(107, 69, 22, 0.98)', 'rgba(115, 66, 20, 0.85)');
    stampEngraving(bctx, 'rgb(30, 30, 30)', 'rgb(35, 35, 35)');
  }

  const colorMap = new THREE.CanvasTexture(colorCanvas);
  colorMap.colorSpace = THREE.SRGBColorSpace;
  colorMap.anisotropy = 16;
  colorMap.needsUpdate = true;

  const bumpMap = new THREE.CanvasTexture(bumpCanvas);
  bumpMap.anisotropy = 16;
  bumpMap.needsUpdate = true;

  return { colorMap, bumpMap };
}

/**
 * High-resolution Perlage (overlapping circular-graining rosettes) CanvasTexture
 * for the Calibre 2160 mainplate.
 */
function createPerlageTexture(size = 1024): THREE.CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');

  if (ctx) {
    ctx.fillStyle = '#848484';
    ctx.fillRect(0, 0, size, size);

    const stepX = 64;
    const stepY = 54;
    const radius = 38;

    for (let row = -1; row <= Math.ceil(size / stepY) + 1; row++) {
      const offsetX = row % 2 === 0 ? 0 : stepX * 0.5;
      for (let col = -1; col <= Math.ceil(size / stepX) + 1; col++) {
        const cx = col * stepX + offsetX;
        const cy = row * stepY;

        const grad = ctx.createRadialGradient(cx, cy, 2, cx, cy, radius);
        grad.addColorStop(0, 'rgba(155,155,155,0.45)');
        grad.addColorStop(0.55, 'rgba(115,115,115,0.35)');
        grad.addColorStop(1, 'rgba(165,165,165,0.25)');
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(cx, cy, radius, 0, Math.PI * 2);
        ctx.fill();

        for (let r = 4; r <= radius; r += 3.2) {
          const lum = r % 6.4 < 3.2 ? 178 : 96;
          ctx.strokeStyle = `rgba(${lum},${lum},${lum},0.48)`;
          ctx.lineWidth = 1.1;
          ctx.beginPath();
          ctx.arc(cx, cy, r, 0, Math.PI * 2);
          ctx.stroke();
        }
      }
    }
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2.2, 2.2);
  tex.anisotropy = 8;
  tex.needsUpdate = true;
  return tex;
}

/**
 * 22K Gold Peripheral Rotor Chevron Guilloché + Engraved Center Nameplate (1024x1024),
 * planar-mapped 1:1 onto Ø30.80 mm (matching 03_2160_caseback.png).
 */
function createRotorGuillocheTextures(size = 1024): {
  colorMap: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
} {
  const colorCanvas = document.createElement('canvas');
  colorCanvas.width = size;
  colorCanvas.height = size;
  const cctx = colorCanvas.getContext('2d');

  const bumpCanvas = document.createElement('canvas');
  bumpCanvas.width = size;
  bumpCanvas.height = size;
  const bctx = bumpCanvas.getContext('2d');

  if (cctx && bctx) {
    const cx = size / 2;
    const cy = size / 2;
    const pxPerMm = size / 30.8;

    cctx.fillStyle = '#e7ae69';
    cctx.fillRect(0, 0, size, size);
    bctx.fillStyle = '#808080';
    bctx.fillRect(0, 0, size, size);

    // Two chased diamond rows sit between the raised rails on each wing.
    for (const side of [-1, 1]) {
      for (let i = 0; i < 17; i++) {
        const angle = Math.PI / 6 + side * (40 + i * 2.15) * Math.PI / 180;
        for (const ctx of [cctx, bctx]) {
          ctx.save();
          ctx.translate(cx, cy);
          ctx.rotate(angle);
          ctx.scale(pxPerMm, pxPerMm);
          for (const r of [14.36, 14.82]) {
            for (let k = 0; k < 4; k++) {
              const t = k * Math.PI / 2;
              ctx.fillStyle = (ctx === bctx
                ? ['#565656', '#a6a6a6', '#d8d8d8', '#808080']
                : ['#b77b49', '#ffdb93', '#e6aa60', '#8b552c'])[k];
              ctx.beginPath();
              ctx.moveTo(r, 0);
              ctx.lineTo(r + .23*Math.cos(t), .28*Math.sin(t));
              ctx.lineTo(r - .23*Math.sin(t), .28*Math.cos(t));
              ctx.fill();
            }
          }
          ctx.restore();
        }
      }
    }

    // CAD angle 210° maps to 30° on the mirrored rear canvas.
    // The rotating tablet and wings use the same local coordinates.
    const stampRotorText = (ctx: CanvasRenderingContext2D, fill: string) => {
      ctx.fillStyle = fill;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.font = `600 ${0.72 * pxPerMm}px Georgia, serif`;
      drawArcText(ctx, 'VACHERON  ✠  CONSTANTIN', cx, cy,
        14.58 * pxPerMm, Math.PI / 6, 0.046, true);
    };

    stampRotorText(cctx, 'rgba(92, 62, 18, 0.85)');
    stampRotorText(bctx, 'rgb(25, 25, 25)');
  }

  const colorMap = new THREE.CanvasTexture(colorCanvas);
  colorMap.colorSpace = THREE.SRGBColorSpace;
  colorMap.anisotropy = 16;
  colorMap.needsUpdate = true;

  const bumpMap = new THREE.CanvasTexture(bumpCanvas);
  bumpMap.anisotropy = 16;
  bumpMap.needsUpdate = true;

  return { colorMap, bumpMap };
}

/**
 * 2048x2048 18K 5N Pink Gold Caseback Ring Engraving (matching 03_2160_caseback.png):
 * VACHERON · CONSTANTIN · Au750 · 1387360 · SWISS MADE · 6000T + Maltese Cross hallmark.
 */
function createCasebackEngravingTextures(size = 2048): {
  colorMap: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
} {
  const colorCanvas = document.createElement('canvas');
  colorCanvas.width = size;
  colorCanvas.height = size;
  const cctx = colorCanvas.getContext('2d');

  const bumpCanvas = document.createElement('canvas');
  bumpCanvas.width = size;
  bumpCanvas.height = size;
  const bctx = bumpCanvas.getContext('2d');

  if (cctx && bctx) {
    const cx = size / 2;
    const cy = size / 2;
    const pxPerMm = size / 40.6;
    const rText = 18.2 * pxPerMm;

    cctx.fillStyle = '#efb28b';
    cctx.fillRect(0, 0, size, size);
    bctx.fillStyle = '#888888';
    bctx.fillRect(0, 0, size, size);

    const stampCaseback = (ctx: CanvasRenderingContext2D, fill: string) => {
      ctx.fillStyle = fill;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.font = '600 45px Inter, Arial, sans-serif';

      // Notches are at 30° + n × 60°. Center the legends between them.
      const sector = Math.PI / 3;
      drawArcText(ctx, 'VACHERON', cx, cy, rText, -2 * sector, 0.040);
      drawArcText(ctx, 'CONSTANTIN', cx, cy, rText, -sector, 0.038);
      drawArcText(ctx, 'Au750   ◊', cx, cy, rText, 0, 0.04);
      drawArcText(ctx, '1387360', cx, cy, rText, sector, 0.034, true);
      drawArcText(ctx, 'SWISS MADE', cx, cy, rText, 2 * sector, 0.034, true);
      drawArcText(ctx, '6000T   ✠', cx, cy, rText, -Math.PI, 0.044);
    };

    stampCaseback(cctx, 'rgba(98, 56, 30, 0.82)');
    stampCaseback(bctx, 'rgb(20, 20, 20)');
  }

  const colorMap = new THREE.CanvasTexture(colorCanvas);
  colorMap.colorSpace = THREE.SRGBColorSpace;
  colorMap.anisotropy = 16;
  colorMap.needsUpdate = true;

  const bumpMap = new THREE.CanvasTexture(bumpCanvas);
  bumpMap.anisotropy = 16;
  bumpMap.needsUpdate = true;

  return { colorMap, bumpMap };
}

/**
 * Ultra-crisp 2048x2048 Vacheron Constantin Traditionnelle Ref. 6000T Silvered Opaline Dial
 * matching 01_6000t_front.png & 02_6000t_tourbillon_macro.png:
 * - Matte silvered opaline micro-grain
 * - Authentic slate-silver tinted outer chemin-de-fer railway minute track
 * - Crisp 60-second inner railway ring directly framing the Ø12.00 mm tourbillon opening
 * - Deep charcoal-black VACHERON CONSTANTIN / GENEVE typography + SWISS MADE
 */
function createSilverOpalineDialTexture(dialDiameterMm = 35.2): {
  colorMap: THREE.CanvasTexture;
  roughnessMap: THREE.CanvasTexture;
} {
  const size = 2048;
  const cx = size / 2;
  const cy = size / 2;
  const pxPerMm = size / dialDiameterMm;

  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');

  const roughCanvas = document.createElement('canvas');
  roughCanvas.width = 512;
  roughCanvas.height = 512;
  const rctx = roughCanvas.getContext('2d');

  if (ctx) {
    // 1. Bright refined silvered opaline base (matching 01_6000t_front.png)
    const baseGrad = ctx.createRadialGradient(cx, cy, 40, cx, cy, size * 0.52);
    baseGrad.addColorStop(0, '#f2f1ed');
    baseGrad.addColorStop(0.68, '#eae8e3');
    baseGrad.addColorStop(1, '#dedcd6');
    ctx.fillStyle = baseGrad;
    ctx.fillRect(0, 0, size, size);

    // Subtle matte frosted opaline grain
    let seed = 9001;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };
    ctx.fillStyle = 'rgba(255,255,255,0.22)';
    for (let i = 0; i < 14000; i++) {
      ctx.fillRect(rand() * size, rand() * size, 1.6, 1.6);
    }
    ctx.fillStyle = 'rgba(130,128,122,0.11)';
    for (let i = 0; i < 10000; i++) {
      ctx.fillRect(rand() * size, rand() * size, 1.6, 1.6);
    }

    // 2. Authentic Traditionnelle Outer Railway Minute Track with slate-silver tinted band
    const rOuterRail = 16.92 * pxPerMm;
    const rInnerRail = 16.06 * pxPerMm;
    const rTrackMid = (rOuterRail + rInnerRail) * 0.5;
    const inkColor = '#090a0c';

    // Slate-silver annular fill between outer & inner rails (signature Ref. 6000T detail!)
    ctx.strokeStyle = '#cfd1d6';
    ctx.lineWidth = rOuterRail - rInnerRail;
    ctx.beginPath();
    ctx.arc(cx, cy, rTrackMid, 0, Math.PI * 2);
    ctx.stroke();

    // Crisp double concentric dark rails
    ctx.strokeStyle = inkColor;
    ctx.lineWidth = 5.8;
    ctx.beginPath();
    ctx.arc(cx, cy, rOuterRail, 0, Math.PI * 2);
    ctx.stroke();

    ctx.lineWidth = 5.2;
    ctx.beginPath();
    ctx.arc(cx, cy, rInnerRail, 0, Math.PI * 2);
    ctx.stroke();

    // 60 crisp radial railway minute ticks
    for (let i = 0; i < 60; i++) {
      const angle = (i / 60) * Math.PI * 2 - Math.PI / 2;
      const isFive = i % 5 === 0;
      ctx.strokeStyle = inkColor;
      ctx.lineWidth = isFive ? 6.5 : 4.8;
      ctx.beginPath();
      ctx.moveTo(cx + rInnerRail * Math.cos(angle), cy + rInnerRail * Math.sin(angle));
      ctx.lineTo(cx + rOuterRail * Math.cos(angle), cy + rOuterRail * Math.sin(angle));
      ctx.stroke();
    }

    // 3. Crisp Inner 60-Second Railway Track framing the Ø12.00 mm Tourbillon Aperture
    const tourbCy = cy + 7.8 * pxPerMm; // CAD Y = -7.800 mm -> canvas +7.8 mm below center
    // The applied ring covers the recessed plate up to R6.525.
    const rTourbIn = 6.56 * pxPerMm;
    const rTourbOut = 6.99 * pxPerMm;
    const rTourbMid = (rTourbIn + rTourbOut) * 0.5;

    ctx.strokeStyle = '#d3d5da';
    ctx.lineWidth = rTourbOut - rTourbIn;
    ctx.beginPath();
    ctx.arc(cx, tourbCy, rTourbMid, 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = inkColor;
    ctx.lineWidth = 4.2;
    ctx.beginPath();
    ctx.arc(cx, tourbCy, rTourbOut, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(cx, tourbCy, rTourbIn, 0, Math.PI * 2);
    ctx.stroke();

    for (let i = 0; i < 60; i++) {
      const angle = (i / 60) * Math.PI * 2 - Math.PI / 2;
      const isMajor = i % 5 === 0;
      ctx.strokeStyle = inkColor;
      ctx.lineWidth = isMajor ? 5.0 : 3.6;
      ctx.beginPath();
      ctx.moveTo(cx + rTourbIn * Math.cos(angle), tourbCy + rTourbIn * Math.sin(angle));
      ctx.lineTo(cx + rTourbOut * Math.cos(angle), tourbCy + rTourbOut * Math.sin(angle));
      ctx.stroke();
    }

    // 4. Deep charcoal-black VACHERON CONSTANTIN / GENEVE signature at 12 o'clock
    ctx.fillStyle = '#030406';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    const drawTrackedText = (text: string, x: number, y: number, trackingPx: number, font: string) => {
      ctx.font = font;
      const chars = [...text];
      const widths = chars.map((ch) => ctx.measureText(ch).width);
      const totalW = widths.reduce((a, b) => a + b, 0) + trackingPx * Math.max(0, chars.length - 1);
      let cursor = x - totalW / 2;
      for (let i = 0; i < chars.length; i++) {
        ctx.fillText(chars[i], cursor + widths[i] / 2, y);
        cursor += widths[i] + trackingPx;
      }
    };

    drawTrackedText(
      'VACHERON CONSTANTIN',
      cx,
      cy - 7.8 * pxPerMm,
      5.2,
      '700 49px Arial, sans-serif',
    );
    drawTrackedText(
      'GENEVE',
      cx,
      cy - 6.35 * pxPerMm,
      8.5,
      '700 37px Arial, sans-serif',
    );

    // 5. SWISS MADE in outer bottom margin below 6 o'clock railway rail
    drawTrackedText(
      'SWISS  MADE',
      cx,
      cy + 17.28 * pxPerMm,
      2.6,
      '600 20px Inter, Arial, sans-serif',
    );
  }

  if (rctx) {
    rctx.fillStyle = '#a8a8a8';
    rctx.fillRect(0, 0, 512, 512);
    let seed = 777;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };
    for (let i = 0; i < 12000; i++) {
      const v = Math.round(145 + (rand() - 0.5) * 45);
      rctx.fillStyle = `rgb(${v},${v},${v})`;
      rctx.fillRect(rand() * 512, rand() * 512, 2, 2);
    }
  }

  const colorMap = new THREE.CanvasTexture(canvas);
  colorMap.colorSpace = THREE.SRGBColorSpace;
  colorMap.anisotropy = 16;
  colorMap.needsUpdate = true;

  const roughnessMap = new THREE.CanvasTexture(roughCanvas);
  roughnessMap.wrapS = THREE.RepeatWrapping;
  roughnessMap.wrapT = THREE.RepeatWrapping;
  roughnessMap.repeat.set(3, 3);
  roughnessMap.needsUpdate = true;

  return { colorMap, roughnessMap };
}

/**
 * Create the complete Phase 1 + Phase 2 + Phase 3 Haute Horlogerie PBR material library.
 */
export function createHorologyMaterialSet(): HorologyMaterialSet {
  const linearBrush = createLinearBrushTexture(512, 0.34);
  const radialBrush = createRadialBrushTexture(512, 0.36);
  const cotesMaps = createCotesDeGeneveBridgeTextures(1024);
  const perlageTex = createPerlageTexture(1024);
  const rotorMaps = createRotorGuillocheTextures(2048);
  const casebackMaps = createCasebackEngravingTextures(2048);
  const dialTextures = createSilverOpalineDialTexture(35.2);

  // 1. Black-Polished Steel (Poli Noir) — Upper Tourbillon Bar Bridge & Polished Bridge Screws
  const blackPolishedSteel = new THREE.MeshPhysicalMaterial({
    name: 'black_polished_steel',
    color: new THREE.Color(.708, .715, .745),
    metalness: 1.0,
    roughness: 0.153,
    clearcoat: 0,
    clearcoatRoughness: 0.025,
    reflectivity: 1.0,
    envMapIntensity: 1.6,
    anisotropy: 0.32,
  });

  // 2. Brushed Rhodium / Steel — Maltese Cross Cage, Pillars, Ratchet
  const brushedRhodium = new THREE.MeshPhysicalMaterial({
    name: 'brushed_rhodium',
    color: new THREE.Color(.187, .19, .198),
    metalness: 0.9,
    roughness: 0.2,
    roughnessMap: linearBrush,
    bumpMap: linearBrush,
    bumpScale: 0.008,
    clearcoat: 0,
    clearcoatRoughness: 0.12,
    envMapIntensity: 1.4,
    anisotropy: 0.42,
  });

  // 3a. Satin 18K 5N Pink Gold — Balance Rim, Peripheral Drive Ring, Chatons
  const pinkGold5N = new THREE.MeshPhysicalMaterial({
    name: 'pink_gold_5n',
    color: new THREE.Color('#eab559'),
    metalness: 1.0,
    roughness: 0.16,
    roughnessMap: radialBrush,
    bumpMap: radialBrush,
    bumpScale: 0.005,
    clearcoat: 0.35,
    clearcoatRoughness: 0.08,
    envMapIntensity: 1.5,
  });

  // 3b. Mirror-Polished 18K 5N Pink Gold — Case, Bezel, Lugs, Crown, Faceted Dauphine Hands, Indices
  const pinkGold5NPolished = new THREE.MeshPhysicalMaterial({
    name: 'pink_gold_5n_polished',
    color: new THREE.Color(1, .517, .272),
    metalness: 1.0,
    roughness: 0.128,
    clearcoat: 0,
    clearcoatRoughness: 0.115,
    reflectivity: 1.0,
    envMapIntensity: 1.62,
  });

  // 3c. Engraved 18K 5N Pink Gold Caseback Ring (VACHERON CONSTANTIN · 6000T · Au750 · SWISS MADE)
  const caseCasebackEngraved = new THREE.MeshPhysicalMaterial({
    name: 'case_caseback_engraved',
    color: new THREE.Color('#ffffff'),
    map: casebackMaps.colorMap,
    bumpMap: casebackMaps.bumpMap,
    bumpScale: 0.012,
    metalness: 0.98,
    roughness: 0.205,
    clearcoat: 0.16,
    clearcoatRoughness: 0.14,
    envMapIntensity: 1.72,
  });

  // 3d. 22K Yellow-Rose Gold — Guilloché Peripheral Oscillating Weight + Engraved Nameplate
  const gold22kRotor = new THREE.MeshPhysicalMaterial({
    name: 'gold_22k_rotor',
    color: new THREE.Color('#ffffff'),
    map: rotorMaps.colorMap,
    bumpMap: rotorMaps.bumpMap,
    bumpScale: 0.024,
    metalness: 0.98,
    roughness: 0.2,
    clearcoat: 0.3,
    clearcoatRoughness: 0.1,
    envMapIntensity: 1.55,
  });

  // 4. Satin Horological Brass — Going Train & Motion Works Wheels
  const satinBrass = new THREE.MeshPhysicalMaterial({
    name: 'satin_brass',
    color: new THREE.Color('#d2aa66'),
    metalness: 0.92,
    roughness: 0.23,
    roughnessMap: radialBrush,
    bumpMap: radialBrush,
    bumpScale: 0.008,
    clearcoat: 0,
    clearcoatRoughness: 0.18,
    envMapIntensity: 1.35,
    anisotropy: 0.42,
  });

  // 5. Synthetic Corundum Ruby — Pallet Stones, Cap Jewel, Impulse Pin, Bearing Jewels
  const syntheticRuby = new THREE.MeshPhysicalMaterial({
    name: 'synthetic_ruby',
    color: new THREE.Color(.152, .003, .042),
    emissive: new THREE.Color('#420413'),
    emissiveIntensity: 0,
    metalness: 0.025,
    roughness: 0.097,
    transmission: 0.48,
    ior: 1.76,
    thickness: 0.32,
    attenuationColor: new THREE.Color('#b70c4e'),
    attenuationDistance: 0.55,
    clearcoat: 0.58,
    clearcoatRoughness: 0.038,
    specularIntensity: 1.0,
    envMapIntensity: 1.65,
  });

  // Shallow optical dome for the Ø1.10 mm cap stone only. The local normal
  // varies across the polished face without changing its measured bearing seat.
  const capJewel = syntheticRuby.clone();
  capJewel.name = 'cap_jewel';
  capJewel.clearcoat = 0.3;
  capJewel.transmission = 0.55;
  capJewel.onBeforeCompile = (shader) => {
    const varyings = 'varying vec3 vCapNormal; varying vec3 vCapPos;\n';
    shader.vertexShader = varyings + shader.vertexShader.replace(
      '#include <begin_vertex>',
      `#include <begin_vertex>
      vCapPos = position;
      vCapNormal = normalMatrix * vec3(position.xy * 0.93, 1.0);`,
    );
    shader.fragmentShader = varyings + shader.fragmentShader.replace(
      '#include <normal_fragment_maps>',
      `#include <normal_fragment_maps>
      if (vCapPos.z > 0.119) {
        normal = normalize(vCapNormal);
        diffuseColor.rgb *= 1.0 - 0.65 * smoothstep(0.32, 0.55, length(vCapPos.xy));
      }`,
    );
  };

  // 6a. Thermally Blued Steel — Maltese Cross Indicator Screw
  const bluedSteel = new THREE.MeshPhysicalMaterial({
    name: 'blued_steel',
    color: new THREE.Color('#173a7a'),
    metalness: 0.96,
    roughness: 0.12,
    iridescence: 0.25,
    iridescenceIOR: 1.48,
    iridescenceThicknessRange: [180, 380],
    clearcoat: 0.5,
    clearcoatRoughness: 0.06,
    envMapIntensity: 1.65,
  });

  // 6b. Blued / Nivarox Hairspring Alloy Ribbon
  const hairspringAlloy = new THREE.MeshPhysicalMaterial({
    name: 'hairspring_alloy',
    color: new THREE.Color(.055, .051, .062),
    metalness: 0.96,
    roughness: 0.19,
    iridescence: 0,
    iridescenceIOR: 1.45,
    clearcoat: 0,
    clearcoatRoughness: 0.08,
    envMapIntensity: 1.55,
  });

  // 7. Hardened Escapement Steel — Escape Wheel, Pinion, Pallet Fork, Keyless Works
  const escapementSteel = new THREE.MeshPhysicalMaterial({
    name: 'escapement_steel',
    color: new THREE.Color(.055, .051, .062),
    metalness: 0.96,
    roughness: 0.19,
    roughnessMap: null,
    bumpMap: linearBrush,
    bumpScale: 0.004,
    clearcoat: 0,
    clearcoatRoughness: 0.06,
    envMapIntensity: 1.52,
  });

  // 8. Côtes de Genève (Geneva Stripes) + Recessed Inscriptions — Caseback Movement Bridges
  const cotesDeGeneve = new THREE.MeshPhysicalMaterial({
    name: 'cotes_de_geneve',
    color: new THREE.Color('#ffffff'),
    map: cotesMaps.colorMap,
    roughnessMap: cotesMaps.bumpMap,
    bumpMap: cotesMaps.bumpMap,
    bumpScale: 0.003,
    metalness: 0.84,
    roughness: 0.41,
    anisotropy: 0.42,
    anisotropyRotation: -Math.PI / 18,
    clearcoat: 0,
    clearcoatRoughness: 0.22,
    envMapIntensity: 1.05,
  });

  // 9. Perlage (Circular Graining) — Calibre 2160 Mainplate
  const perlage = new THREE.MeshPhysicalMaterial({
    name: 'perlage',
    color: new THREE.Color('#969ca5'),
    metalness: 0.94,
    roughness: 0.27,
    roughnessMap: perlageTex,
    bumpMap: perlageTex,
    bumpScale: 0.015,
    clearcoat: 0.16,
    clearcoatRoughness: 0.2,
    envMapIntensity: 0.62,
  });

  // 10. Silvered Opaline Dial — Matte Silvered Grain + Outer & Inner Railway Tracks + Typography
  const silverOpalineDial = new THREE.MeshPhysicalMaterial({
    name: 'silver_opaline_dial',
    color: new THREE.Color('#ffffff'),
    map: dialTextures.colorMap,
    roughnessMap: dialTextures.roughnessMap,
    metalness: 0.14,
    roughness: 0.56,
    clearcoat: 0.12,
    clearcoatRoughness: 0.38,
    envMapIntensity: 0.82,
  });

  // 11. Anti-Reflective Sapphire Crystal (Front Domed & Exhibition Caseback)
  const sapphireCrystal = new THREE.MeshPhysicalMaterial({
    name: 'sapphire_crystal',
    color: new THREE.Color('#20252d'),
    metalness: 0,
    roughness: 0.026,
    ior: 1.77,
    clearcoat: 0.15,
    clearcoatRoughness: 0.015,
    iridescence: 0.07,
    iridescenceIOR: 1.38,
    iridescenceThicknessRange: [140, 320],
    transparent: true,
    opacity: 0.055,
    depthWrite: false,
    envMapIntensity: 0.85,
  });

  // The AR-coated surface remains clear straight on, reflecting the studio
  // mainly at grazing angles. Keep both glass discs out of the shadow pass.
  sapphireCrystal.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>',
      `float grazing = 1. - saturate(dot(normal, normalize(vViewPosition)));
       diffuseColor.a += .42 * pow(grazing, 3.);
       #include <opaque_fragment>`);
  };

  // 12. X-Ray Technical Inspection Material (Metal Components)
  const xrayMetal = new THREE.MeshPhysicalMaterial({
    name: 'xray_metal',
    color: new THREE.Color('#7bc6ff'),
    emissive: new THREE.Color('#163858'),
    emissiveIntensity: 0.45,
    metalness: 0.2,
    roughness: 0.15,
    transparent: true,
    opacity: 0.18,
    depthWrite: false,
    side: THREE.DoubleSide,
  });

  // 13. X-Ray Ruby Highlight
  const xrayRuby = new THREE.MeshPhysicalMaterial({
    name: 'xray_ruby',
    color: new THREE.Color('#ff2456'),
    emissive: new THREE.Color('#b0082d'),
    emissiveIntensity: 0.9,
    metalness: 0.0,
    roughness: 0.08,
    transparent: true,
    opacity: 0.88,
  });

  // R drives dial grain. G controls the much smaller variation in case polish.
  const pores = new Uint8Array(256 * 256 * 2);
  let seed = 6000;
  for (let i = 0; i < pores.length; i += 2) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    pores[i] = seed >>> 24;
    pores[i+1] = 117 + (seed >>> 27);
  }
  const grain = new THREE.DataTexture(pores, 256, 256, THREE.RGFormat);
  grain.wrapS = grain.wrapT = THREE.RepeatWrapping;
  grain.generateMipmaps = true;
  grain.magFilter = THREE.LinearFilter;
  grain.minFilter = THREE.LinearMipmapLinearFilter;
  grain.needsUpdate = true;
  const materials: Record<HorologyMaterialKey, THREE.MeshPhysicalMaterial> = {
    leather: new THREE.MeshPhysicalMaterial({ color: 0x381e17, roughness: .325,
      clearcoat: .038, clearcoatRoughness: .33, bumpMap: grain, bumpScale: .009 }),
    thread: new THREE.MeshPhysicalMaterial({ color: new THREE.Color(.025, .005, .004), roughness: .54 }),
    enamel: new THREE.MeshPhysicalMaterial({ color: new THREE.Color(.908, .828, .782), metalness: .11, roughness: .52, bumpMap: grain, bumpScale: .0007 }),
    ink: new THREE.MeshPhysicalMaterial({ color: 0x151214, roughness: .6,
      polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -2 }),
    inlay: new THREE.MeshPhysicalMaterial({ color: 0x613721, metalness: .54, roughness: .41 }),
    letters: new THREE.MeshPhysicalMaterial({ color: new THREE.Color(.117, .02, 0), metalness: .06, roughness: .49 }),
    mass: new THREE.MeshPhysicalMaterial({ color: new THREE.Color(1, .632, .251), metalness: .95, roughness: .245, anisotropy: .42 }),
    screw: new THREE.MeshPhysicalMaterial({ color: new THREE.Color(.037, .034, .037), metalness: .91, roughness: .17 }),
    black_polished_steel: blackPolishedSteel,
    brushed_rhodium: brushedRhodium,
    pink_gold_5n: pinkGold5N,
    pink_gold_5n_polished: pinkGold5NPolished,
    case_caseback_engraved: caseCasebackEngraved,
    gold_22k_rotor: gold22kRotor,
    satin_brass: satinBrass,
    synthetic_ruby: syntheticRuby,
    cap_jewel: capJewel,
    blued_steel: bluedSteel,
    hairspring_alloy: hairspringAlloy,
    escapement_steel: escapementSteel,
    cotes_de_geneve: cotesDeGeneve,
    perlage,
    silver_opaline_dial: silverOpalineDial,
    sapphire_crystal: sapphireCrystal,
    xray_metal: xrayMetal,
    xray_ruby: xrayRuby,
  };

  // Evaluated from the original Blender surface nodes at actual millimetre
  // scale. Surface PNGs carry microheight in red and roughness in green.
  const baked: THREE.Texture[] = [];
  const loadFinish = (file: string, color = false) => {
    const map = new THREE.TextureLoader().load('./assets/phase3/original/' + file + '.png');
    if (color) map.colorSpace = THREE.SRGBColorSpace;
    map.wrapS = map.wrapT = THREE.RepeatWrapping;
    map.anisotropy = 4;
    baked.push(map);
    return map;
  };
  const applyFinish = (key: HorologyMaterialKey, finish: string, height: number) => {
    const m = materials[key];
    const packed = loadFinish(finish + '-surface');
    if (finish !== 'steel') {
      m.map = loadFinish(finish + '-color', true);
      m.color.setRGB(1, 1, 1);
    }
    m.bumpMap = m.roughnessMap = packed;
    m.roughness = 1;
    m.bumpScale = height;
  };
  applyFinish('cotes_de_geneve', 'geneva', .003);
  applyFinish('satin_brass', 'brass', .004);
  applyFinish('leather', 'saddle', .012);
  applyFinish('brushed_rhodium', 'steel', .004);
  // The steel tile stores bright steel roughness. Slate has a satin finish.
  materials.brushed_rhodium.roughness = .34 / .153;
  materials.leather.specularIntensity = .32;
  materials.leather.roughness = 1.24;
  materials.satin_brass.color.setRGB(.68, .57, .43);
  materials.cotes_de_geneve.color.setRGB(.79, .81, .83);
  materials.mass.color.multiplyScalar(.82);
  materials.synthetic_ruby.specularIntensity = .58;
  materials.pink_gold_5n_polished.roughnessMap = grain;
  materials.pink_gold_5n_polished.roughness = .25;
  materials.mass.bumpMap = linearBrush;
  materials.mass.bumpScale = .0025;

  const textures = [
    ...baked,
    grain,
    linearBrush,
    radialBrush,
    cotesMaps.colorMap,
    cotesMaps.bumpMap,
    perlageTex,
    rotorMaps.colorMap,
    rotorMaps.bumpMap,
    casebackMaps.colorMap,
    casebackMaps.bumpMap,
    dialTextures.colorMap,
    dialTextures.roughnessMap,
  ];

  return {
    materials,
    textures,
    dispose: () => {
      Object.values(materials).forEach((m) => m.dispose());
      textures.forEach((t) => t.dispose());
    },
  };
}

function mapContractMaterialId(id?: string): HorologyMaterialKey | null {
  if (!id) return null;
  switch (id) {
    case 'black_polished_steel':
      return 'black_polished_steel';
    case 'brushed_rhodium_steel':
    case 'brushed_rhodium':
      return 'brushed_rhodium';
    case 'satin_gold_5n':
    case 'pink_gold_5n':
      return 'pink_gold_5n';
    case 'pink_gold_5n_polished':
    case 'polished_gold_5n':
    case 'case_gold_5n':
      return 'pink_gold_5n_polished';
    case 'case_caseback_engraved':
      return 'case_caseback_engraved';
    case 'gold_22k_rotor':
    case 'gold_22k':
    case 'rotor_gold_22k':
      return 'gold_22k_rotor';
    case 'satin_brass':
    case 'brass_wheel':
      return 'satin_brass';
    case 'synthetic_ruby':
      return 'synthetic_ruby';
    case 'blued_steel':
      return 'blued_steel';
    case 'hairspring_alloy':
      return 'hairspring_alloy';
    case 'escapement_steel':
      return 'escapement_steel';
    case 'cotes_de_geneve':
    case 'geneva_stripes':
      return 'cotes_de_geneve';
    case 'perlage':
    case 'mainplate_perlage':
      return 'perlage';
    case 'silver_opaline_dial':
    case 'opaline_dial':
      return 'silver_opaline_dial';
    case 'sapphire_crystal':
    case 'crystal_sapphire':
      return 'sapphire_crystal';
    default:
      return null;
  }
}

/**
 * Determine the Haute Horlogerie PBR material key from a CAD mesh name,
 * honoring kinematics.json `material_prefix_rules` first.
 */
export function resolveMaterialKey(
  meshName: string,
  nodeHint?: string,
  prefixRules?: Record<string, string>,
): HorologyMaterialKey {
  const n = meshName.toLowerCase();

  // Explicit Ref. 6000T photographic overrides for engraved caseback & mirror steel bridge screws
  if (n.includes('case_caseback') || n === 'caseback') {
    return 'case_caseback_engraved';
  }
  if (n === 'ruby_upper_cap_jewel') return 'cap_jewel';
  if (n.includes('bridge_steel_screw')) {
    return 'black_polished_steel';
  }

  // 1. Exact contract material_prefix_rules (longest prefix match first)
  if (prefixRules) {
    const sorted = Object.entries(prefixRules).sort((a, b) => b[0].length - a[0].length);
    for (const [prefix, matId] of sorted) {
      if (n.startsWith(prefix.toLowerCase())) {
        const mapped = mapContractMaterialId(matId);
        if (mapped) return mapped;
      }
    }
  }

  // 2. Semantic fallback matching
  if (
    n.includes('ruby') ||
    n.includes('jewel') ||
    n.includes('pallet_stone') ||
    n.includes('impulse_pin') ||
    n.includes('cap_stone')
  ) {
    return 'synthetic_ruby';
  }

  if (n.includes('crystal') || n.includes('sapphire')) {
    return 'sapphire_crystal';
  }

  if (n.includes('blued') || n.includes('blue_screw')) {
    return 'blued_steel';
  }

  if (n.includes('hairspring') || n.includes('spiral')) {
    return 'hairspring_alloy';
  }

  if (n.includes('chaton')) {
    return 'pink_gold_5n';
  }

  if (n.includes('dial_plate') || n === 'dial') {
    return 'silver_opaline_dial';
  }

  if (
    n.includes('case_') ||
    n.includes('bezel') ||
    n.includes('hour_hand') ||
    n.includes('minute_hand') ||
    n.includes('dial_indices') ||
    n.includes('dial_emblem') ||
    n.includes('dial_tourbillon_ring') ||
    (n.includes('crown') && !n.includes('crown_wheel'))
  ) {
    return 'pink_gold_5n_polished';
  }

  if (
    n.includes('peripheral_rotor') ||
    n.includes('rotor_weight') ||
    n.includes('rotor_gold') ||
    n.includes('gold_22k')
  ) {
    return 'gold_22k_rotor';
  }

  if (n.includes('mainplate') || n.includes('perlage')) {
    return 'perlage';
  }

  if (n.includes('upper_bridge') || n.includes('bar_bridge')) {
    return 'black_polished_steel';
  }

  if (n.includes('bridge') && !n.includes('cage_sub_bridge')) {
    return 'cotes_de_geneve';
  }

  if (n.includes('balance_staff') || n.includes('roller') || n.includes('arbor')) {
    return 'escapement_steel';
  }

  if (
    n.includes('pink_gold') ||
    n.includes('gold') ||
    n.includes('balance_wheel') ||
    n.includes('balance_rim') ||
    n.includes('balance_weight') ||
    n.includes('poise') ||
    n.includes('drive_ring') ||
    n.includes('peripheral')
  ) {
    return 'pink_gold_5n';
  }

  if (
    n.includes('fourth_wheel') ||
    n.includes('4th_wheel') ||
    n.includes('center_wheel') ||
    n.includes('third_wheel') ||
    n.includes('fourth_transfer') ||
    n.includes('fifth_wheel') ||
    n.includes('minute_wheel') ||
    n.includes('hour_wheel') ||
    n.includes('barrel') ||
    n.includes('brass')
  ) {
    return 'satin_brass';
  }

  if (
    n.includes('escape') ||
    n.includes('pallet') ||
    n.includes('pinion') ||
    n.includes('winding') ||
    n.includes('click') ||
    n.includes('stem')
  ) {
    return 'escapement_steel';
  }

  if (
    n.includes('cage') ||
    n.includes('carriage') ||
    n.includes('maltese') ||
    n.includes('pillar') ||
    n.includes('ratchet')
  ) {
    return 'brushed_rhodium';
  }

  return mapContractMaterialId(nodeHint) ?? 'brushed_rhodium';
}

/**
 * Generate clean planar CAD-XY UVs ONLY on `uv` (TEXCOORD_0) when missing or when
 * exact millimeter artwork alignment is required (dial, engraved caseback, bridges, 22K rotor).
 *
 * CRITICAL FOR BLENDER CYCLES AO:
 * - NEVER touches `uv1` (TEXCOORD_1) where Blender exports non-overlapping `UVMap_AO`!
 * - NEVER modifies or recomputes vertex normals (preserving Blender WeightedNormal / smooth bevels).
 */
export function ensurePlanarHorologyUVs(
  geometry: THREE.BufferGeometry,
  matKey: HorologyMaterialKey,
  dialDiameterMm = 35.2,
): void {
  const needsExactArtworkUV =
    matKey === 'silver_opaline_dial' ||
    matKey === 'case_caseback_engraved' ||
    matKey === 'cotes_de_geneve' ||
    matKey === 'gold_22k_rotor';

  const needsPatternUV =
    matKey === 'enamel' ||
    matKey === 'black_polished_steel' ||
    matKey === 'escapement_steel' ||
    matKey === 'pink_gold_5n_polished' ||
    matKey === 'mass' ||
    matKey === 'leather' ||
    matKey === 'perlage' ||
    matKey === 'brushed_rhodium' ||
    matKey === 'satin_brass' ||
    matKey === 'pink_gold_5n';

  if (!needsExactArtworkUV && (!needsPatternUV || geometry.getAttribute('uv'))) {
    return;
  }

  const posAttr = geometry.getAttribute('position');
  if (!posAttr) return;

  const count = posAttr.count;
  const uvs = new Float32Array(count * 2);

  if (matKey === 'silver_opaline_dial') {
    // +Z dial view: +X right, +Y up (12 o'clock)
    const invD = 1 / dialDiameterMm;
    for (let i = 0; i < count; i++) {
      uvs[i * 2] = 0.5 + posAttr.getX(i) * invD;
      uvs[i * 2 + 1] = 0.5 + posAttr.getY(i) * invD;
    }
  } else if (matKey === 'case_caseback_engraved') {
    // -Z caseback view: flip X so engraved text reads left-to-right from rear!
    const invD = 1 / 40.6;
    for (let i = 0; i < count; i++) {
      uvs[i * 2] = 0.5 - posAttr.getX(i) * invD;
      uvs[i * 2 + 1] = 0.5 + posAttr.getY(i) * invD;
    }
  } else if (matKey === 'cotes_de_geneve') {
    // -Z caseback view across Ø31.0 mm movement bridges
    const invD = 1 / 31.0;
    for (let i = 0; i < count; i++) {
      uvs[i * 2] = 0.5 - posAttr.getX(i) * invD;
      uvs[i * 2 + 1] = 0.5 + posAttr.getY(i) * invD;
    }
  } else if (matKey === 'gold_22k_rotor') {
    // -Z caseback view across Ø30.8 mm 22K peripheral rotor
    const invD = 1 / 30.8;
    for (let i = 0; i < count; i++) {
      uvs[i * 2] = 0.5 - posAttr.getX(i) * invD;
      uvs[i * 2 + 1] = 0.5 + posAttr.getY(i) * invD;
    }
  } else {
    // 16 mm tile scale for Perlage and satin brushing
    const invTile = 1 / 16.0;
    for (let i = 0; i < count; i++) {
      uvs[i * 2] = 0.5 + posAttr.getX(i) * invTile;
      uvs[i * 2 + 1] = 0.5 + posAttr.getY(i) * invTile;
    }
  }

  geometry.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
}
