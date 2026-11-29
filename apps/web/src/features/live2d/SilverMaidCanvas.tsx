import { useEffect, useRef, useState } from "react";
import type { Live2DMood } from "./live2dBus";

const BASE = (import.meta.env.BASE_URL || "/").replace(/\/?$/, "/");
const ASSET_DIR = `${BASE}live2d/SilverMaid/`;

const TEX_W = 701;
const TEX_H = 1024;
// Face sub-rect updated dynamically at 60fps via texSubImage2D
const FX0 = 198;
const FY0 = 325;
const FW = 270;
const FH = 150;

// Exact facial landmarks on 701x1024 (verified from pixel grids)
const EYE_L = { cx: 264, cy: 359, irisHalfW: 26, irisHalfH: 23, x0: 214, x1: 290, topY: 343, botY: 382 };
const EYE_R = { cx: 398, cy: 359, irisHalfW: 26, irisHalfH: 23, x0: 363, x1: 444, topY: 343, botY: 382 };
const MOUTH = { cx: 329, cy: 456 };

export const MAID_EXPRESSIONS = [
  "冷静待机",
  "专注核验",
  "傲娇脸红",
  "叹气警报",
  "满意微笑",
] as const;

type Props = {
  mood: Live2DMood;
  expressionOverride?: string;
  motionSeq: number;
  speakSeq: number;
  speakMs: number;
  onTap?: (area: string) => void;
  onReady?: (expressions: string[]) => void;
};

const VERT_SRC = `
attribute vec2 aUv;
varying vec2 vUv;

uniform float uAspectStage;
uniform float uBreath;
uniform float uHeadX;
uniform float uHeadY;
uniform float uHeadZ;
uniform float uTailSwing;
uniform float uTailWave;
uniform float uBounce;
uniform float uTime;

float sstep(float a, float b, float x) {
  float t = clamp((x - a) / (b - a), 0.0, 1.0);
  return t * t * (3.0 - 2.0 * t);
}

void main() {
  vUv = aUv;
  vec2 p = aUv;

  // 1. Torso & chest breathing (smoothly increases downward from neck)
  float bodyW = sstep(0.42, 0.65, p.y);
  p.y -= uBreath * 0.0065 * bodyW * (1.0 - sstep(0.84, 1.0, p.y));
  p.x = 0.48 + (p.x - 0.48) * (1.0 + uBreath * 0.008 * bodyW);

  // 2. High side-ponytail physics (anchored at ribbon tie 0.725, 0.145)
  float tailXMask = sstep(0.68, 0.76, p.x);
  float tailYMask = sstep(0.08, 0.19, p.y);
  float tailW = tailXMask * tailYMask;
  if (tailW > 0.001) {
    vec2 pivot = vec2(0.73, 0.145);
    vec2 rel = p - pivot;
    float dist = max(0.0, rel.y);
    float ang = (uTailSwing * (0.65 + dist * 1.45) + sin(uTime * 2.8 - dist * 5.0) * (0.012 + uTailWave * 0.025)) * tailW;
    float ca = cos(ang);
    float sa = sin(ang);
    vec2 rot = vec2(rel.x * ca - rel.y * sa, rel.x * sa + rel.y * ca);
    // Secondary trailing whip horizontal lag
    rot.x += uTailSwing * dist * dist * 0.16 * tailW;
    p = pivot + rot;
  }

  // 3. Head turn, tilt & pseudo-3D spherical foreshortening (neck pivot 0.478, 0.475)
  float headMask = (1.0 - sstep(0.43, 0.53, aUv.y)) * (1.0 - tailW * 0.55);
  vec2 neck = vec2(0.478, 0.475);
  vec2 hr = p - neck;
  float hz = uHeadZ * headMask;
  float ch = cos(hz);
  float sh = sin(hz);
  vec2 hrot = vec2(hr.x * ch - hr.y * sh, hr.x * sh + hr.y * ch);
  p = neck + hrot;

  // Pseudo-3D face turn parallax (center of face moves more than outer silhouette)
  float faceCenter = exp(-pow((aUv.x - 0.47) / 0.24, 2.0) - pow((aUv.y - 0.35) / 0.22, 2.0));
  p.x += uHeadX * (0.014 * headMask + 0.018 * faceCenter);
  p.y += uHeadY * (0.011 * headMask + 0.012 * faceCenter);

  // 4. Side hair strands gentle secondary sway
  float sideHair = sstep(0.32, 0.48, aUv.y) * (1.0 - sstep(0.56, 0.66, aUv.y)) * (1.0 - faceCenter);
  p.x += sin(uTime * 2.1 + aUv.y * 4.0) * 0.003 * sideHair - uTailSwing * 0.012 * sideHair;

  // 5. Touch bounce impulse (head-pat dip)
  p.y += uBounce * (0.018 * headMask + 0.008 * bodyW);

  // Frame nicely from top headdress (y=0.01) to lower apron (y=0.88) so face & eyes are crisp and large
  float cropY0 = 0.01;
  float cropY1 = 0.89;
  float visH = cropY1 - cropY0;
  float imgAspect = (701.0 / (1024.0 * visH));

  float nx = (p.x - 0.50) * 2.0 * (imgAspect / uAspectStage) * 0.96;
  float ny = 1.0 - ((p.y - cropY0) / visH) * 2.0;
  gl_Position = vec4(nx, ny, 0.0, 1.0);
}
`;

