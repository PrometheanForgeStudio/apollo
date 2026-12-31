"use strict";
const bytes = Uint8Array.from(atob(document.getElementById("model").textContent.trim()), (c) => c.charCodeAt(0));
const view = new DataView(bytes.buffer);
const jsonLength = view.getUint32(12, true);
const doc = JSON.parse(new TextDecoder().decode(bytes.subarray(20, 20 + jsonLength)));
const bin = bytes.subarray(20 + jsonLength + 8);
const canvas = document.getElementById("view");
const gl = canvas.getContext("webgl2");

const SIZES = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
const TYPES = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
function read(index) {
  const a = doc.accessors[index], v = doc.bufferViews[a.bufferView], Type = TYPES[a.componentType];
  const n = SIZES[a.type], unit = Type.BYTES_PER_ELEMENT, stride = v.byteStride || n * unit;
  const start = (v.byteOffset || 0) + (a.byteOffset || 0);
  const out = new Type(a.count * n), from = new DataView(bin.buffer, bin.byteOffset + start);
  const get = { 5120: "getInt8", 5121: "getUint8", 5122: "getInt16", 5123: "getUint16", 5125: "getUint32", 5126: "getFloat32" }[a.componentType];
  for (let i = 0; i < a.count; i++) for (let c = 0; c < n; c++) out[i * n + c] = from[get](i * stride + c * unit, true);
  if (!a.normalized) return out;
  const most = { 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 }[a.componentType];
  return Float32Array.from(out, (x) => x / most);
}

// column-major 4x4 matrices
const identity = () => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
function mul(a, b) {
  const out = new Array(16).fill(0);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) out[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k];
  return out;
}
function local(node) {
  if (node.matrix) return node.matrix;
  const [x, y, z, w] = node.rotation || [0, 0, 0, 1], s = node.scale || [1, 1, 1], t = node.translation || [0, 0, 0];
  return [
    (1 - 2 * (y * y + z * z)) * s[0], 2 * (x * y + z * w) * s[0], 2 * (x * z - y * w) * s[0], 0,
    2 * (x * y - z * w) * s[1], (1 - 2 * (x * x + z * z)) * s[1], 2 * (y * z + x * w) * s[1], 0,
    2 * (x * z + y * w) * s[2], 2 * (y * z - x * w) * s[2], (1 - 2 * (x * x + y * y)) * s[2], 0,
    t[0], t[1], t[2], 1];
}
const apply = (m, p) => [0, 1, 2].map((r) => m[r] * p[0] + m[4 + r] * p[1] + m[8 + r] * p[2] + m[12 + r]);

const program = gl.createProgram();
for (const [type, source] of [
  [gl.VERTEX_SHADER, `#version 300 es
    layout(location=0) in vec3 position; layout(location=1) in vec3 normal; layout(location=2) in vec2 uv;
    layout(location=3) in vec4 joints; layout(location=4) in vec4 weights;
    uniform mat4 seen, model; uniform vec3 shift; uniform bool skinned; uniform highp sampler2D bones;
    out vec3 n; out vec2 t; out vec3 at;
    mat4 bone(float j) { int y = int(j); return mat4(texelFetch(bones, ivec2(0, y), 0), texelFetch(bones, ivec2(1, y), 0),
      texelFetch(bones, ivec2(2, y), 0), texelFetch(bones, ivec2(3, y), 0)); }
    void main() {
      mat4 m = model;
      if (skinned) m = bone(joints.x) * weights.x + bone(joints.y) * weights.y + bone(joints.z) * weights.z + bone(joints.w) * weights.w;
      vec4 p = m * vec4(position, 1.0); p.xyz += shift; at = p.xyz;
      n = mat3(m) * normal; t = uv; gl_Position = seen * p; }`],
  [gl.FRAGMENT_SHADER, `#version 300 es
    precision highp float; in vec3 n; in vec2 t; in vec3 at; uniform vec4 colour; uniform sampler2D map;
    uniform bool mapped, flatShaded, cut; uniform vec3 eye; out vec4 result;
    void main() {
      vec4 base = vec4(pow(colour.rgb, vec3(1.0 / 2.2)), colour.a);
      if (mapped) base *= texture(map, t);
      if (cut && base.a < 0.5) discard;
      vec3 face = normalize(flatShaded ? cross(dFdx(at), dFdy(at)) : n);
      float light = 0.45 + 0.55 * abs(dot(face, normalize(eye - at + vec3(0.0, 0.5, 0.0))));
      result = vec4(base.rgb * light, 1.0); }`]]) {
  const shader = gl.createShader(type);
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  gl.attachShader(program, shader);
}
gl.linkProgram(program);
gl.useProgram(program);
const uniform = Object.fromEntries(["seen", "model", "shift", "colour", "map", "mapped", "flatShaded", "cut", "eye", "skinned", "bones"].map((n) => [n, gl.getUniformLocation(program, n)]));

