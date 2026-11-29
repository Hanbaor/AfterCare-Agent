export const TEX_W = 848;
export const TEX_H = 1264;
export const IMG_AR = TEX_W / TEX_H; // ~0.670886

export const BONE_COUNT = 22;

export const BONE = {
  PELVIS: 0,
  WAIST: 1,
  CHEST: 2,
  NECK: 3,
  HEAD: 4,
  TAIL_1: 5,
  TAIL_2: 6,
  TAIL_3: 7,
  SHOULDER_L: 8,
  ELBOW_L: 9,
  WRIST_L: 10,
  SHOULDER_R: 11,
  ELBOW_R: 12,
  WRIST_R: 13,
  SKIRT_L: 14,
  SKIRT_R: 15,
  HIP_L: 16,
  KNEE_L: 17,
  ANKLE_L: 18,
  HIP_R: 19,
  KNEE_R: 20,
  ANKLE_R: 21,
} as const;

export type BoneDef = {
  id: number;
  name: string;
  parent: number;
  /** Normalized UV pivot (0..1) on 848x1264 full-body A-pose */
  u: number;
  v: number;
};

/** 22-bone hierarchical humanoid + maid cloth/ponytail skeleton mapped to fullbody_grid.png */
export const BONE_DEFS: BoneDef[] = [
  { id: 0, name: "pelvis", parent: -1, u: 0.502, v: 0.443 },
  { id: 1, name: "waist", parent: 0, u: 0.502, v: 0.400 },
  { id: 2, name: "chest", parent: 1, u: 0.502, v: 0.312 },
  { id: 3, name: "neck", parent: 2, u: 0.502, v: 0.242 },
  { id: 4, name: "head", parent: 3, u: 0.502, v: 0.210 },

  // 3-link high side-ponytail spring chain
  { id: 5, name: "tail_1", parent: 4, u: 0.610, v: 0.105 },
  { id: 6, name: "tail_2", parent: 5, u: 0.662, v: 0.245 },
  { id: 7, name: "tail_3", parent: 6, u: 0.706, v: 0.420 },

  // 3-joint Left Arm (viewer left)
  { id: 8, name: "shoulder_l", parent: 2, u: 0.372, v: 0.296 },
  { id: 9, name: "elbow_l", parent: 8, u: 0.335, v: 0.392 },
  { id: 10, name: "wrist_l", parent: 9, u: 0.275, v: 0.482 },

  // 3-joint Right Arm (viewer right)
  { id: 11, name: "shoulder_r", parent: 2, u: 0.632, v: 0.296 },
  { id: 12, name: "elbow_r", parent: 11, u: 0.670, v: 0.392 },
  { id: 13, name: "wrist_r", parent: 12, u: 0.730, v: 0.482 },

  // Victorian high-low maid skirt physics wings
  { id: 14, name: "skirt_l", parent: 0, u: 0.388, v: 0.545 },
  { id: 15, name: "skirt_r", parent: 0, u: 0.615, v: 0.545 },

  // 3-joint Left Leg (thigh -> knee -> ankle/shoe)
  { id: 16, name: "hip_l", parent: 0, u: 0.443, v: 0.590 },
  { id: 17, name: "knee_l", parent: 16, u: 0.443, v: 0.732 },
  { id: 18, name: "ankle_l", parent: 17, u: 0.438, v: 0.905 },

  // 3-joint Right Leg (thigh -> knee -> ankle/shoe)
  { id: 19, name: "hip_r", parent: 0, u: 0.564, v: 0.590 },
  { id: 20, name: "knee_r", parent: 19, u: 0.564, v: 0.732 },
  { id: 21, name: "ankle_r", parent: 20, u: 0.568, v: 0.905 },
];

export type PoseState = {
  rot: Float32Array;
  tx: Float32Array;
  ty: Float32Array;
  sx: Float32Array;
  sy: Float32Array;
};

export function createPoseState(): PoseState {
  const sx = new Float32Array(BONE_COUNT);
  const sy = new Float32Array(BONE_COUNT);
  sx.fill(1);
  sy.fill(1);
  return {
    rot: new Float32Array(BONE_COUNT),
    tx: new Float32Array(BONE_COUNT),
    ty: new Float32Array(BONE_COUNT),
    sx,
    sy,
  };
}

