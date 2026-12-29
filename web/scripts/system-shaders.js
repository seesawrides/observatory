'use strict';

// Everything inside a day: its sun, planets, companies and the slow outer rings.

const SOLID = `
uniform highp sampler3D noise3;
float solid(vec3 p) {
  vec3 i = floor(p), f = fract(p);
  return texture(noise3, (i + f * f * (3. - 2. * f) + .5) / 32.).r;
}
float cloud(vec3 p) {
  float a = .5, s = 0.;
  for (int k = 0; k < 4; k++) { s += a * solid(p); p = p * 2.03 + 7.3; a *= .5; }
  return s;
}
mat2 spun(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }`;

const COVER = `${QUAD}
out vec2 uv;
void main() { uv = corner * .5 + .5; gl_Position = vec4(corner, 0, 1); }`;

// Widens the line from p to q on screen. Expects: uniform vec2 screen.
const WIDEN = `
vec2 sideways(vec4 p, vec4 q) {
  vec2 along = (q.xy / q.w - p.xy / p.w) * screen;
  float l = length(along);
  return l > .0001 ? vec2(-along.y, along.x) / l : vec2(0, 1);
}`;

Object.assign(SHADERS, {
  // Fear sets how far the light reaches; the noise only shapes the streamers.
  corona: [`${QUAD}
uniform vec2 centre, size;
uniform float extent;
out vec2 at;
void main() { at = corner * extent; gl_Position = vec4(centre + at * size, 0, 1); }`, `${NOISE}${RAMP}
in vec2 at;
uniform float time, heat, fear, extent, light, seed;
out vec4 colour;
void main() {
  float r = length(at);
  if (r < .9 || r > extent) discard;
  float bend = (r - 1.) * .07, t = time * .035;
  vec2 dir = mat2(cos(bend), sin(bend), -sin(bend), cos(bend)) * at / r + seed * 41.;
  float broad = fbm(dir * 1.7 + vec2(3.1, 8.7) + t * .35);
  float rays = fbm(dir * 7. + vec2(21., 4.) + vec2(r * .16 - t * 1.4, t * .4));
  float hair = value(dir * 34. + vec2(r * .25 - t * 2., 9.));
  float span = fear / 30. * (.3 + 2.1 * broad * broad);
  float glow = exp(-(r - 1.) / span);
  float shape = mix(1., .22 + 2.1 * rays * rays + .22 * hair, smoothstep(1., 1.7, r));
  float halo = .1 * exp(-(r - 1.) / (fear / 22.));
  // Loops of flame that rise and fall along the edge.
  float loops = pow(fbm(dir * 5. + vec2(t * 1.1, r * 1.9 - t * 2.2)), 3.) * 5. * exp(-(r - 1.) * 7.);
  vec3 tint = mix(ramp(heat), vec3(1, .97, .94), .3 * exp(-(r - 1.) * 1.2));
  colour = vec4(tint * (glow * shape * .72 + halo + loops * (.35 + heat)) * smoothstep(extent, extent * .55, r) * light, 1);
}`],

  gas: [`${QUAD}
layout(location = 0) in vec3 place;
layout(location = 1) in vec2 trait;
uniform mat4 view;
uniform vec2 size;
uniform float radius, light;
out vec2 at, field;
flat out vec2 kind;
void main() {
  at = corner;
  gl_Position = view * vec4(place, 1);
  kind = vec2(trait.x, trait.y * light * smoothstep(1.2, 3.4, gl_Position.w));
  gl_Position.xy += corner * size;
  field = (corner * radius + place.xz + place.y * .4) * 1.5;
  if (kind.y < .0005) gl_Position = vec4(2, 2, 2, 1);
}`, `${CLOUDS}${RAMP}
in vec2 at, field;
flat in vec2 kind;
uniform float time;
out vec4 colour;
void main() {
  float r = dot(at, at);
  if (r > 1.) discard;
  float wisp = smoothstep(.22, .82, soft(field + soft(field * .7 + time * .012) * 1.8));
  colour = vec4(ramp(kind.x) * kind.y * (1. - r) * (1. - r) * (.1 + 1.6 * wisp * wisp), 1);
}`],

  copy: [COVER, `
in vec2 uv;
uniform sampler2D from;
out vec4 colour;
void main() {
  float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5;
  colour = vec4(texture(from, uv).rgb + grain / 100., 1);
}`],

  // A real sphere: the skin is cut from solid noise, so it turns without a seam and holds up close.
  sun: [`${QUAD}
uniform vec4 centre;
uniform vec2 size;
out vec2 at;
void main() { at = corner * 1.04; gl_Position = centre + vec4(at * size, 0, 0); }`, `${SOLID}${RAMP}
in vec2 at;
uniform float time, heat, light, wide, seed;
out vec4 colour;
void main() {
  float r = length(at), t = time * (.05 + .16 * heat);
  if (r > 1.02) discard;
  float z = sqrt(max(0., 1. - r * r));
  vec3 p = vec3(at, z);
  p.xy *= spun(seed * 6.3);                             // every sun has its own tilt and its own skin
  p.xz *= spun(time * .035);
  vec3 q = p * 2.1 + seed * 19.;
  vec3 drift = vec3(cloud(q + t * .7), cloud(q + 5.2 - t * .6), cloud(q + 9.1 + t * .5)) - .47;
  vec3 s = q * 1.5 + drift * (1.6 + 2.4 * heat);
  float g = cloud(s);
  // Fine grain and threads appear only when there are pixels to hold them.
  float near = smoothstep(18., 80., wide), nearer = smoothstep(90., 260., wide);
  float thread = 1. - abs(2. * solid(s * 5. + t * 1.3) - 1.);
  float grain = solid(p * 26. + drift * 5. + t * 2.) - .5, fine = solid(p * 61. + drift * 9. - t * 3.) - .5;
  float spot = smoothstep(.36, .26, cloud(q * .9 + 31. + t * .15));
  vec3 base = ramp(heat);
  float body = .5 + 1.75 * g * g + near * (.42 * pow(thread, 5.) * (.4 + heat) + .3 * grain) + nearer * .22 * fine;
  vec3 c = base * body * (1. - .62 * spot) * (.42 + .78 * z);
  c += vec3(1, .97, .92) * pow(max(g - .42, 0.), 2.) * 6. * (.5 + .5 * z);
  c = mix(c, base * 1.6, smoothstep(.8, 1., r));
  colour = vec4(c, smoothstep(1.015, 1.015 - 2.5 / max(wide, 3.), r) * light);
}`],

  planet: [`${QUAD}
uniform vec4 centre;
uniform vec2 size;
out vec2 at;
void main() { at = corner * 1.12; gl_Position = centre + vec4(at * size, 0, 0); }`, `${SOLID}${RAMP}
in vec2 at;
uniform vec3 toward;
uniform float heat, seed, spin, wide, lift, light, time;
out vec4 colour;
void main() {
  float r = length(at);
  if (r > 1.12) discard;
  gl_FragDepth = r > 1. ? 1. : gl_FragCoord.z;         // air hides nothing
  vec3 base = ramp(heat);
  // Air: a thin shell that catches the light beyond the edge.
  float edge = 1.2 / max(wide, 2.), air = exp(-max(r - 1., 0.) * 34.) * smoothstep(1.12, 1.04, r);
  vec3 n = vec3(at, sqrt(max(0., 1. - r * r)));
  float day = dot(r > 1. ? vec3(at / r, 0) : n, toward), lit = smoothstep(-.16, .95, day);
  vec3 rim = mix(base, vec3(1), .25) * air * smoothstep(-.3, .7, day);
  if (r > 1.) { colour = vec4(rim * .8, air * .55 * smoothstep(-.3, .7, day) * light); return; }
  vec3 p = n;
  p.xy *= spun(.18 + .5 * seed);
  p.xz *= spun(spin);
  float near = smoothstep(9., 40., wide), nearer = smoothstep(60., 170., wide);
  // Bands of cloud, dragged round by the wind and torn where the day was violent.
  vec3 q = p * vec3(1.7, 3.2, 1.7) + seed * 23.;
  float t = time * .02;
  vec3 pull = vec3(cloud(q + t), cloud(q + 4.7 - t), cloud(q + 8.3)) - .47;
  float lat = p.y * (3.2 + 4.5 * seed) + pull.x * (1.1 + 2.2 * heat);
  float band = cloud(vec3(lat, seed * 11., pull.y * 1.4));
  float curl = cloud(p * vec3(4.5, 11., 4.5) + pull * (3. + 5. * heat) + seed * 40. + t);
  float thread = 1. - abs(2. * solid(p * vec3(9., 30., 9.) + pull * 11. + t * 2.) - 1.);
  float dust = solid(p * 70. + pull * 18.) - .5;
  float tone = smoothstep(.2, .78, band) + near * (.55 * (curl - .47) + .2 * (pow(thread, 3.) - .3)) + nearer * .12 * dust;
  float eye = smoothstep(.62, .78, cloud(p * vec3(2.2, 4., 2.2) + seed * 57.));
  vec3 deep = base * mix(vec3(.42, .30, .34), vec3(.30, .34, .46), heat), bright = mix(base, vec3(1, .98, .95), .38);
  vec3 skin = mix(deep, bright, clamp(tone, 0., 1.2));
  skin = mix(skin, bright * 1.25, eye * .5 * near);
  vec3 c = skin * (lit * 1.35 + .08 + .34 * n.z + .28 * lift);
  c += skin * vec3(1, .55, .35) * smoothstep(.22, 0., abs(day)) * .10;           // dusk
  c += mix(base, vec3(1), .3) * pow(1. - n.z, 3.) * (.17 + .9 * smoothstep(-.3, .75, day));
  c += rim * .25;
  colour = vec4(c, smoothstep(1. + edge, 1. - edge, r) * light);
}`],

  // One soft strand per pair of neighbouring points.
  strand: [`
layout(location = 0) in vec4 a;
layout(location = 1) in vec2 ka;
layout(location = 2) in vec4 b;
layout(location = 3) in vec2 kb;
layout(location = 4) in vec3 before;
layout(location = 5) in vec3 after;
uniform mat4 view;
uniform vec2 screen;
uniform float light;
out float side, shine, heat;
vec2 heading(vec4 from, vec4 to) {
  if (min(from.w, to.w) < .1) return vec2(0);
  vec2 d = (to.xy / to.w - from.xy / from.w) * screen;
  return d / max(length(d), .02);
}
void main() {
  float end = float(gl_VertexID >> 1);
  side = float(gl_VertexID & 1) * 2. - 1.;
  vec4 p = view * vec4(a.xyz, 1), q = view * vec4(b.xyz, 1), here = mix(p, q, end);
  shine = mix(a.w, b.w, end) * light; heat = mix(ka.x, kb.x, end);
  if (p.w < .1 || q.w < .1 || a.w + b.w <= 0.) { gl_Position = vec4(2, 2, 2, 1); return; }
  float width = max(1.4, mix(ka.y, kb.y, end) * 5. / max(here.w, .8) * screen.y / 900.);
  // Two pieces share the slant where they meet, so that a tight bend stays one smooth band.
  vec2 own = heading(p, q), next = end < .5 ? heading(view * vec4(before, 1), p) : heading(q, view * vec4(after, 1));
  vec2 slant = dot(own, next) > -.5 ? own + next : own;
  slant /= max(length(slant), .001);
  here.xy += vec2(-slant.y, slant.x) * side * width / max(dot(slant, own), .6) / screen * 2. * here.w;
  gl_Position = here;
}`, `${RAMP}
in float side, shine, heat;
out vec4 colour;
void main() { float s = 1. - side * side; colour = vec4(ramp(heat) * shine * s * s, 1); }`],

  // Each company trails back along its orbit to the level it left the day before.
  arc: [`
layout(location = 0) in vec4 mote;
layout(location = 1) in vec3 trait;
uniform mat4 view;
uniform vec2 screen;
uniform float sweep, light, chosen;
out float side, shine, heat;
const float STEPS = 11.;
${WIDEN}
vec4 spot(float u) {
  float a = mote.x - sweep * u / pow(max(mote.y, .1), .8), r = mote.y + .05 * u;
  return view * vec4(r * cos(a), mote.z * (1. - pow(u, 1.5)), -r * sin(a), 1);
}
void main() {
  float u = float(gl_VertexID >> 1) / STEPS;
  side = float(gl_VertexID & 1) * 2. - 1.;
  vec4 p = spot(u), q = spot(u + .03);
  heat = mote.w;
  float mine = float(gl_InstanceID == int(chosen));
  shine = trait.y * light * (1. + 6. * mine) * pow(1. - u, 1.7) * smoothstep(.12, 2.2, p.w);
  if (p.w < .1 || q.w < .1 || shine <= 0.) { gl_Position = vec4(2, 2, 2, 1); return; }
  p.xy += sideways(p, q) * side * max(1.2, 6. / p.w * screen.y / 900.) / screen * 2. * p.w;
  gl_Position = p;
}`, `${RAMP}
in float side, shine, heat;
out vec4 colour;
void main() { float s = 1. - side * side; colour = vec4(ramp(heat) * shine * s * s, 1); }`],

  // A company is a point of light from afar and a small lit world from close by.
  mote: [`
layout(location = 0) in vec4 mote;
layout(location = 1) in vec3 trait;
uniform mat4 view;
uniform vec2 screen;
uniform vec4 sun;
uniform float density, time, chosen, body, light;
out float shine, heat, world, seed;
flat out vec3 toward;
void main() {
  gl_Position = view * vec4(mote.y * cos(mote.x), mote.z, -mote.y * sin(mote.x), 1);
  float mine = float(gl_InstanceID == int(chosen)), w = max(gl_Position.w, .05);
  heat = mote.w; seed = trait.x;
  float far = (3.4 + 2.4 * trait.x) * clamp(5. / w, .6, 1.6) * density, close = body * (.7 + .6 * trait.x) * trait.z / w;
  float size = max(far, close) * (1. + .8 * mine * smoothstep(12., 4., close));
  world = smoothstep(5., 14., close);
  gl_PointSize = min(size, 250.);
  vec2 to = (sun.xy / max(sun.w, .05) - gl_Position.xy / w) * screen;
  toward = normalize(vec3(to / max(length(to), .001), .35 + clamp((w - sun.w) * .5, -.9, .9)));
  shine = trait.y * light * (.8 + .2 * sin(time * (.5 + 1.2 * heat) + trait.x * 40.)) * (1.15 + 1.6 * mine);
  if (gl_Position.w < .05 || trait.y <= 0.) gl_Position = vec4(2, 2, 2, 1);
}`, `${NOISE}${RAMP}
in float shine, heat, world, seed;
flat in vec3 toward;
out vec4 colour;
void main() {
  vec2 p = gl_PointCoord * 2. - 1.;
  float r = length(p);
  if (r > 1.) discard;
  p.y = -p.y;
  vec3 base = ramp(heat);
  // Afar a point of light with a little air around it, up close a small world of its own.
  vec3 glow = mix(base, vec3(1), .45 * smoothstep(.5, .0, r)) * (1.15 * smoothstep(.62, .2, r) + .3 * (1. - r) * (1. - r));
  float z = sqrt(1. - r * r), lit = smoothstep(-.12, .8, dot(vec3(p, z), toward));
  vec2 on = p / (z + .7) * 2.4 + seed * 37.;
  float land = fbm(on + 1.6 * fbm(on * 1.7 + 9.)), skin = mix(.34, 1.3, smoothstep(.28, .72, land));
  float edge = smoothstep(1., 1. - 2.5 * fwidth(r), r), rim = pow(1. - z, 2.5);
  vec3 ball = (base * (skin * lit * 1.15 + .05) + mix(base, vec3(1), .3) * rim * lit * .9) * edge;
  colour = vec4(mix(glow, ball, world) * shine, 1);
}`],

  passing: [`
layout(location = 0) in vec4 speck;
uniform mat4 view;
uniform vec3 centre, moved, dash;
uniform float light;
out float shine;
const float BOX = 15.;
void main() {
  vec3 p = fract(speck.xyz - moved / BOX) - .5;
  vec3 edge = smoothstep(.5, .36, abs(p));
  gl_Position = view * vec4(p * BOX + centre + dash * speck.w, 1);
  shine = light * edge.x * edge.y * edge.z * (1. - .8 * speck.w) * smoothstep(.4, 3., gl_Position.w);
}`, `
in float shine;
out vec4 colour;
void main() { colour = vec4(vec3(.62, .62, .74) * shine, 1); }`],

  // The outer rings: a year of the rupee, then a year of the RBI rate, ending today.
  ring: [`
layout(location = 0) in vec4 band;                   // how long ago, height, heat, which edge
layout(location = 1) in float slope;
uniform mat4 view;
uniform vec2 screen, slim;                            // the fewest and the most pixels from middle to edge
uniform float turn, radius, width, time, grow, silk;
out float ago, side, heat, near, wide;
void main() {
  ago = band.x; heat = band.z; side = band.w;
  float a = turn - ago * 6.0, twist = silk * .8 * sin(a * 3. + time * .23) * (.6 + .4 * sin(a * 7. - time * .31));
  float r = radius * grow, out_ = side * width * cos(twist) * grow;
  vec4 middle = view * vec4(r * cos(a), band.y * grow, -r * sin(a), 1);
  vec4 edge = view * vec4(out_ * cos(a), side * width * sin(twist) * grow, -out_ * sin(a), 0);
  vec4 along = view * vec4(-r * sin(a), slope * grow, -r * cos(a), 0);
  float w = max(middle.w, .1);
  vec2 way = (along.xy - middle.xy / w * along.w) * screen, across = vec2(-way.y, way.x) / max(length(way), 1e-4);
  // Its width is laid across its own path. Never so thin that it breaks into dots, and never so
  // thick that it covers the day.
  wide = clamp(abs(dot((edge.xy - middle.xy / w * edge.w) / w * screen, across)) * .5, slim.x, slim.y);
  gl_Position = middle + vec4(across * side * wide * 2. / screen * w, 0, 0);
  near = smoothstep(.35, 2.4, middle.w);
}`, `${NOISE}${RAMP}
in float ago, side, heat, near, wide;
uniform float time, light, lift, silk;
out vec4 colour;
void main() {
  float soft = 1. - side * side, along = ago * 46.;
  // The rupee is silk: long threads always sliding towards today.
  float flow = fbm(vec2(along * .5 + time * .10, side * 1.6 + 4.)), thread = value(vec2(along * .8 + time * .22, side * 9. + flow * 5.));
  float fine = smoothstep(4., 8., wide);
  float silken = soft * mix(.62, .12 + 1.5 * pow(thread, 3.) + .8 * flow * flow, fine);
  // The rate is ruled: fine even grooves, with light running through them.
  float groove = .35 + .65 * smoothstep(.35, .75, value(vec2(side * 13., 3.)));
  float drift = value(vec2(along * .45 + time * .16, 7.3));             // a slow light, always passing
  float ruled = mix(soft * (.3 + .4 * drift), smoothstep(1., .8, abs(side)) * (.18 + .5 * drift) * groove * 1.5, fine);
  float age = mix(.12, 1., pow(1. - ago, 1.5)) * smoothstep(0., .012, ago) * smoothstep(1., .9, ago);
  colour = vec4(ramp(heat) * mix(ruled, silken, silk) * age * near * light * (1. + 1.8 * lift), 1);
}`],

  shrink: [COVER, `
in vec2 uv;
uniform sampler2D from;
uniform vec2 texel;
uniform float least;
out vec4 colour;
void main() {
  vec3 c = vec3(0);
  for (int i = 0; i < 4; i++) c += min(texture(from, uv + texel * (vec2(i & 1, i >> 1) * 2. - 1.)).rgb, vec3(6));
  c *= .25;
  colour = vec4(c * smoothstep(least, least * 3. + .001, max(c.r, max(c.g, c.b))), 1);
}`],

  blur: [COVER, `
in vec2 uv;
uniform sampler2D from;
uniform vec2 texel;
out vec4 colour;
void main() {
  vec3 c = texture(from, uv).rgb * .227;
  c += (texture(from, uv + texel * 1.385).rgb + texture(from, uv - texel * 1.385).rgb) * .316;
  c += (texture(from, uv + texel * 3.231).rgb + texture(from, uv - texel * 3.231).rgb) * .0703;
  colour = vec4(c, 1);
}`],

  // At strength 0 this changes nothing, so the galaxy passes into a day without a seam.
  finish: [COVER, `
in vec2 uv;
uniform sampler2D from, near, wide;
uniform float strength;
out vec4 colour;
void main() {
  vec3 c = texture(from, uv).rgb;
  c += strength * (texture(near, uv).rgb * .32 + texture(wide, uv).rgb * .3);
  vec3 bent = mix(c, .5 + .5 * (1. - exp(-(c - .5) * 1.6)), step(.5, c));
  float grain = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5;
  colour = vec4(mix(c, bent, strength) + strength * grain / 110., 1);
}`],
});