const textures = new Map();
function texture(index) {
  if (textures.has(index)) return textures.get(index);
  const made = gl.createTexture();
  textures.set(index, made);
  gl.bindTexture(gl.TEXTURE_2D, made);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([255, 255, 255, 255]));
  const image = doc.images[doc.textures[index].source], v = doc.bufferViews[image.bufferView];
  if (v) createImageBitmap(new Blob([bin.slice(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength)], { type: image.mimeType })).then((bitmap) => {
    gl.bindTexture(gl.TEXTURE_2D, made);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, bitmap);
    gl.generateMipmap(gl.TEXTURE_2D);
    draw();
  });
  return made;
}

const parts = [];
function visit(index, above) {
  const node = doc.nodes[index], world = mul(above, local(node));
  if (node.mesh !== undefined) {
    // a skinned mesh is drawn as it was bound: its node's place does not count
    const placed = node.skin === undefined ? world : identity();
    const part = { node: index, skin: node.skin, name: node.name || doc.meshes[node.mesh].name || `part ${parts.length + 1}`, model: placed, shown: true, pieces: [], clouds: [] };
    for (const p of doc.meshes[node.mesh].primitives) {
      if (p.attributes.POSITION === undefined || (p.mode !== undefined && p.mode !== 4)) continue;
      const positions = read(p.attributes.POSITION);
      const bound = node.skin !== undefined && p.attributes.JOINTS_0 !== undefined && p.attributes.WEIGHTS_0 !== undefined;
      part.clouds.push({ positions, joints: bound ? read(p.attributes.JOINTS_0) : null, weights: bound ? read(p.attributes.WEIGHTS_0) : null });
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      [["POSITION", 3], ["NORMAL", 3], ["TEXCOORD_0", 2], ["JOINTS_0", 4], ["WEIGHTS_0", 4]].forEach(([name, size], slot) => {
        if (p.attributes[name] === undefined) return;
        gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
        gl.bufferData(gl.ARRAY_BUFFER, Float32Array.from(read(p.attributes[name])), gl.STATIC_DRAW);
        gl.enableVertexAttribArray(slot);
        gl.vertexAttribPointer(slot, size, gl.FLOAT, false, 0, 0);
      });
      let count = positions.length / 3, indexed = false;
      if (p.indices !== undefined) {
        const indices = Uint32Array.from(read(p.indices));
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);
        count = indices.length;
        indexed = true;
      }
      const material = (doc.materials || [])[p.material] || {}, pbr = material.pbrMetallicRoughness || {};
      part.pieces.push({ vao, count, indexed, colour: pbr.baseColorFactor || [0.8, 0.8, 0.8, 1], map: pbr.baseColorTexture ? texture(pbr.baseColorTexture.index) : null, flat: p.attributes.NORMAL === undefined, cut: material.alphaMode === "MASK" || material.alphaMode === "BLEND" });
    }
    if (part.pieces.length) parts.push(part);
  }
  for (const child of node.children || []) visit(child, world);
}
for (const root of doc.scenes[doc.scene || 0].nodes) visit(root, identity());

