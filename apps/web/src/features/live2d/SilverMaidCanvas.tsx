import { useEffect, useRef, useState } from "react";
import type { Live2DMood } from "./live2dBus";
import {
  BONE,
  BONE_COUNT,
  BONE_DEFS,
  IMG_AR,
  TEX_H,
  TEX_W,
  applySkinning,
  buildFullBodyMesh,
  createPoseState,
  createSolvedSkeleton,
  solveSkeleton,
  type MaidActionId,
} from "./maidSkeleton";

const BASE = (import.meta.env.BASE_URL || "/").replace(/\/?$/, "/");
const ASSET_DIR = `${BASE}live2d/SilverMaid/`;

// Exact face sub-rect on 848x1264 updated dynamically via texSubImage2D
const FX0 = 344;
const FY0 = 196;
const FW = 166;
const FH = 88;

// Exact facial landmarks on 848x1264 (verified from fullbody_face_grid.png)
const EYE_L = { cx: 387, cy: 228 };
const EYE_R = { cx: 464, cy: 228 };
const MOUTH = { cx: 427, cy: 267 };

const SCLERA_L: [number, number][] = [
  [360, 221], [373, 217], [392, 219], [404, 229],
  [397, 240], [382, 242], [367, 237], [360, 228],
];
const SCLERA_R: [number, number][] = [
  [447, 229], [459, 219], [478, 217], [491, 221],
  [490, 228], [484, 237], [469, 242], [454, 240],
];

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
  action?: MaidActionId;
  viewMode?: "full" | "half";
  showBones?: boolean;
  motionSeq: number;
  speakSeq: number;
  speakMs: number;
  onTap?: (area: string) => void;
  onReady?: (expressions: string[]) => void;
};

