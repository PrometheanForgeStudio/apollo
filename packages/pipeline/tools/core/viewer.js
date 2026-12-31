"use strict";
const bytes = Uint8Array.from(atob(document.getElementById("model").textContent.trim()), (c) => c.charCodeAt(0));
const view = new DataView(bytes.buffer);
const jsonLength = view.getUint32(12, true);
const doc = JSON.parse(new TextDecoder().decode(bytes.subarray(20, 20 + jsonLength)));
const bin = bytes.subarray(20 + jsonLength + 8);
const canvas = document.getElementById("view");
const gl = canvas.getContext("webgl2");

const SIZES = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };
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
    uniform mat4 seen, model; uniform vec3 shift; out vec3 n; out vec2 t; out vec3 at;
    void main() { vec4 p = model * vec4(position, 1.0); p.xyz += shift; at = p.xyz;
      n = mat3(model) * normal; t = uv; gl_Position = seen * p; }`],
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
const uniform = Object.fromEntries(["seen", "model", "shift", "colour", "map", "mapped", "flatShaded", "cut", "eye"].map((n) => [n, gl.getUniformLocation(program, n)]));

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
const low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
function visit(index, above) {
  const node = doc.nodes[index], world = mul(above, local(node));
  if (node.mesh !== undefined) {
    // a skinned mesh is drawn as it was bound: its node's place does not count
    const placed = node.skin === undefined ? world : identity();
    const part = { name: node.name || doc.meshes[node.mesh].name || `part ${parts.length + 1}`, model: placed, shown: true, pieces: [], low: [Infinity, Infinity, Infinity], high: [-Infinity, -Infinity, -Infinity] };
    for (const p of doc.meshes[node.mesh].primitives) {
      if (p.attributes.POSITION === undefined || (p.mode !== undefined && p.mode !== 4)) continue;
      const positions = read(p.attributes.POSITION);
      for (let i = 0; i < positions.length; i += 3) {
        const at = apply(placed, [positions[i], positions[i + 1], positions[i + 2]]);
        for (let a = 0; a < 3; a++) {
          part.low[a] = Math.min(part.low[a], at[a]); part.high[a] = Math.max(part.high[a], at[a]);
          low[a] = Math.min(low[a], at[a]); high[a] = Math.max(high[a], at[a]);
        }
      }
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      [["POSITION", 3], ["NORMAL", 3], ["TEXCOORD_0", 2]].forEach(([name, size], slot) => {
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

const middle = low.map((v, a) => (v + high[a]) / 2);
const radius = Math.hypot(...low.map((v, a) => high[a] - v)) / 2 || 1;
let turn = 0.6, tilt = 0.35, distance = radius * 2.8, explode = 0;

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
  for (const part of parts) {
    if (!part.shown) continue;
    gl.uniformMatrix4fv(uniform.model, false, part.model);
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