export type SolvedSkeleton = {
  /** World joint positions in isotropic space (x in 0..IMG_AR, y in 0..1) */
  wx: Float32Array;
  wy: Float32Array;
  /** Skinning 2x3 affine matrix per bone: [m00, m01, m02, m10, m11, m12] */
  skin: Float32Array;
};

export function createSolvedSkeleton(): SolvedSkeleton {
  return {
    wx: new Float32Array(BONE_COUNT),
    wy: new Float32Array(BONE_COUNT),
    skin: new Float32Array(BONE_COUNT * 6),
  };
}

/** Hierarchical Forward Kinematics solver in isotropic space (zero distortion on limb rotations). */
export function solveSkeleton(pose: PoseState, out: SolvedSkeleton): void {
  const wA = new Float32Array(BONE_COUNT);
  const wB = new Float32Array(BONE_COUNT);
  const wC = new Float32Array(BONE_COUNT);
  const wD = new Float32Array(BONE_COUNT);

  for (let i = 0; i < BONE_COUNT; i++) {
    const def = BONE_DEFS[i];
    const bx = def.u * IMG_AR;
    const by = def.v;
    const cr = Math.cos(pose.rot[i]);
    const sr = Math.sin(pose.rot[i]);
    const lA = cr * pose.sx[i];
    const lB = -sr * pose.sy[i];
    const lC = sr * pose.sx[i];
    const lD = cr * pose.sy[i];

    if (def.parent < 0) {
      wA[i] = lA;
      wB[i] = lB;
      wC[i] = lC;
      wD[i] = lD;
      out.wx[i] = bx + pose.tx[i];
      out.wy[i] = by + pose.ty[i];
    } else {
      const p = def.parent;
      const pDef = BONE_DEFS[p];
      const lx = bx - pDef.u * IMG_AR + pose.tx[i];
      const ly = by - pDef.v + pose.ty[i];
      out.wx[i] = wA[p] * lx + wB[p] * ly + out.wx[p];
      out.wy[i] = wC[p] * lx + wD[p] * ly + out.wy[p];
      wA[i] = wA[p] * lA + wB[p] * lC;
      wB[i] = wA[p] * lB + wB[p] * lD;
      wC[i] = wC[p] * lA + wD[p] * lC;
      wD[i] = wC[p] * lB + wD[p] * lD;
    }

    // Skinning matrix maps bind-pose point P -> W_i * (P - B_i) + T_i
    const k = i * 6;
    out.skin[k + 0] = wA[i];
    out.skin[k + 1] = wB[i];
    out.skin[k + 2] = out.wx[i] - (wA[i] * bx + wB[i] * by);
    out.skin[k + 3] = wC[i];
    out.skin[k + 4] = wD[i];
    out.skin[k + 5] = out.wy[i] - (wC[i] * bx + wD[i] * by);
  }
}

export type SkinnedMesh = {
  vertCount: number;
  uvs: Float32Array;
  isoPos: Float32Array;
  boneIdx: Uint8Array; // 4 per vertex
  boneWgt: Float32Array; // 4 per vertex
  indices: Uint16Array;
  deformedIso: Float32Array; // scratch output buffer
};

function clamp01(x: number): number {
  return x < 0 ? 0 : x > 1 ? 1 : x;
}

function sstep(a: number, b: number, x: number): number {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
}

/** Distance from point (px,py) to line segment (ax,ay)-(bx,by), plus projection t in [0,1]. */
function distToSeg(px: number, py: number, ax: number, ay: number, bx: number, by: number): [number, number] {
  const abx = bx - ax;
  const aby = by - ay;
  const len2 = abx * abx + aby * aby + 1e-9;
  const t = clamp01(((px - ax) * abx + (py - ay) * aby) / len2);
  const dx = px - (ax + abx * t);
  const dy = py - (ay + aby * t);
  return [Math.hypot(dx, dy), t];
}

