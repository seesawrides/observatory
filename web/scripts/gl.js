'use strict';

const canvas = document.getElementById('sky');
const gl = canvas.getContext('webgl2', {antialias: false, alpha: false, depth: false});
if (!gl) {
  document.getElementById('place').textContent = 'This page needs WebGL 2, which this browser or its graphics driver does not offer.';
  throw new Error('WebGL 2 is not available');
}
const floatTargets = gl.getExtension('EXT_color_buffer_float');
canvas.addEventListener('webglcontextlost', event => event.preventDefault());
canvas.addEventListener('webglcontextrestored', () => location.reload());

function compile(name, [vertex, fragment]) {
  const id = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, '#version 300 es\nprecision highp float;\n' + source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(`${name}: ${gl.getShaderInfoLog(shader)}`);
    gl.attachShader(id, shader);
  }
  gl.linkProgram(id);
  if (!gl.getProgramParameter(id, gl.LINK_STATUS)) throw new Error(`${name}: ${gl.getProgramInfoLog(id)}`);
  const uniforms = {};
  for (let i = 0; i < gl.getProgramParameter(id, gl.ACTIVE_UNIFORMS); i++) {
    const {name: uniform, type} = gl.getActiveUniform(id, i);
    uniforms[uniform] = {at: gl.getUniformLocation(id, uniform), type};
  }
  return {id, uniforms};
}
const PROGRAMS = Object.fromEntries(Object.entries(SHADERS).map(([name, source]) => [name, compile(name, source)]));

// Sets every input of a program. Textures are given as textures, and each gets a unit of its own;
// the two noises always sit in units 0 and 1.
function use(name, values) {
  const {id, uniforms} = PROGRAMS[name];
  let unit = 2;
  gl.useProgram(id);
  for (const key in uniforms) {
    const {at, type} = uniforms[key];
    const value = key.startsWith('ramp') ? STOPS[key[4]] : key === 'noise' ? 0 : key === 'noise3' ? 1
      : key === 'cloud' ? targets.cloud.texture : values[key];
    if (value === undefined) throw new Error(`${name}: no value for ${key}`);
    if (type === gl.FLOAT_MAT4) gl.uniformMatrix4fv(at, false, value);
    else if (type === gl.FLOAT_VEC4) gl.uniform4fv(at, value);
    else if (type === gl.FLOAT_VEC3) gl.uniform3fv(at, value);
    else if (type === gl.FLOAT_VEC2) gl.uniform2fv(at, value);
    else if (type === gl.FLOAT) gl.uniform1f(at, value);
    else if (value <= 1) gl.uniform1i(at, value);
    else {
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, value);
      gl.uniform1i(at, unit++);
    }
  }
}

function buffer(data, usage = gl.STATIC_DRAW) {
  const id = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, id);
  gl.bufferData(gl.ARRAY_BUFFER, data, usage);
  return id;
}

function refill(id, data) {
  gl.bindBuffer(gl.ARRAY_BUFFER, id);
  gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
}

// parts: [buffer, numbers per item, numbers from one item to the next, first number] for locations
// 0, 1, ...; divisor 1 means one item per instance.
function layout(parts, divisor = 0) {
  const id = gl.createVertexArray();
  gl.bindVertexArray(id);
  parts.forEach(([source, size, stride = 0, offset = 0], location) => {
    gl.bindBuffer(gl.ARRAY_BUFFER, source);
    gl.enableVertexAttribArray(location);
    gl.vertexAttribPointer(location, size, gl.FLOAT, false, stride * 4, offset * 4);
    gl.vertexAttribDivisor(location, divisor);
  });
  gl.bindVertexArray(null);
  return id;
}
const NOTHING = layout([]);

function texture(width, height, pixels, wrap = gl.CLAMP_TO_EDGE, format = gl.RGBA8, type = gl.UNSIGNED_BYTE) {
  const id = gl.createTexture();
  gl.activeTexture(gl.TEXTURE2);
  gl.bindTexture(gl.TEXTURE_2D, id);
  gl.texImage2D(gl.TEXTURE_2D, 0, format, width, height, 0, gl.RGBA, type, pixels);
  smoothly(gl.TEXTURE_2D, wrap);
  return id;
}

function smoothly(kind, wrap) {
  gl.texParameteri(kind, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(kind, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(kind, gl.TEXTURE_WRAP_S, wrap);
  gl.texParameteri(kind, gl.TEXTURE_WRAP_T, wrap);
  if (kind === gl.TEXTURE_3D) gl.texParameteri(kind, gl.TEXTURE_WRAP_R, wrap);
}

{ // Flat noise for gas and sky, solid noise for the skins of the sun and the planets.
  const flat = texture(256, 256, Uint8Array.from({length: 256 * 256 * 4}, (_, i) => 256 * hash(i)), gl.REPEAT);
  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, flat);
  gl.activeTexture(gl.TEXTURE1);
  gl.bindTexture(gl.TEXTURE_3D, gl.createTexture());
  gl.texImage3D(gl.TEXTURE_3D, 0, gl.R8, 32, 32, 32, 0, gl.RED, gl.UNSIGNED_BYTE,
    Uint8Array.from({length: 32 ** 3}, (_, i) => 256 * hash(i + .31)));
  smoothly(gl.TEXTURE_3D, gl.REPEAT);
}

// Pictures drawn off screen, by name, remade when their size changes.
const targets = {};
function target(name, width, height, deep = false) {
  const old = targets[name];
  if (old && old.width === width && old.height === height) return;
  if (old) {
    gl.deleteTexture(old.texture); gl.deleteFramebuffer(old.frame);
    if (old.depth) gl.deleteRenderbuffer(old.depth);
  }
  const made = {width, height, frame: gl.createFramebuffer(), texture: floatTargets
    ? texture(width, height, null, gl.CLAMP_TO_EDGE, gl.RGBA16F, gl.HALF_FLOAT) : texture(width, height, null)};
  gl.bindFramebuffer(gl.FRAMEBUFFER, made.frame);
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, made.texture, 0);
  if (deep) {
    made.depth = gl.createRenderbuffer();
    gl.bindRenderbuffer(gl.RENDERBUFFER, made.depth);
    gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, width, height);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, made.depth);
  }
  targets[name] = made;
}

function onto(name) {
  const to = targets[name];
  gl.bindFramebuffer(gl.FRAMEBUFFER, to ? to.frame : null);
  gl.viewport(0, 0, to ? to.width : canvas.width, to ? to.height : canvas.height);
}

// Draw a program that fills its own rectangle.
function cover(name, values) {
  gl.bindVertexArray(NOTHING);
  use(name, values);
  gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
}

target('cloud', 1024, 1024);
onto('cloud');
gl.disable(gl.BLEND);
cover('cloud', {});
gl.activeTexture(gl.TEXTURE2);
gl.bindTexture(gl.TEXTURE_2D, targets.cloud.texture);
smoothly(gl.TEXTURE_2D, gl.REPEAT);