const FRAG_SRC = `
precision mediump float;
varying vec2 vUv;
uniform sampler2D uTex;

void main() {
  vec4 c = texture2D(uTex, vUv);
  if (c.a < 0.01) discard;
  gl_FragColor = c;
}
`;

function loadImg(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("Failed to load " + src));
    img.src = src;
  });
}

function resolveExpression(mood: Live2DMood, override?: string): string {
  if (override) return override;
  switch (mood) {
    case "rag":
    case "confirm":
      return "专注核验";
    case "shy":
      return "傲娇脸红";
    case "alert":
      return "叹气警报";
    case "done":
      return "满意微笑";
    default:
      return "冷静待机";
  }
}

export function SilverMaidCanvas({
  mood,
  expressionOverride,
  motionSeq,
  speakSeq,
  speakMs,
  onTap,
  onReady,
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [showSigh, setShowSigh] = useState(false);
  const [showHeart, setShowHeart] = useState(false);
  const sighTimer = useRef<number>(0);
  const heartTimer = useRef<number>(0);

  const flashSigh = () => {
    setShowSigh(true);
    window.clearTimeout(sighTimer.current);
    sighTimer.current = window.setTimeout(() => setShowSigh(false), 2400);
  };
  const flashHeart = () => {
    setShowHeart(true);
    window.clearTimeout(heartTimer.current);
    heartTimer.current = window.setTimeout(() => setShowHeart(false), 2200);
  };

  const stateRef = useRef({
    mood,
    expression: resolveExpression(mood, expressionOverride),
    speakUntil: 0,
    bounceVel: 0,
    bouncePos: 0,
    tailImpulse: 0,
    blushBoostUntil: 0,
  });

  useEffect(() => {
    stateRef.current.mood = mood;
    stateRef.current.expression = resolveExpression(mood, expressionOverride);
    if (mood === "alert") flashSigh();
    if (mood === "shy") {
      stateRef.current.blushBoostUntil = performance.now() + 3600;
      flashHeart();
    }
  }, [mood, expressionOverride]);

  useEffect(() => {
    if (motionSeq === 0) return;
    stateRef.current.bounceVel = 0.95;
    stateRef.current.tailImpulse = (Math.random() > 0.5 ? 1 : -1) * 0.45;
  }, [motionSeq]);

  useEffect(() => {
    if (speakSeq === 0) return;
    stateRef.current.speakUntil = performance.now() + Math.max(900, speakMs);
  }, [speakSeq, speakMs]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let alive = true;
    let raf = 0;

    // Global mouse pointer target (-1..1 relative to canvas center)
    const pointer = { x: 0, y: 0, vx: 0, lastX: 0 };
    const onPointerMove = (e: PointerEvent) => {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width) return;
      const cx = rect.left + rect.width * 0.5;
      const cy = rect.top + rect.height * 0.36;
      const nx = Math.max(-1, Math.min(1, (e.clientX - cx) / 480));
      const ny = Math.max(-1, Math.min(1, (e.clientY - cy) / 360));
      pointer.vx = Math.max(-2, Math.min(2, (nx - pointer.lastX) * 14));
      pointer.lastX = nx;
      pointer.x = nx;
      pointer.y = ny;
    };
    window.addEventListener("pointermove", onPointerMove, { passive: true });

    Promise.all([
      loadImg(ASSET_DIR + "base.png"),
      loadImg(ASSET_DIR + "face_frame.png"),
      loadImg(ASSET_DIR + "iris_l.png"),
      loadImg(ASSET_DIR + "iris_r.png"),
    ])
      .then(([baseImg, frameImg, irisL, irisR]) => {
        if (!alive) return;

        // Offscreen 2D canvas for dynamic face compositing (270 x 150)
        const faceCanvas = document.createElement("canvas");
        faceCanvas.width = FW;
        faceCanvas.height = FH;
        const fctx = faceCanvas.getContext("2d")!;

        // Initialize WebGL context
        const gl =
          (canvas.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: true }) as
            | WebGLRenderingContext
            | null) ||
          (canvas.getContext("experimental-webgl", {
            alpha: true,
            premultipliedAlpha: true,
            antialias: true,
          }) as WebGLRenderingContext | null);

        if (!gl) {
          setLoaded(true);
          onReady?.([...MAID_EXPRESSIONS]);
          return;
        }

        const compile = (type: number, src: string) => {
          const s = gl.createShader(type)!;
          gl.shaderSource(s, src);
          gl.compileShader(s);
          return s;
        };
        const prog = gl.createProgram()!;
        gl.attachShader(prog, compile(gl.VERTEX_SHADER, VERT_SRC));
        gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, FRAG_SRC));
        gl.linkProgram(prog);
        gl.useProgram(prog);

        // Build 36 x 52 triangular mesh
        const COLS = 36;
        const ROWS = 52;
        const verts: number[] = [];
        const indices: number[] = [];
        for (let r = 0; r <= ROWS; r++) {
          for (let c = 0; c <= COLS; c++) {
            verts.push(c / COLS, r / ROWS);
          }
        }
        for (let r = 0; r < ROWS; r++) {
          for (let c = 0; c < COLS; c++) {
            const i = r * (COLS + 1) + c;
            indices.push(i, i + 1, i + COLS + 1, i + 1, i + COLS + 2, i + COLS + 1);
          }
        }

        const vbo = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(verts), gl.STATIC_DRAW);
        const aUv = gl.getAttribLocation(prog, "aUv");
        gl.enableVertexAttribArray(aUv);
        gl.vertexAttribPointer(aUv, 2, gl.FLOAT, false, 0, 0);

        const ibo = gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(indices), gl.STATIC_DRAW);

        const tex = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, tex);
        gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, 1);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, baseImg);

        gl.enable(gl.BLEND);
        gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

        const uAspectStage = gl.getUniformLocation(prog, "uAspectStage");
        const uBreath = gl.getUniformLocation(prog, "uBreath");
        const uHeadX = gl.getUniformLocation(prog, "uHeadX");
        const uHeadY = gl.getUniformLocation(prog, "uHeadY");
        const uHeadZ = gl.getUniformLocation(prog, "uHeadZ");
        const uTailSwing = gl.getUniformLocation(prog, "uTailSwing");
        const uTailWave = gl.getUniformLocation(prog, "uTailWave");
        const uBounce = gl.getUniformLocation(prog, "uBounce");
        const uTime = gl.getUniformLocation(prog, "uTime");

        // Physics state
        let headX = 0;
        let headY = 0;
        let headZ = 0;
        let gazeX = 0;
        let gazeY = 0;
        let tailPos = 0;
        let tailVel = 0;
        let mouthOpen = 0;
        let blushLevel = 0;
        let blink = 0;
        let nextBlinkAt = performance.now() + 2600;
        let blinkPhase = -1; // >=0 while blinking
        let lastTs = performance.now();

        const syncSize = () => {
          const dpr = Math.min(window.devicePixelRatio || 1, 2);
          const w = Math.max(1, Math.round(canvas.clientWidth * dpr));
          const h = Math.max(1, Math.round(canvas.clientHeight * dpr));
          if (canvas.width !== w || canvas.height !== h) {
            canvas.width = w;
            canvas.height = h;
          }
          gl.viewport(0, 0, canvas.width, canvas.height);
        };

        const clipEyeSocket = (eye: typeof EYE_L) => {
          const isLeft = eye === EYE_L;
          const pts: [number, number][] = isLeft
            ? [
                [216, 350], [234, 344], [262, 346], [279, 355], [288, 366],
                [277, 381], [253, 383], [229, 377], [217, 362],
              ]
            : [
                [365, 366], [376, 355], [394, 346], [422, 344], [442, 350],
                [438, 362], [426, 377], [402, 383], [378, 381],
              ];
          fctx.beginPath();
          pts.forEach(([x, y], idx) => {
            if (idx === 0) fctx.moveTo(x - FX0, y - FY0);
            else fctx.lineTo(x - FX0, y - FY0);
          });
          fctx.closePath();
          fctx.clip();
        };

        const drawEyelid = (
          eye: typeof EYE_L,
          closeRatio: number,
          softSmile: boolean,
        ) => {
          const x0 = eye.x0 - FX0;
          const x1 = eye.x1 - FX0;
          const topY = eye.topY - FY0;
          const botY = eye.botY - FY0;
          const midX = (x0 + x1) * 0.5;

          fctx.save();
          clipEyeSocket(eye);

          // Upper eyelid curtain (strictly inside sclera so original lashes & bangs stay 100% untouched)
          if (closeRatio > 0.01) {
            const lidY = topY + (botY - topY - 1) * closeRatio;
            fctx.fillStyle = "#faf1f3";
            fctx.beginPath();
            fctx.moveTo(x0 - 4, topY - 8);
            fctx.lineTo(x1 + 4, topY - 8);
            fctx.lineTo(x1 + 4, lidY);
            fctx.quadraticCurveTo(midX, lidY + 3.5 * closeRatio, x0 - 4, lidY);
            fctx.closePath();
            fctx.fill();

            fctx.strokeStyle = "#221b1e";
            fctx.lineWidth = 2.6 + closeRatio * 1.1;
            fctx.lineCap = "round";
            fctx.beginPath();
            fctx.moveTo(x0, lidY);
            fctx.quadraticCurveTo(midX, lidY + (closeRatio > 0.65 ? 3 : -1.5), x1, lidY);
            fctx.stroke();
          }

          // Subtle anime lower-lid warm lift when satisfied/smiling (preserves original eyes completely)
          if (softSmile && closeRatio < 0.75) {
            const liftY = botY - 5.5;
            fctx.fillStyle = "#faf1f3";
            fctx.beginPath();
            fctx.moveTo(x0 - 4, botY + 6);
            fctx.lineTo(x0 - 4, liftY + 4);
            fctx.quadraticCurveTo(midX, liftY - 2.5, x1 + 4, liftY + 4);
            fctx.lineTo(x1 + 4, botY + 6);
            fctx.closePath();
            fctx.fill();

            fctx.strokeStyle = "rgba(38, 28, 32, 0.75)";
            fctx.lineWidth = 1.6;
            fctx.beginPath();
            fctx.moveTo(x0 + 8, liftY + 3.5);
            fctx.quadraticCurveTo(midX, liftY - 2.2, x1 - 8, liftY + 3.5);
            fctx.stroke();
          }

          fctx.restore();
        };

        const renderFace = (expr: string) => {
          fctx.clearRect(0, 0, FW, FH);
          // 1. Clean sclera + clean skin face base
          fctx.drawImage(baseImg, FX0, FY0, FW, FH, 0, 0, FW, FH);

          const softSmile = expr === "满意微笑";
          const squint =
            expr === "叹气警报"
              ? 0.22
              : expr === "专注核验"
                ? 0.08
                : expr === "傲娇脸红"
                  ? 0.12
                  : softSmile
                    ? 0.1
                    : 0;
          const effectiveBlink = Math.min(1, Math.max(blink, squint));

          // 2. Original hand-drawn dragon-slit irises clipped cleanly inside each sclera
          if (effectiveBlink < 0.96) {
            const gx = gazeX * 7.0;
            const gy = gazeY * 3.2;
            const scale = expr === "专注核验" ? 0.96 : 1.0;
            const drawIris = (img: HTMLImageElement, eye: typeof EYE_L) => {
              fctx.save();
              clipEyeSocket(eye);
              const iw = img.width * scale;
              const ih = img.height * scale;
              const dx = eye.cx - FX0 - iw * 0.5 + gx;
              const dy = eye.cy - FY0 - ih * 0.5 + gy;
              fctx.drawImage(img, dx, dy, iw, ih);
              fctx.restore();
            };
            drawIris(irisL, EYE_L);
            drawIris(irisR, EYE_R);
          }

          // 3. Smooth socket-clipped eyelid blinking / subtle smile lower-lid lift
          drawEyelid(EYE_L, effectiveBlink, softSmile);
          drawEyelid(EYE_R, effectiveBlink, softSmile);

          // 4. ALWAYS keep crisp original lashes, brows & silver bangs frame cleanly ON TOP
          fctx.drawImage(frameImg, 0, 0);

          // 5. Soft anime cheek blush (shy / head-pat / happy)
          if (blushLevel > 0.02) {
            const drawBlush = (bx: number, by: number) => {
              const grad = fctx.createRadialGradient(bx, by, 2, bx, by, 28);
              grad.addColorStop(0, `rgba(255, 134, 158, ${0.46 * blushLevel})`);
              grad.addColorStop(1, "rgba(255, 134, 158, 0)");
              fctx.fillStyle = grad;
              fctx.beginPath();
              fctx.ellipse(bx, by, 28, 15, 0, 0, Math.PI * 2);
              fctx.fill();

              // Crisp anime diagonal blush hatch lines (///)
              if (blushLevel > 0.35) {
                fctx.strokeStyle = `rgba(232, 92, 124, ${0.45 * blushLevel})`;
                fctx.lineWidth = 1.4;
                for (let i = -1; i <= 1; i++) {
                  const hx = bx + i * 8;
                  fctx.beginPath();
                  fctx.moveTo(hx - 2, by + 5);
                  fctx.lineTo(hx + 3, by - 4);
                  fctx.stroke();
                }
              }
            };
            drawBlush(252 - FX0, 405 - FY0);
            drawBlush(408 - FX0, 405 - FY0);
          }

          // 6. Cel-shaded animated lip-sync mouth
          const mx = MOUTH.cx - FX0;
          const my = MOUTH.cy - FY0;
          fctx.lineCap = "round";
          fctx.lineJoin = "round";
          if (mouthOpen > 0.1) {
            const mw = 6.2 + mouthOpen * 4.5;
            const mh = 2.2 + mouthOpen * 6.8;
            fctx.fillStyle = "#df8697";
            fctx.beginPath();
            fctx.ellipse(mx, my + mh * 0.22, mw, mh, 0, 0, Math.PI * 2);
            fctx.fill();
            // Soft inner shadow at top of mouth
            fctx.fillStyle = "#b85c70";
            fctx.beginPath();
            fctx.ellipse(mx, my - mh * 0.08, mw * 0.85, mh * 0.48, 0, 0, Math.PI * 2);
            fctx.fill();
            // Crisp manga outline
            fctx.strokeStyle = "#2b2024";
            fctx.lineWidth = 1.8;
            fctx.beginPath();
            fctx.ellipse(mx, my + mh * 0.22, mw, mh, 0, 0, Math.PI * 2);
            fctx.stroke();
          } else if (expr === "满意微笑") {
            fctx.strokeStyle = "#2b2024";
            fctx.lineWidth = 2.1;
            fctx.beginPath();
            fctx.moveTo(mx - 8, my - 1);
            fctx.quadraticCurveTo(mx, my + 4.2, mx + 8, my - 1.5);
            fctx.stroke();
          } else if (expr === "叹气警报") {
            fctx.strokeStyle = "#2b2024";
            fctx.lineWidth = 2.1;
            fctx.beginPath();
            fctx.moveTo(mx - 8, my + 2);
            fctx.quadraticCurveTo(mx, my - 2.5, mx + 8, my + 2);
            fctx.stroke();
          } else if (expr === "傲娇脸红") {
            fctx.strokeStyle = "#2b2024";
            fctx.lineWidth = 2.0;
            fctx.beginPath();
            fctx.moveTo(mx - 6, my + 1);
            fctx.quadraticCurveTo(mx - 2, my - 1.5, mx, my + 1);
            fctx.quadraticCurveTo(mx + 2, my - 1.5, mx + 6, my + 1);
            fctx.stroke();
          } else {
            // Exact original cool subtle dash
            fctx.strokeStyle = "#2b2024";
            fctx.lineWidth = 2.1;
            fctx.beginPath();
            fctx.moveTo(mx - 8, my);
            fctx.lineTo(mx - 2, my + 0.5);
            fctx.moveTo(mx + 1, my + 0.5);
            fctx.lineTo(mx + 8, my);
            fctx.stroke();
          }
        };

        const tick = (now: number) => {
          if (!alive) return;
          const dt = Math.min(0.05, Math.max(0.004, (now - lastTs) / 1000));
          lastTs = now;
          const t = now / 1000;

          // Smooth pointer tracking
          headX += (pointer.x - headX) * Math.min(1, dt * 6.5);
          headY += (pointer.y - headY) * Math.min(1, dt * 6.5);
          const targetZ = pointer.x * 0.085 + Math.sin(t * 0.9) * 0.014;
          headZ += (targetZ - headZ) * Math.min(1, dt * 5.2);
          gazeX += (pointer.x - gazeX) * Math.min(1, dt * 11.0);
          gazeY += (pointer.y - gazeY) * Math.min(1, dt * 11.0);

          // 2nd-order spring-damper physics for the high side ponytail
          const impulse = stateRef.current.tailImpulse + pointer.vx * 0.09;
          stateRef.current.tailImpulse *= 0.82;
          pointer.vx *= 0.85;
          const k = 24.0;
          const damp = 4.2;
          const force = -k * tailPos - damp * tailVel - headX * 1.15 + impulse * 12.0;
          tailVel += force * dt;
          tailPos += tailVel * dt;
          tailPos = Math.max(-0.22, Math.min(0.22, tailPos));

          // Touch bounce spring
          const bForce = -48.0 * stateRef.current.bouncePos - 8.5 * stateRef.current.bounceVel;
          stateRef.current.bounceVel += bForce * dt;
          stateRef.current.bouncePos += stateRef.current.bounceVel * dt;

          // Organic eye blinking
          if (blinkPhase < 0 && now >= nextBlinkAt) {
            blinkPhase = 0;
          }
          if (blinkPhase >= 0) {
            blinkPhase += dt / 0.17;
            if (blinkPhase >= 1) {
              blink = 0;
              blinkPhase = -1;
              nextBlinkAt = now + 2600 + Math.random() * 2800;
            } else {
              blink = blinkPhase < 0.4 ? blinkPhase / 0.4 : (1 - blinkPhase) / 0.6;
            }
          }

          // Speaking lip-sync rhythm
          const speaking = now < stateRef.current.speakUntil;
          const targetMouth = speaking
            ? Math.max(0, 0.32 + 0.45 * Math.sin(t * 21.0) + 0.23 * Math.sin(t * 34.5))
            : 0;
          mouthOpen += (targetMouth - mouthOpen) * Math.min(1, dt * 18.0);

          // Blush interpolation
          const expr = stateRef.current.expression;
          const targetBlush =
            expr === "傲娇脸红" || now < stateRef.current.blushBoostUntil
              ? 1.0
              : expr === "满意微笑"
                ? 0.45
                : 0.08;
          blushLevel += (targetBlush - blushLevel) * Math.min(1, dt * 5.0);

          // Render dynamic face & sub-upload to WebGL texture
          renderFace(expr);
          syncSize();

          gl.bindTexture(gl.TEXTURE_2D, tex);
          gl.texSubImage2D(gl.TEXTURE_2D, 0, FX0, FY0, gl.RGBA, gl.UNSIGNED_BYTE, faceCanvas);

          gl.clearColor(0, 0, 0, 0);
          gl.clear(gl.COLOR_BUFFER_BIT);

          gl.uniform1f(uAspectStage, canvas.width / Math.max(1, canvas.height));
          gl.uniform1f(uBreath, Math.sin(t * 1.85));
          gl.uniform1f(uHeadX, headX);
          gl.uniform1f(uHeadY, headY);
          gl.uniform1f(uHeadZ, headZ);
          gl.uniform1f(uTailSwing, tailPos);
          gl.uniform1f(uTailWave, Math.min(1.5, Math.abs(tailVel) * 2.5));
          gl.uniform1f(uBounce, stateRef.current.bouncePos);
          gl.uniform1f(uTime, t);

          gl.drawElements(gl.TRIANGLES, indices.length, gl.UNSIGNED_SHORT, 0);
          raf = requestAnimationFrame(tick);
        };

        setLoaded(true);
        onReady?.([...MAID_EXPRESSIONS]);
        raf = requestAnimationFrame(tick);
      })
      .catch(() => {
        if (alive) setLoaded(true);
      });

    return () => {
      alive = false;
      cancelAnimationFrame(raf);
      window.removeEventListener("pointermove", onPointerMove);
    };
  }, []);

  function handleClick(e: React.MouseEvent<HTMLCanvasElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    const ry = (e.clientY - rect.top) / Math.max(1, rect.height);
    if (ry < 0.48) {
      stateRef.current.bounceVel = 1.25;
      stateRef.current.tailImpulse = 0.55;
      stateRef.current.blushBoostUntil = performance.now() + 3800;
      flashHeart();
      onTap?.("Head");
    } else {
      stateRef.current.bounceVel = 0.7;
      stateRef.current.tailImpulse = -0.4;
      flashSigh();
      onTap?.("Body");
    }
  }

  return (
    <div className="relative h-full w-full select-none">
      <canvas
        ref={canvasRef}
        onClick={handleClick}
        aria-label="白银女仆 WebGL 互动模型"
        className="h-full w-full cursor-pointer drop-shadow-[0_14px_24px_rgba(22,36,61,0.16)]"
      />
      {/* Manhwa sigh cloud particle (homage to reference panels) */}
      {showSigh && (
        <span
          aria-hidden="true"
          className="pointer-events-none absolute top-14 left-4 animate-bounce rounded-full border border-ink/70 bg-white/95 px-2 py-0.5 text-[11px] font-medium text-ink shadow-xs"
          style={{ animationDuration: "1.4s" }}
        >
          ☁ 哈啊…
        </span>
      )}
      {/* Shy head-pat sparkle particle */}
      {showHeart && (
        <span
          aria-hidden="true"
          className="pointer-events-none absolute top-7 right-10 animate-ping text-sm text-rose-400"
          style={{ animationDuration: "1.0s" }}
        >
          ✦
        </span>
      )}
      {!loaded && (
        <div className="pointer-events-none absolute inset-0 grid place-items-center">
          <span className="rounded-full border border-hairline bg-surface/90 px-3 py-1.5 text-xs text-ink-muted shadow-card backdrop-blur-sm">
            正在装载白银女仆模型…
          </span>
        </div>
      )}
    </div>
  );
}
