'use strict';

const RAMP = `
uniform vec3 ramp0, ramp1, ramp2, ramp3, ramp4;
vec3 ramp(float h) {
  if (h < .28) return mix(ramp0, ramp1, h / .28);
  if (h < .5) return mix(ramp1, ramp2, (h - .28) / .22);
  if (h < .72) return mix(ramp2, ramp3, (h - .5) / .22);
  return mix(ramp3, ramp4, clamp((h - .72) / .28, 0., 1.));
}`;

// Smooth value noise, read from a small random texture instead of hashed per pixel.
const NOISE = `
uniform sampler2D noise;
float value(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  return texture(noise, (i + f * f * (3. - 2. * f) + .5) / 256.).r;
}
float fbm(vec2 p) {
  float a = .5, s = 0.;
  for (int k = 0; k < 4; k++) { s += a * value(p); p = p * 2.03 + 17.; a *= .5; }
  return s;
}`;

// The same clouds, drawn once into a picture that repeats, so that gas costs one look instead of
// sixteen. Many layers of gas lie over each other, and this is most of the work of a frame.
const CLOUD = 32;                   // how far the picture reaches before it repeats
const CLOUDS = `
uniform sampler2D cloud;
float soft(vec2 p) { return texture(cloud, p / ${CLOUD}.).r; }`;

const QUAD = `
const vec2 corners[4] = vec2[4](vec2(-1, -1), vec2(1, -1), vec2(-1, 1), vec2(1, 1));
#define corner corners[gl_VertexID]`;

const STAR = `
layout(location = 0) in vec3 place;
layout(location = 1) in vec2 trait;
uniform mat4 view;
uniform vec3 middle;
uniform float head, first, last, chosen, focus, sunk;
// The star being approached keeps its light while the rest fade, so there is no doubt which it is.
// Inside a day, the far ones come back faintly as its night sky.
float shown(float id) {
  float lit = head < id ? 0. : (id >= first && id <= last ? 1. : .09);
  if (id == chosen) return lit * (1. + focus) * (1. - sunk);
  return lit * mix(1. - .92 * focus, .26 * smoothstep(.22, .8, distance(place, middle)), sunk);
}`;