const VERT_SRC = `
attribute vec2 aPos;
attribute vec2 aUv;
varying vec2 vUv;

uniform float uAspectStage;
uniform float uCropY0;
uniform float uCropY1;
uniform float uCenterX;

void main() {
  vUv = aUv;
  float visH = max(0.01, uCropY1 - uCropY0);
  float nx = ((aPos.x - uCenterX) / (visH * uAspectStage)) * 2.0 * 0.96;
  float ny = 1.0 - ((aPos.y - uCropY0) / visH) * 2.0;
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
  action = "idle",
  viewMode = "full",
  showBones = false,
  motionSeq,
  speakSeq,
  speakMs,
  onTap,
  onReady,
}: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const boneCanvasRef = useRef<HTMLCanvasElement | null>(null);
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
    action,
    viewMode,
    showBones,
    speakUntil: 0,
    actionBoostUntil: 0,
    actionBoostId: "idle" as MaidActionId,
    bounceVel: 0,
    bouncePos: 0,
    tailImpulse: 0,
    shyUntil: 0,
  });

  useEffect(() => {
    stateRef.current.mood = mood;
    stateRef.current.expression = resolveExpression(mood, expressionOverride);
    if (mood === "alert") flashSigh();
    if (mood === "shy") {
      stateRef.current.shyUntil = performance.now() + 3600;
      flashHeart();
    }
    if (mood === "done") {
      stateRef.current.actionBoostId = "wave";
      stateRef.current.actionBoostUntil = performance.now() + 2600;
    } else if (mood === "confirm") {
      stateRef.current.actionBoostId = "bow";
      stateRef.current.actionBoostUntil = performance.now() + 2400;
    }
  }, [mood, expressionOverride]);

  useEffect(() => {
    stateRef.current.action = action;
  }, [action]);

  useEffect(() => {
    stateRef.current.viewMode = viewMode;
  }, [viewMode]);

  useEffect(() => {
    stateRef.current.showBones = showBones;
  }, [showBones]);

  useEffect(() => {
    if (motionSeq === 0) return;
    stateRef.current.bounceVel = 0.85;
    stateRef.current.tailImpulse = (Math.random() > 0.5 ? 1 : -1) * 0.6;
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

    const pointer = { x: 0, y: 0, vx: 0, lastX: 0 };
    const onPointerMove = (e: PointerEvent) => {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width) return;
      const cx = rect.left + rect.width * 0.5;
      const cy = rect.top + rect.height * 0.24;
      const nx = Math.max(-1, Math.min(1, (e.clientX - cx) / 520));
      const ny = Math.max(-1, Math.min(1, (e.clientY - cy) / 380));
      pointer.vx = Math.max(-2, Math.min(2, (nx - pointer.lastX) * 14));
      pointer.lastX = nx;
      pointer.x = nx;
      pointer.y = ny;
    };
    window.addEventListener("pointermove", onPointerMove, { passive: true });

    const ASSET_VER = "?v=fb2";
    Promise.all([
      loadImg(ASSET_DIR + "base.png" + ASSET_VER),
      loadImg(ASSET_DIR + "face_frame.png" + ASSET_VER),
      loadImg(ASSET_DIR + "face_smile.png" + ASSET_VER),
      loadImg(ASSET_DIR + "face_shy.png" + ASSET_VER),
      loadImg(ASSET_DIR + "face_blink.png" + ASSET_VER),
      loadImg(ASSET_DIR + "iris_l.png" + ASSET_VER),
      loadImg(ASSET_DIR + "iris_r.png" + ASSET_VER),
    ])
      .then(([baseImg, frameImg, smileImg, shyImg, blinkImg, irisL, irisR]) => {
        if (!alive) return;

        // Offscreen 2D canvas for crisp layered expression compositing (166 x 88)
        const faceCanvas = document.createElement("canvas");
        faceCanvas.width = FW;
        faceCanvas.height = FH;
        const fctx = faceCanvas.getContext("2d")!;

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

        // Build 22-bone full-body skinned mesh (46 x 68 = 3,243 vertices)
        const mesh = buildFullBodyMesh(46, 68);
        const pose = createPoseState();
        const skel = createSolvedSkeleton();

        const posVbo = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, posVbo);
        gl.bufferData(gl.ARRAY_BUFFER, mesh.isoPos, gl.DYNAMIC_DRAW);
        const aPos = gl.getAttribLocation(prog, "aPos");
        gl.enableVertexAttribArray(aPos);
        gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

        const uvVbo = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, uvVbo);
        gl.bufferData(gl.ARRAY_BUFFER, mesh.uvs, gl.STATIC_DRAW);
        const aUv = gl.getAttribLocation(prog, "aUv");
        gl.enableVertexAttribArray(aUv);
        gl.vertexAttribPointer(aUv, 2, gl.FLOAT, false, 0, 0);

        const ibo = gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, mesh.indices, gl.STATIC_DRAW);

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
        const uCropY0 = gl.getUniformLocation(prog, "uCropY0");
        const uCropY1 = gl.getUniformLocation(prog, "uCropY1");
        const uCenterX = gl.getUniformLocation(prog, "uCenterX");

        // Smooth animation & physics state
        let headX = 0;
        let headY = 0;
        let gazeX = 0;
        let gazeY = 0;
        // 3-link cascading ponytail spring chain
        const tailPos = [0, 0, 0];
        const tailVel = [0, 0, 0];
        // Smooth camera zoom (full body vs half-body closeup)
        let cropY0 = 0.025;
        let cropY1 = 0.995;
        // Smooth action blend weights
        const actionBlend = { bow: 0, wave: 0, focus: 0 };
        // Smooth expression crossfade weights
        let smileW = 0;
        let shyW = 0;
        let glareW = 0;
        let mouthOpen = 0;
        let blink = 0;
        let nextBlinkAt = performance.now() + 2600;
        let blinkPhase = -1;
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
          const bCanvas = boneCanvasRef.current;
          if (bCanvas && (bCanvas.width !== w || bCanvas.height !== h)) {
            bCanvas.width = w;
            bCanvas.height = h;
          }
        };

        const clipPoly = (pts: [number, number][]) => {
          fctx.beginPath();
          for (let i = 0; i < pts.length; i++) {
            const x = pts[i][0] - FX0;
            const y = pts[i][1] - FY0;
            if (i === 0) fctx.moveTo(x, y);
            else fctx.lineTo(x, y);
          }
          fctx.closePath();
          fctx.clip();
        };

        const renderFace = () => {
          fctx.clearRect(0, 0, FW, FH);
          // 1. Clean sclera + clean skin face base
          fctx.drawImage(baseImg, FX0, FY0, FW, FH, 0, 0, FW, FH);

          // 2. Live mouse-tracking hand-drawn silver dragon-slit irises
          if (smileW < 0.96 && blink < 0.92) {
            const gx = gazeX * 5.2;
            const gy = gazeY * 2.4;
            const drawIris = (img: HTMLImageElement, eye: typeof EYE_L, poly: [number, number][]) => {
              fctx.save();
              clipPoly(poly);
              const dx = eye.cx - FX0 - img.width * 0.5 + gx;
              const dy = eye.cy - FY0 - img.height * 0.5 + gy;
              fctx.drawImage(img, dx, dy);
              fctx.restore();
            };
            drawIris(irisL, EYE_L, SCLERA_L);
            drawIris(irisR, EYE_R, SCLERA_R);
          }

          // 3. Original crisp black lashes & silver bangs foreground frame
          fctx.drawImage(frameImg, 0, 0);

          // 4. Hand-drawn natural auto-blink (uses real Korean manhwa curved lashes from face_blink.png!)
          if (blink > 0.02 && smileW < 0.85) {
            fctx.save();
            fctx.globalAlpha = Math.min(1, blink * (1 - smileW));
            fctx.drawImage(blinkImg, 0, 0);
            fctx.restore();
          }

          // 5. Hand-drawn Shy Blush expression patch (zero distortion!)
          if (shyW > 0.01) {
            fctx.save();
            fctx.globalAlpha = shyW;
            fctx.drawImage(shyImg, 0, 0);
            fctx.restore();
          }

          // 6. Hand-drawn Happy Smile expression patch (100% authentic artist art!)
          if (smileW > 0.01) {
            fctx.save();
            fctx.globalAlpha = smileW;
            fctx.drawImage(smileImg, 0, 0);
            fctx.restore();
          }

          // 7. Cool manhwa stern upper-brow gloom gradient for 叹气警报
          if (glareW > 0.01) {
            const g = fctx.createLinearGradient(0, 4, 0, 48);
            g.addColorStop(0, `rgba(28, 36, 58, ${0.28 * glareW})`);
            g.addColorStop(1, "rgba(28, 36, 58, 0)");
            fctx.fillStyle = g;
            fctx.fillRect(14, 4, FW - 28, 44);
          }

          // 8. Delicate cel-shaded mouth (idle neutral line or smooth speaking lip-sync)
          const mx = MOUTH.cx - FX0;
          const my = MOUTH.cy - FY0;
          fctx.lineCap = "round";
          if (mouthOpen > 0.1) {
            // Softly cover static closed smile/shy mouth when speaking
            if (smileW > 0.25 || shyW > 0.25) {
              fctx.fillStyle = "#faf1f3";
              fctx.beginPath();
              fctx.ellipse(mx, my, 12, 6, 0, 0, Math.PI * 2);
              fctx.fill();
            }
            const mw = 4.2 + mouthOpen * 3.4;
            const mh = 1.6 + mouthOpen * 4.4;
            fctx.fillStyle = "#e08898";
            fctx.beginPath();
            fctx.ellipse(mx, my + mh * 0.15, mw, mh, 0, 0, Math.PI * 2);
            fctx.fill();
            fctx.fillStyle = "#b85c6e";
            fctx.beginPath();
            fctx.ellipse(mx, my - mh * 0.12, mw * 0.82, mh * 0.45, 0, 0, Math.PI * 2);
            fctx.fill();
            fctx.strokeStyle = "#2b2024";
            fctx.lineWidth = 1.4;
            fctx.beginPath();
            fctx.ellipse(mx, my + mh * 0.15, mw, mh, 0, 0, Math.PI * 2);
            fctx.stroke();
          } else if (smileW < 0.35 && shyW < 0.35) {
            // Crisp original cool tiny neutral line
            fctx.strokeStyle = "#2b2024";
            fctx.lineWidth = 1.5;
            fctx.beginPath();
            if (glareW > 0.4) {
              fctx.moveTo(mx - 6, my + 1);
              fctx.quadraticCurveTo(mx, my - 1.8, mx + 6, my + 1);
            } else {
              fctx.moveTo(mx - 6, my);
              fctx.lineTo(mx + 6, my);
            }
            fctx.stroke();
          }
        };

        const renderSkeletonOverlay = (aspectStage: number, centerX: number) => {
          const bCanvas = boneCanvasRef.current;
          if (!bCanvas) return;
          const bctx = bCanvas.getContext("2d");
          if (!bctx) return;
          bctx.clearRect(0, 0, bCanvas.width, bCanvas.height);
          if (!stateRef.current.showBones) return;

          const visH = Math.max(0.01, cropY1 - cropY0);
          const toScreen = (ix: number, iy: number): [number, number] => {
            const nx = ((ix - centerX) / (visH * aspectStage)) * 2.0 * 0.96;
            const ny = 1.0 - ((iy - cropY0) / visH) * 2.0;
            return [(nx * 0.5 + 0.5) * bCanvas.width, (0.5 - ny * 0.5) * bCanvas.height];
          };

          bctx.save();
          bctx.lineCap = "round";
          // Draw parent -> child bones
          for (let i = 0; i < BONE_COUNT; i++) {
            const p = BONE_DEFS[i].parent;
            if (p < 0) continue;
            const [x0, y0] = toScreen(skel.wx[p], skel.wy[p]);
            const [x1, y1] = toScreen(skel.wx[i], skel.wy[i]);
            bctx.strokeStyle = "rgba(30, 125, 255, 0.85)";
            bctx.lineWidth = 2.6;
            bctx.beginPath();
            bctx.moveTo(x0, y0);
            bctx.lineTo(x1, y1);
            bctx.stroke();
          }
          // Draw 22 joint nodes
          for (let i = 0; i < BONE_COUNT; i++) {
            const [x, y] = toScreen(skel.wx[i], skel.wy[i]);
            bctx.fillStyle = i === BONE.PELVIS ? "#ff4d79" : "#ffffff";
            bctx.strokeStyle = "#1e7dff";
            bctx.lineWidth = 2.2;
            bctx.beginPath();
            bctx.arc(x, y, i === BONE.PELVIS ? 5.2 : 3.8, 0, Math.PI * 2);
            bctx.fill();
            bctx.stroke();
          }
          bctx.restore();
        };

        const tick = (now: number) => {
          if (!alive) return;
          const dt = Math.min(0.05, Math.max(0.004, (now - lastTs) / 1000));
          lastTs = now;
          const t = now / 1000;

          // Smooth pointer tracking
          headX += (pointer.x - headX) * Math.min(1, dt * 6.5);
          headY += (pointer.y - headY) * Math.min(1, dt * 6.5);
          gazeX += (pointer.x - gazeX) * Math.min(1, dt * 11.5);
          gazeY += (pointer.y - gazeY) * Math.min(1, dt * 11.5);

          // Smooth Full-Body vs Half-Body camera framing
          const targetY0 = stateRef.current.viewMode === "half" ? 0.03 : 0.02;
          const targetY1 = stateRef.current.viewMode === "half" ? 0.56 : 0.99;
          cropY0 += (targetY0 - cropY0) * Math.min(1, dt * 7.5);
          cropY1 += (targetY1 - cropY1) * Math.min(1, dt * 7.5);

          // Active choreographed action blending
          const activeAction: MaidActionId =
            now < stateRef.current.actionBoostUntil
              ? stateRef.current.actionBoostId
              : stateRef.current.action;
          const lerpRate = Math.min(1, dt * 5.5);
          actionBlend.bow += ((activeAction === "bow" ? 1 : 0) - actionBlend.bow) * lerpRate;
          actionBlend.wave += ((activeAction === "wave" ? 1 : 0) - actionBlend.wave) * lerpRate;
          actionBlend.focus += ((activeAction === "focus" ? 1 : 0) - actionBlend.focus) * lerpRate;

          // Touch bounce spring
          const bForce = -52.0 * stateRef.current.bouncePos - 8.8 * stateRef.current.bounceVel;
          stateRef.current.bounceVel += bForce * dt;
          stateRef.current.bouncePos += stateRef.current.bounceVel * dt;

          // 3-link cascading spring-damper physics for the high side ponytail
          const baseImp = stateRef.current.tailImpulse + pointer.vx * 0.14;
          stateRef.current.tailImpulse *= 0.84;
          pointer.vx *= 0.85;
          const drive0 = -headX * 0.24 - Math.sin(t * 1.1) * 0.03 + baseImp * 0.35 + actionBlend.bow * 0.16;
          for (let link = 0; link < 3; link++) {
            const target = link === 0 ? drive0 : tailPos[link - 1] * 0.85;
            const k = 26 - link * 5;
            const d = 4.6 - link * 0.6;
            const f = -k * (tailPos[link] - target) - d * tailVel[link];
            tailVel[link] += f * dt;
            tailPos[link] += tailVel[link] * dt;
            tailPos[link] = Math.max(-0.28, Math.min(0.28, tailPos[link]));
          }

          // Reset & evaluate 22-bone hierarchical pose
          pose.rot.fill(0);
          pose.tx.fill(0);
          pose.ty.fill(0);
          pose.sx.fill(1);
          pose.sy.fill(1);

          const breath = Math.sin(t * 1.85);
          const sway = Math.sin(t * 0.92);
          const bow = actionBlend.bow;
          const wave = actionBlend.wave;
          const focus = actionBlend.focus;

          // Pelvis & torso breathing + weight shift + curtsy dip
          pose.tx[BONE.PELVIS] = sway * 0.0055 * (1 - bow * 0.5);
          pose.ty[BONE.PELVIS] =
            breath * 0.0022 + bow * 0.022 + stateRef.current.bouncePos * 0.012;
          pose.rot[BONE.PELVIS] = sway * 0.014;

          pose.rot[BONE.WAIST] = -sway * 0.018 + headX * 0.022 + bow * 0.04;
          pose.sy[BONE.CHEST] = 1 + breath * 0.011;
          pose.sx[BONE.CHEST] = 1 + breath * 0.008;
          pose.ty[BONE.CHEST] = -breath * 0.0028 + bow * 0.006;
          pose.rot[BONE.CHEST] = headX * 0.024 - wave * 0.035;

          // Neck & Head tracking mouse + curtsy bow nod
          pose.rot[BONE.NECK] = headX * 0.035;
          pose.rot[BONE.HEAD] =
            headX * 0.075 + Math.sin(t * 1.1) * 0.014 + wave * 0.06 - bow * 0.03;
          pose.ty[BONE.HEAD] =
            headY * 0.006 + bow * 0.012 + stateRef.current.bouncePos * 0.008;

          // 3-link high side ponytail spring chain
          pose.rot[BONE.TAIL_1] = tailPos[0];
          pose.rot[BONE.TAIL_2] = tailPos[1] * 0.9 + Math.sin(t * 2.2 - 1.0) * 0.025;
          pose.rot[BONE.TAIL_3] = tailPos[2] * 0.95 + Math.sin(t * 2.2 - 2.1) * 0.04;

          // Left Arm (3 articulated joints: shoulder -> elbow -> wrist)
          pose.rot[BONE.SHOULDER_L] =
            -0.02 + breath * 0.028 + sway * 0.02 + bow * 0.14 - focus * 0.05;
          pose.rot[BONE.ELBOW_L] =
            -0.03 - breath * 0.024 - bow * 0.18 + focus * 0.08;
          pose.rot[BONE.WRIST_L] =
            Math.sin(t * 1.6) * 0.04 + bow * 0.14;

          // Right Arm (3 articulated joints: smooth refined greeting wave / curtsy / breathing)
          const waveOsc = Math.sin(t * 5.8);
          pose.rot[BONE.SHOULDER_R] =
            0.02 - breath * 0.024 + sway * 0.018 - bow * 0.1 - wave * 0.12 + focus * 0.04;
          pose.rot[BONE.ELBOW_R] =
            0.02 + breath * 0.02 + bow * 0.12 - wave * (0.14 + waveOsc * 0.05) - focus * 0.06;
          pose.rot[BONE.WRIST_R] =
            -Math.sin(t * 1.6 + 0.8) * 0.035 - bow * 0.1 - wave * (waveOsc * 0.18);

          // Flowing Victorian maid skirt wings
          pose.rot[BONE.SKIRT_L] = -sway * 0.032 + bow * 0.095 - tailPos[0] * 0.08;
          pose.rot[BONE.SKIRT_R] = -sway * 0.032 - bow * 0.095 - tailPos[0] * 0.08;

          // Left & Right Legs (subtle hip/knee curtsy flex + grounded ankles so shoes stay planted!)
          pose.rot[BONE.HIP_L] = -sway * 0.012 + bow * 0.045;
          pose.rot[BONE.KNEE_L] = sway * 0.012 - bow * 0.085;
          pose.rot[BONE.ANKLE_L] = bow * 0.04;

          pose.rot[BONE.HIP_R] = -sway * 0.012 - bow * 0.045;
          pose.rot[BONE.KNEE_R] = sway * 0.012 + bow * 0.085;
          pose.rot[BONE.ANKLE_R] = -bow * 0.04;

          // Solve 22-bone FK & apply 4-bone Linear Blend Skinning to 3,243 mesh vertices
          solveSkeleton(pose, skel);
          applySkinning(mesh, skel, headX, headY);

          // Organic auto-blinking
          if (blinkPhase < 0 && now >= nextBlinkAt) blinkPhase = 0;
          if (blinkPhase >= 0) {
            blinkPhase += dt / 0.16;
            if (blinkPhase >= 1) {
              blink = 0;
              blinkPhase = -1;
              nextBlinkAt = now + 2600 + Math.random() * 2900;
            } else {
              blink = blinkPhase < 0.42 ? blinkPhase / 0.42 : (1 - blinkPhase) / 0.58;
            }
          }

          // Speaking lip-sync rhythm
          const speaking = now < stateRef.current.speakUntil;
          const targetMouth = speaking
            ? Math.max(0, 0.3 + 0.46 * Math.sin(t * 21.0) + 0.24 * Math.sin(t * 34.5))
            : 0;
          mouthOpen += (targetMouth - mouthOpen) * Math.min(1, dt * 18.0);

          // Smooth expression crossfade
          const expr = stateRef.current.expression;
          const tSmile = expr === "满意微笑" ? 1 : 0;
          const tShy = expr === "傲娇脸红" || now < stateRef.current.shyUntil ? 1 : 0;
          const tGlare = expr === "叹气警报" ? 1 : 0;
          const eLerp = Math.min(1, dt * 9.0);
          smileW += (tSmile - smileW) * eLerp;
          shyW += (tShy - shyW) * eLerp;
          glareW += (tGlare - glareW) * eLerp;

          // Render layered face & update WebGL texture + deformed mesh VBO
          renderFace();
          syncSize();

          gl.bindTexture(gl.TEXTURE_2D, tex);
          gl.texSubImage2D(gl.TEXTURE_2D, 0, FX0, FY0, gl.RGBA, gl.UNSIGNED_BYTE, faceCanvas);

          gl.bindBuffer(gl.ARRAY_BUFFER, posVbo);
          gl.bufferSubData(gl.ARRAY_BUFFER, 0, mesh.deformedIso);

          gl.clearColor(0, 0, 0, 0);
          gl.clear(gl.COLOR_BUFFER_BIT);

          const aspectStage = canvas.width / Math.max(1, canvas.height);
          const centerX = 0.502 * IMG_AR;
          gl.uniform1f(uAspectStage, aspectStage);
          gl.uniform1f(uCropY0, cropY0);
          gl.uniform1f(uCropY1, cropY1);
          gl.uniform1f(uCenterX, centerX);

          gl.drawElements(gl.TRIANGLES, mesh.indices.length, gl.UNSIGNED_SHORT, 0);
          renderSkeletonOverlay(aspectStage, centerX);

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
    const headCutoff = viewMode === "half" ? 0.52 : 0.30;
    if (ry < headCutoff) {
      stateRef.current.bounceVel = 1.15;
      stateRef.current.tailImpulse = 0.65;
      stateRef.current.shyUntil = performance.now() + 3600;
      flashHeart();
      onTap?.("Head");
    } else {
      stateRef.current.bounceVel = 0.65;
      stateRef.current.tailImpulse = -0.45;
      flashSigh();
      onTap?.("Body");
    }
  }

  // Silence unused constant lint while documenting exact canvas scale
  void TEX_W;
  void TEX_H;

  return (
    <div className="relative h-full w-full select-none">
      <canvas
        ref={canvasRef}
        onClick={handleClick}
        aria-label="白银女仆全关节骨骼模型"
        className="h-full w-full cursor-pointer drop-shadow-[0_14px_24px_rgba(22,36,61,0.16)]"
      />
      <canvas
        ref={boneCanvasRef}
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 h-full w-full"
      />
      {showSigh && (
        <span
          aria-hidden="true"
          className="pointer-events-none absolute top-10 left-4 animate-bounce rounded-full border border-ink/70 bg-white/95 px-2 py-0.5 text-[11px] font-medium text-ink shadow-xs"
          style={{ animationDuration: "1.4s" }}
        >
          ☁ 哈啊…
        </span>
      )}
      {showHeart && (
        <span
          aria-hidden="true"
          className="pointer-events-none absolute top-6 right-10 animate-ping text-sm text-rose-400"
          style={{ animationDuration: "1.0s" }}
        >
          ✦
        </span>
      )}
      {!loaded && (
        <div className="pointer-events-none absolute inset-0 grid place-items-center">
          <span className="rounded-full border border-hairline bg-surface/90 px-3 py-1.5 text-xs text-ink-muted shadow-card backdrop-blur-sm">
            正在装载 22 骨骼全身模型…
          </span>
        </div>
      )}
    </div>
  );
}