// --- animation: nodes moved by the clip's channels, then worlds and bone matrices worked out again
const rest = doc.nodes.map((n) => ({ translation: n.translation, rotation: n.rotation, scale: n.scale }));
const worlds = [];
function place(index, above) {
  worlds[index] = mul(above, local(doc.nodes[index]));
  for (const child of doc.nodes[index].children || []) place(child, worlds[index]);
}
const boneTextures = (doc.skins || []).map((skin) => {
  const texture = gl.createTexture();
  gl.activeTexture(gl.TEXTURE1);
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
  gl.activeTexture(gl.TEXTURE0);
  return { texture, joints: skin.joints, bind: skin.inverseBindMatrices === undefined ? null : read(skin.inverseBindMatrices), data: new Float32Array(skin.joints.length * 16) };
});
const clips = (doc.animations || []).map((a, i) => {
  const channels = a.channels.filter((c) => c.target.node !== undefined && c.target.path !== "weights").map((c) => {
    const s = a.samplers[c.sampler];
    return { node: c.target.node, path: c.target.path, times: read(s.input), values: read(s.output), how: s.interpolation || "LINEAR" };
  });
  return { name: a.name || `clip ${i + 1}`, channels, length: Math.max(0.001, ...channels.map((c) => c.times[c.times.length - 1])) };
});
function sample(channel, time) {
  const { times, values, how, path } = channel, width = path === "rotation" ? 4 : 3;
  // a cubic spline keeps in-tangent, value, out-tangent for each key: the values alone are used
  const step = how === "CUBICSPLINE" ? width * 3 : width, skip = how === "CUBICSPLINE" ? width : 0;
  const value = (k) => Array.from({ length: width }, (_, c) => values[k * step + skip + c]);
  let next = 0;
  while (next < times.length && times[next] <= time) next++;
  if (next === 0) return value(0);
  if (next === times.length || how === "STEP") return value(next - 1);
  const a = value(next - 1), b = value(next), t = (time - times[next - 1]) / (times[next] - times[next - 1]);
  if (path === "rotation" && a.reduce((sum, v, c) => sum + v * b[c], 0) < 0) for (let c = 0; c < 4; c++) b[c] = -b[c];
  const mixed = a.map((v, c) => v + (b[c] - v) * t);
  if (path !== "rotation") return mixed;
  const length = Math.hypot(...mixed) || 1;
  return mixed.map((v) => v / length);
}
function pose(clip, time) {
  doc.nodes.forEach((n, i) => Object.assign(n, rest[i]));
  if (clip) for (const channel of clip.channels) doc.nodes[channel.node][channel.path] = sample(channel, time);
  for (const root of doc.scenes[doc.scene || 0].nodes) place(root, identity());
  for (const part of parts) if (part.skin === undefined) part.model = worlds[part.node];
  for (const skin of boneTextures) {
    skin.joints.forEach((joint, j) => {
      const bind = skin.bind ? Array.from(skin.bind.subarray(j * 16, j * 16 + 16)) : identity();
      skin.data.set(mul(worlds[joint] || identity(), bind), j * 16);
    });
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, skin.texture);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, 4, skin.joints.length, 0, gl.RGBA, gl.FLOAT, skin.data);
    gl.activeTexture(gl.TEXTURE0);
  }
}
// Where each part is, over a few moments of the clip: bones scale and move what the file's vertices
// say, and a walk carries them off the spot they rest on.
let middle, radius, turn = 0.6, tilt = 0.35, distance, explode = 0;
function frame(clip) {
  const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
  for (const part of parts) { part.low = [...low]; part.high = [...high]; }
  for (const time of clip ? [0, 0.25, 0.5, 0.75, 1].map((f) => f * clip.length) : [0]) {
    pose(clip, time);
    for (const part of parts) {
      for (const { positions, joints, weights } of part.clouds) {
        const every = Math.max(1, Math.floor(positions.length / 3 / 4000));
        for (let i = 0; i < positions.length / 3; i += every) {
          const point = [positions[i * 3], positions[i * 3 + 1], positions[i * 3 + 2]];
          let at = apply(part.model, point);
          if (joints) {
            const bones = boneTextures[part.skin].data;
            at = [0, 0, 0];
            for (let k = 0; k < 4; k++) {
              const weight = weights[i * 4 + k], j = joints[i * 4 + k] * 16;
              if (weight) apply(bones.subarray(j, j + 16), point).forEach((v, a) => { at[a] += v * weight; });
            }
          }
          for (let a = 0; a < 3; a++) {
            part.low[a] = Math.min(part.low[a], at[a]); part.high[a] = Math.max(part.high[a], at[a]);
            low[a] = Math.min(low[a], at[a]); high[a] = Math.max(high[a], at[a]);
          }
        }
      }
    }
  }
  middle = low.map((v, a) => (v + high[a]) / 2);
  radius = Math.hypot(...low.map((v, a) => high[a] - v)) / 2 || 1;
  distance = radius * 2.8;
}
frame(clips[0]);