const SHADERS = {
  cloud: [`${QUAD}
out vec2 at;
void main() { at = (corner * .5 + .5) * ${CLOUD}.; gl_Position = vec4(corner, 0, 1); }`, `
in vec2 at;
uniform sampler2D noise;
out vec4 colour;
float corner(ivec2 i, int period) { return texelFetch(noise, i % period, 0).r; }
void main() {
  float a = .5, s = 0.;
  vec2 p = at;
  int period = ${CLOUD};
  for (int k = 0; k < 4; k++) {
    ivec2 i = ivec2(floor(p));
    vec2 f = fract(p); f = f * f * (3. - 2. * f);
    s += a * mix(mix(corner(i, period), corner(i + ivec2(1, 0), period), f.x),
                 mix(corner(i + ivec2(0, 1), period), corner(i + 1, period), f.x), f.y);
    p = p * 2. + 17.; a *= .5; period *= 2;
  }
  colour = vec4(s, 0, 0, 1);
}`],

  sky: [`${QUAD}
out vec2 at;
void main() { at = corner; gl_Position = vec4(corner, 0, 1); }`, `${NOISE}
in vec2 at;
uniform float aspect, yaw, pitch;
out vec4 colour;
void main() {
  vec2 p = vec2(at.x * aspect, at.y) + vec2(yaw * 1.1, -pitch);
  float band = exp(-pow((p.y + sin(p.x * .5) * .5) * 1.3, 2.));
  float f = fbm(p * 1.5), g = fbm(p * 3.4 + 9.);
  vec3 c = vec3(.016, .019, .04);
  c += vec3(.07, .05, .105) * band * f * f * 1.8 + vec3(.014, .045, .065) * pow(g, 3.) * 1.7;
  c *= 1. - .5 * band * smoothstep(.52, .78, fbm(p * 4.3 + 2.));
  colour = vec4(c * (1. - .25 * dot(at * .7, at * .7)), 1);
}`],

  dust: [`
layout(location = 0) in vec4 speck;
uniform mat4 view;
uniform float time, density;
out float light;
void main() {
  gl_Position = view * vec4(speck.xyz, 1);
  gl_PointSize = (.8 + 1.6 * pow(speck.w, 9.)) * density;
  light = (.08 + .5 * pow(speck.w, 4.)) * (.85 + .15 * sin(time * (.3 + speck.w) + speck.w * 50.));
}`, `
in float light;
out vec4 colour;
void main() { if (length(gl_PointCoord - .5) > .5) discard; colour = vec4(.76, .78, .9, light); }`],

  // One sheet of gas per era: bright where days gather, churning where they were violent.
  sheet: [`${QUAD}
uniform mat4 view;
uniform vec4 bounds;
uniform float depth;
out vec2 at;
void main() {
  at = corner * .5 + .5;
  gl_Position = view * vec4(mix(bounds.xy, bounds.zw, at), depth, 1);
}`, `${CLOUDS}${RAMP}
in vec2 at;
uniform sampler2D gas;
uniform float time, light, seed;
out vec4 colour;
void main() {
  if (texture(gas, at).b == 0.) discard;
  vec2 p = at * 5. + seed * 7.;
  float violence = texture(gas, at).g;
  vec2 slow = vec2(soft(p + time * .012), soft(p + 5.2 - time * .01));
  vec2 fast = vec2(soft(p * 1.7 + time * .09), soft(p * 1.7 + 3.1 - time * .08));
  vec2 warp = mix(slow, fast, violence * violence) - .47;
  vec4 s = texture(gas, at + warp * .14);
  float wisp = soft(p * 2.4 + warp * 3.5);
  float home = smoothstep(.05, .9, texture(gas, at + warp * .05).r);
  float thick = pow(s.r, 1.2) * 3. * pow(smoothstep(.2, .85, wisp), 1.8) * mix(.1, 1.1, home);
  colour = vec4(ramp(s.g) * (.75 + .35 * wisp), thick * light * (.75 + .5 * s.g));
}`],

  // A small cloud around a star. Many of them make gas with real depth.
  puff: [`${QUAD}
layout(location = 0) in vec3 place;
layout(location = 1) in vec2 trait;
uniform mat4 view;
uniform vec2 size;
uniform float light, nearest, radius, grain;
out vec2 at;
out vec2 field;
flat out vec2 kind;
void main() {
  at = corner;
  gl_Position = view * vec4(place, 1);
  float near = nearest > 0. ? smoothstep(nearest, nearest * 5., gl_Position.w) : 1.;
  gl_Position.xy += corner * size;
  field = (place.xy + corner * radius) * grain + place.z * .3;
  kind = vec2(trait.x, trait.y * light * near);
  if (kind.y < .0005) gl_Position = vec4(2, 2, 2, 1);
}`, `${CLOUDS}${RAMP}
in vec2 at;
in vec2 field;
flat in vec2 kind;
uniform float time;
out vec4 colour;
void main() {
  float r = dot(at, at);
  if (r > 1.) discard;
  float churn = time * .02;
  vec2 warp = vec2(soft(field + churn), soft(field + 5.2 - churn)) - .47;
  float wisp = smoothstep(.22, .82, soft(field * 1.7 + warp * 3.2));
  colour = vec4(ramp(kind.x) * (.75 + .4 * wisp), kind.y * (1. - r) * (1. - r) * (.12 + 1.6 * wisp * wisp));
}`],

  // Stars keep one size. Only their light breathes, faster where the market was violent.
  star: [`${STAR}${RAMP}
uniform float phase, halo, density, dim, unfolded;
out vec4 tint;
void main() {
  float id = float(gl_VertexID), heat = trait.x, seed = trait.y, seen = shown(id);
  gl_Position = view * vec4(place, 1);
  if (seen == 0. || gl_Position.w < .03) { gl_Position = vec4(2, 2, 2, 1); gl_PointSize = 0.; return; }
  float size = 1.5 + 3.4 * pow(seed, 4.) + 1.6 * heat * heat;
  float breath = 1. + .3 * sin(phase * (.4 + 1.8 * heat) + seed * 6.28);
  float fresh = head < 1e5 ? exp(-(head - id) / 40.) : 0.;
  float light = (.55 + .3 * heat) * breath;
  if (id == chosen) {
    float stand = focus * (1. - sunk);            // its sun takes over from the enlarged star
    size *= 1. + 3. * stand; light += .5 * stand;
  }
  if (halo > 0.) { size *= 6.5; light *= .07; }
  gl_PointSize = size * density * clamp(pow(3.6 / gl_Position.w, .35), .8, 1.9);
  tint = vec4(mix(ramp(heat), vec3(1), .25 * pow(seed, 6.)), (light + fresh * .2) * seen * dim * unfolded);
}`, `
in vec4 tint;
uniform float halo;
out vec4 colour;
void main() {
  float r = length(gl_PointCoord - .5) * 2.;
  if (r > 1.) discard;
  colour = vec4(tint.rgb, tint.a * (halo > 0. ? (1. - r) * (1. - r) : smoothstep(1., .4, r)));
}`],

  thread: [`${STAR}${RAMP}
uniform float dim;
out vec4 tint;
void main() { gl_Position = view * vec4(place, 1); tint = vec4(ramp(trait.x), shown(float(gl_VertexID)) * dim); }`, `
in vec4 tint;
out vec4 colour;
void main() { colour = tint; }`],
};