/** Build a dense 46x68 full-body skinned triangular mesh with anatomical bone weights. */
export function buildFullBodyMesh(cols = 46, rows = 68): SkinnedMesh {
  const vertCount = (cols + 1) * (rows + 1);
  const uvs = new Float32Array(vertCount * 2);
  const isoPos = new Float32Array(vertCount * 2);
  const boneIdx = new Uint8Array(vertCount * 4);
  const boneWgt = new Float32Array(vertCount * 4);
  const indices = new Uint16Array(cols * rows * 6);

  const weights = new Float32Array(BONE_COUNT);

  const addW = (b: number, w: number) => {
    if (w > 0) weights[b] += w;
  };

  let vi = 0;
  for (let r = 0; r <= rows; r++) {
    const v = r / rows;
    for (let c = 0; c <= cols; c++) {
      const u = c / cols;
      uvs[vi * 2] = u;
      uvs[vi * 2 + 1] = v;
      isoPos[vi * 2] = u * IMG_AR;
      isoPos[vi * 2 + 1] = v;

      weights.fill(0);

      // Compute clean anatomical region membership on the 848x1264 A-pose layout
      // 1. High side ponytail (right side above/behind shoulder: u > 0.585, v < 0.54)
      const tailZone =
        sstep(0.58, 0.625, u) *
        sstep(0.06, 0.12, v) *
        (1 - sstep(0.49, 0.56, v)) *
        // Exclude right forearm/hand below v=0.35 where arm runs further left/down
        (1 - sstep(0.28, 0.34, v) * (1 - sstep(0.66, 0.72, u)));

      // 2. Left arm (clean A-pose capsule outside torso: shoulder_l -> elbow_l -> wrist_l -> hand tip)
      const px = u * IMG_AR;
      const py = v;
      const [dArmL1, tArmL1] = distToSeg(px, py, 0.372 * IMG_AR, 0.296, 0.335 * IMG_AR, 0.392);
      const [dArmL2, tArmL2] = distToSeg(px, py, 0.335 * IMG_AR, 0.392, 0.275 * IMG_AR, 0.482);
      const [dArmL3] = distToSeg(px, py, 0.275 * IMG_AR, 0.482, 0.235 * IMG_AR, 0.578);
      // Torso boundary on left side slopes from u=0.39 at shoulder to u=0.37 at waist, skirt flares below v=0.50
      const torsoLeftEdge = v < 0.48 ? 0.392 - (v - 0.30) * 0.08 : 0.375 - (v - 0.48) * 0.65;
      const leftArmMask =
        (1 - sstep(torsoLeftEdge - 0.03, torsoLeftEdge + 0.025, u)) *
        sstep(0.255, 0.305, v) *
        (1 - sstep(0.575, 0.62, v));

      // 3. Right arm (symmetric A-pose capsule outside torso)
      const [dArmR1, tArmR1] = distToSeg(px, py, 0.632 * IMG_AR, 0.296, 0.670 * IMG_AR, 0.392);
      const [dArmR2, tArmR2] = distToSeg(px, py, 0.670 * IMG_AR, 0.392, 0.730 * IMG_AR, 0.482);
      const [dArmR3] = distToSeg(px, py, 0.730 * IMG_AR, 0.482, 0.770 * IMG_AR, 0.578);
      const torsoRightEdge = v < 0.48 ? 0.612 + (v - 0.30) * 0.08 : 0.629 + (v - 0.48) * 0.65;
      const rightArmMask =
        sstep(torsoRightEdge - 0.025, torsoRightEdge + 0.03, u) *
        sstep(0.255, 0.305, v) *
        (1 - sstep(0.575, 0.62, v)) *
        (1 - tailZone * 0.85);

      if (tailZone > 0.02) {
        const w1 = tailZone * (1 - sstep(0.18, 0.27, v));
        const w2 = tailZone * sstep(0.16, 0.25, v) * (1 - sstep(0.36, 0.45, v));
        const w3 = tailZone * sstep(0.34, 0.44, v);
        addW(BONE.TAIL_1, w1 * 1.4);
        addW(BONE.TAIL_2, w2 * 1.4);
        addW(BONE.TAIL_3, w3 * 1.4);
      }

      if (leftArmMask > 0.02) {
        const wS = Math.exp(-Math.pow(dArmL1 / 0.055, 2)) * (1 - tArmL1 * 0.35);
        const wE = Math.exp(-Math.pow(dArmL2 / 0.05, 2)) * (0.35 + tArmL2 * 0.65);
        const wW = Math.exp(-Math.pow(dArmL3 / 0.055, 2));
        addW(BONE.SHOULDER_L, leftArmMask * (wS * 1.8 + 0.15 * (1 - sstep(0.36, 0.44, v))));
        addW(BONE.ELBOW_L, leftArmMask * (wE * 2.0));
        addW(BONE.WRIST_L, leftArmMask * (wW * 2.4 * sstep(0.45, 0.51, v)));
      }

      if (rightArmMask > 0.02) {
        const wS = Math.exp(-Math.pow(dArmR1 / 0.055, 2)) * (1 - tArmR1 * 0.35);
        const wE = Math.exp(-Math.pow(dArmR2 / 0.05, 2)) * (0.35 + tArmR2 * 0.65);
        const wW = Math.exp(-Math.pow(dArmR3 / 0.055, 2));
        addW(BONE.SHOULDER_R, rightArmMask * (wS * 1.8 + 0.15 * (1 - sstep(0.36, 0.44, v))));
        addW(BONE.ELBOW_R, rightArmMask * (wE * 2.0));
        addW(BONE.WRIST_R, rightArmMask * (wW * 2.4 * sstep(0.45, 0.51, v)));
      }

      const limbWeight = clamp01(tailZone + leftArmMask + rightArmMask);
      const coreMask = 1 - limbWeight * 0.92;

      if (coreMask > 0.01) {
        if (v < 0.255) {
          // Head & Neck
          const headW = 1 - sstep(0.215, 0.255, v);
          const neckW = sstep(0.21, 0.24, v) * (1 - sstep(0.25, 0.285, v));
          addW(BONE.HEAD, coreMask * headW * 1.6);
          addW(BONE.NECK, coreMask * neckW * 1.3);
          addW(BONE.CHEST, coreMask * sstep(0.235, 0.265, v));
        } else if (v < 0.545) {
          // Chest -> Waist -> Pelvis
          const chestW = 1 - sstep(0.33, 0.42, v);
          const waistW = sstep(0.31, 0.39, v) * (1 - sstep(0.43, 0.50, v));
          const pelvisW = sstep(0.42, 0.51, v);
          addW(BONE.CHEST, coreMask * chestW);
          addW(BONE.WAIST, coreMask * waistW);
          addW(BONE.PELVIS, coreMask * pelvisW);
        } else {
          // Below waist: Left Skirt Wing | Left Leg | Right Leg | Right Skirt Wing
          const legBandL = sstep(0.375, 0.415, u) * (1 - sstep(0.485, 0.51, u));
          const legBandR = sstep(0.495, 0.52, u) * (1 - sstep(0.59, 0.63, u));
          const skirtL = (1 - sstep(0.38, 0.425, u)) * sstep(0.52, 0.59, v);
          const skirtR = sstep(0.58, 0.625, u) * sstep(0.52, 0.59, v);
          const topPelvis = 1 - sstep(0.54, 0.63, v);

          addW(BONE.PELVIS, coreMask * topPelvis);
          addW(BONE.SKIRT_L, coreMask * skirtL * 1.5);
          addW(BONE.SKIRT_R, coreMask * skirtR * 1.5);

          if (legBandL > 0.01) {
            const hipW = 1 - sstep(0.67, 0.76, v);
            const kneeW = sstep(0.66, 0.74, v) * (1 - sstep(0.84, 0.92, v));
            const ankleW = sstep(0.84, 0.92, v);
            addW(BONE.HIP_L, coreMask * legBandL * hipW * 1.4);
            addW(BONE.KNEE_L, coreMask * legBandL * kneeW * 1.4);
            addW(BONE.ANKLE_L, coreMask * legBandL * ankleW * 1.6);
          }
          if (legBandR > 0.01) {
            const hipW = 1 - sstep(0.67, 0.76, v);
            const kneeW = sstep(0.66, 0.74, v) * (1 - sstep(0.84, 0.92, v));
            const ankleW = sstep(0.84, 0.92, v);
            addW(BONE.HIP_R, coreMask * legBandR * hipW * 1.4);
            addW(BONE.KNEE_R, coreMask * legBandR * kneeW * 1.4);
            addW(BONE.ANKLE_R, coreMask * legBandR * ankleW * 1.6);
          }
        }
      }

      // Select top-4 strongest bones & normalize to sum = 1
      let b0 = 0, b1 = 0, b2 = 0, b3 = 0;
      let w0 = -1, w1 = -1, w2 = -1, w3 = -1;
      for (let b = 0; b < BONE_COUNT; b++) {
        const wb = weights[b];
        if (wb <= 0) continue;
        if (wb > w0) {
          w3 = w2; b3 = b2; w2 = w1; b2 = b1; w1 = w0; b1 = b0; w0 = wb; b0 = b;
        } else if (wb > w1) {
          w3 = w2; b3 = b2; w2 = w1; b2 = b1; w1 = wb; b1 = b;
        } else if (wb > w2) {
          w3 = w2; b3 = b2; w2 = wb; b2 = b;
        } else if (wb > w3) {
          w3 = wb; b3 = b;
        }
      }
      if (w0 <= 0) {
        b0 = BONE.PELVIS;
        w0 = 1;
        w1 = w2 = w3 = 0;
      } else {
        w1 = Math.max(0, w1);
        w2 = Math.max(0, w2);
        w3 = Math.max(0, w3);
        const sum = w0 + w1 + w2 + w3;
        w0 /= sum;
        w1 /= sum;
        w2 /= sum;
        w3 /= sum;
      }

      const o = vi * 4;
      boneIdx[o] = b0;
      boneIdx[o + 1] = b1;
      boneIdx[o + 2] = b2;
      boneIdx[o + 3] = b3;
      boneWgt[o] = w0;
      boneWgt[o + 1] = w1;
      boneWgt[o + 2] = w2;
      boneWgt[o + 3] = w3;
      vi++;
    }
  }

  let ii = 0;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const i = r * (cols + 1) + c;
      indices[ii++] = i;
      indices[ii++] = i + 1;
      indices[ii++] = i + cols + 1;
      indices[ii++] = i + 1;
      indices[ii++] = i + cols + 2;
      indices[ii++] = i + cols + 1;
    }
  }

  return {
    vertCount,
    uvs,
    isoPos,
    boneIdx,
    boneWgt,
    indices,
    deformedIso: new Float32Array(vertCount * 2),
  };
}