function draw() {
  canvas.width = canvas.clientWidth * devicePixelRatio;
  canvas.height = canvas.clientHeight * devicePixelRatio;
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.clearColor(0.106, 0.114, 0.133, 1);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  const back = [Math.sin(turn) * Math.cos(tilt), Math.sin(tilt), Math.cos(turn) * Math.cos(tilt)];
  const eye = middle.map((v, a) => v + back[a] * distance);
  const right = [Math.cos(turn), 0, -Math.sin(turn)];
  const up = [back[1] * right[2] - back[2] * right[1], back[2] * right[0] - back[0] * right[2], back[0] * right[1] - back[1] * right[0]];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const look = [right[0], up[0], back[0], 0, right[1], up[1], back[1], 0, right[2], up[2], back[2], 0, -dot(right, eye), -dot(up, eye), -dot(back, eye), 1];
  const near = radius / 100, far = distance + radius * 10, f = 1 / Math.tan(0.35);
  const lens = [f / (canvas.width / canvas.height), 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) / (near - far), -1, 0, 0, (2 * far * near) / (near - far), 0];
  gl.uniformMatrix4fv(uniform.seen, false, mul(lens, look));
  gl.uniform3fv(uniform.eye, eye);
  gl.uniform1i(uniform.map, 0);
  gl.uniform1i(uniform.bones, 1);
  for (const part of parts) {
    if (!part.shown) continue;
    gl.uniformMatrix4fv(uniform.model, false, part.model);
    gl.uniform1i(uniform.skinned, part.skin === undefined ? 0 : 1);
    if (part.skin !== undefined) {
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, boneTextures[part.skin].texture);
      gl.activeTexture(gl.TEXTURE0);
    }
    gl.uniform3fv(uniform.shift, middle.map((v, a) => ((part.low[a] + part.high[a]) / 2 - v) * explode));
    for (const piece of part.pieces) {
      gl.bindVertexArray(piece.vao);
      gl.uniform4fv(uniform.colour, piece.colour);
      gl.uniform1i(uniform.mapped, piece.map ? 1 : 0);
      gl.uniform1i(uniform.flatShaded, piece.flat ? 1 : 0);
      gl.uniform1i(uniform.cut, piece.cut ? 1 : 0);
      gl.bindTexture(gl.TEXTURE_2D, piece.map);
      if (piece.indexed) gl.drawElements(gl.TRIANGLES, piece.count, gl.UNSIGNED_INT, 0);
      else gl.drawArrays(gl.TRIANGLES, 0, piece.count);
    }
  }
}

let held = null;
canvas.addEventListener("pointerdown", (e) => { held = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener("pointerup", () => { held = null; });
canvas.addEventListener("pointermove", (e) => {
  if (!held) return;
  turn -= (e.clientX - held[0]) * 0.01;
  tilt = Math.max(-1.5, Math.min(1.5, tilt + (e.clientY - held[1]) * 0.01));
  held = [e.clientX, e.clientY];
  draw();
});
canvas.addEventListener("wheel", (e) => { e.preventDefault(); distance = Math.max(radius / 4, distance * Math.exp(e.deltaY * 0.001)); draw(); }, { passive: false });
document.getElementById("explode").addEventListener("input", (e) => { explode = Number(e.target.value); draw(); });
for (const part of parts) {
  const label = document.createElement("label"), box = document.createElement("input");
  box.type = "checkbox";
  box.checked = true;
  box.addEventListener("change", () => { part.shown = box.checked; draw(); });
  label.append(box, ` ${part.name}`);
  document.getElementById("parts").append(label);
}
addEventListener("resize", draw);
draw();

if (clips.length) {
  const pick = document.getElementById("clip"), play = document.getElementById("play");
  clips.forEach((clip, i) => pick.add(new Option(clip.name, i)));
  document.getElementById("motion").hidden = false;
  let time = 0, last = null;
  const tick = (now) => {
    const clip = clips[Number(pick.value)];
    if (play.checked) time = (time + (last === null ? 0 : (now - last) / 1000)) % clip.length;
    last = now;
    pose(clip, time);
    draw();
    requestAnimationFrame(tick);
  };
  pick.addEventListener("change", () => { time = 0; frame(clips[Number(pick.value)]); });
  requestAnimationFrame(tick);
}