/** Fast zero-allocation 4-bone Linear Blend Skinning pass + subtle pseudo-3D face turn parallax. */
export function applySkinning(
  mesh: SkinnedMesh,
  skel: SolvedSkeleton,
  headX: number,
  headY: number,
): void {
  const { vertCount, isoPos, uvs, boneIdx, boneWgt, deformedIso } = mesh;
  const skin = skel.skin;

  for (let i = 0; i < vertCount; i++) {
    const px = isoPos[i * 2];
    const py = isoPos[i * 2 + 1];
    const o = i * 4;
    let ox = 0;
    let oy = 0;

    for (let k = 0; k < 4; k++) {
      const w = boneWgt[o + k];
      if (w <= 0) continue;
      const m = boneIdx[o + k] * 6;
      ox += w * (skin[m] * px + skin[m + 1] * py + skin[m + 2]);
      oy += w * (skin[m + 3] * px + skin[m + 4] * py + skin[m + 5]);
    }

    // Subtle pseudo-3D face parallax centered on the face (0.502, 0.215)
    const u = uvs[i * 2];
    const v = uvs[i * 2 + 1];
    if (v < 0.29 && u > 0.34 && u < 0.66) {
      const dx = (u - 0.502) / 0.14;
      const dy = (v - 0.215) / 0.085;
      const f = Math.exp(-(dx * dx + dy * dy));
      ox += headX * 0.0085 * f;
      oy += headY * 0.0055 * f;
    }

    deformedIso[i * 2] = ox;
    deformedIso[i * 2 + 1] = oy;
  }
}

export type MaidActionId = "idle" | "bow" | "wave" | "focus";

export const MAID_ACTIONS: { id: MaidActionId; label: string }[] = [
  { id: "idle", label: "自然待机" },
  { id: "bow", label: "优雅鞠躬" },
  { id: "wave", label: "招手问好" },
  { id: "focus", label: "严肃核验" },
];
