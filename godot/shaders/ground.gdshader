shader_type spatial;
render_mode cull_back, diffuse_burley, specular_schlick_ggx;
// The ground: a ring mesh that follows the camera; heights come from the real elevation data.
// Colour is a real satellite photo (Copernicus Sentinel-2) inside the 32.8 km square, and the painted
// countryside beyond it. Up close, free CC0 photo textures (ambientCG) add grain and bumps, chosen by land cover.
uniform sampler2D heightmap : filter_linear_mipmap, repeat_enable;   // with mipmaps (v1.17.1): far rings read smoothed heights
// v1.17.1: the real curve of the Earth beyond 8 km (the scenery stops before that), so the horizon sits where it
// really is and the ground goes over it instead of ending at an edge
uniform float earth_r = 6371000.0;
uniform float curve_from = 8000.0;
uniform vec2 curve_centre = vec2(0.0);   // the camera's x, z (World.follow)
uniform float flat_h = 45.0;   // beyond the real 32 km map the ground levels out (it used to repeat the map's hills)
uniform sampler2D ortho : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D landcover : filter_linear_mipmap, repeat_disable;   // r trees, g built-up, b water, a grassland
uniform sampler2D far_map : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_col : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_col : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_col : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete_col : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D cloud_map : filter_linear, repeat_enable;           // cloud cover, for cloud shadows
uniform sampler2D roofmask : filter_linear_mipmap, repeat_disable;
// v1.24.0 (scripts/build_fields.py, 8 m over the whole square): which way each field is farmed, so the tramlines and
// drill rows run along the field as they really do. 0 = not a field; 1..255 = 0..180 degrees from x towards +z
uniform sampler2D field_dir : filter_nearest, repeat_disable;
uniform bool has_field_dir = false;
// v1.17.0 (scripts/build_urban.py, OS open data, 8 m over the whole square): r built-up area, g road surface,
// b how built up (share under roofs), a main road
uniform sampler2D urban : filter_linear_mipmap, repeat_disable;
uniform bool has_urban = false;     // where the real buildings stand (8 m pixels)
uniform float roof_fade = 7000.0;
uniform int debug_view = 0;         // test option --ground_debug: 1 shows the fine detail, the fades and built-up land   // the 3D buildings are drawn this far: beyond it the photo's roofs stay
uniform float cell = 32.0;
uniform float size_cells = 1024.0;
uniform float half_size = 16384.0;
uniform float far_size = 163840.0;
uniform float y_bias = 0.0;
uniform float ring_cell = 8.0;
uniform vec3 haze_col = vec3(0.30, 0.36, 0.45);   // the horizon haze (World._apply_light), as a ground colour   // this ring's triangle size (v1.17.1)
uniform vec4 rw = vec4(0.848, -0.530, 1448.0, 46.0);   // runway dir.x, dir.z, length, width
uniform float exposure = 1.12;
uniform float saturation = 0.98;
uniform float cloud_shadow = 0.0;
uniform vec2 cloud_offset = vec2(0.0);
uniform float cloud_scale = 1.0;
uniform float cloud_cover = 0.5;
uniform float snow = 0.0;              // v1.28.0: snow cover (Santa's sleigh), 0..1
uniform vec2 shadow_shift = vec2(0.0);   // where the cloud above a point is, along the sun direction

#include "res://shaders/detail.gdshaderinc"

varying vec3 v_world;

float h21g(vec2 q) { return fract(sin(dot(q, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 q) {
	vec2 i = floor(q); vec2 f = fract(q); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21g(i), h21g(i + vec2(1.0, 0.0)), f.x), mix(h21g(i + vec2(0.0, 1.0)), h21g(i + vec2(1.0, 1.0)), f.x), f.y);
}

float flatten_out(vec2 xz, float h) {
	float e = max(abs(xz.x), abs(xz.y));
	return mix(h, flat_h, smoothstep(half_size - 1500.0, half_size + 4000.0, e));
}
float hgt_coarse(vec2 xz) {
	vec2 uv = (xz / cell + size_cells * 0.5 + 0.5) / size_cells;
	return flatten_out(xz, texture(heightmap, uv).r);
}
// in the vertex shader: the far rings (big triangles) read the smoothed heights, so distant hills don't pop
// when the rings move on with you
float hgt_v(vec2 xz, float rc) {
	vec2 uv = (xz / cell + size_cells * 0.5 + 0.5) / size_cells;
	float lod = max(log2(rc / cell), 0.0);
	float h = flatten_out(xz, textureLod(heightmap, uv, lod).r);
	float w = d_weight(xz);
	return w > 0.0 ? mix(h, d_height(xz), w) : h;
}
float hgt(vec2 xz) {
	float h = hgt_coarse(xz);
	float w = d_weight(xz);
	return w > 0.0 ? mix(h, d_height(xz), w) : h;
}

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float h = hgt_v(wp.xz, ring_cell);
	// measured from the camera as World.follow sets it, not CAMERA_POSITION_WORLD: in the sun's shadow pass that is the
	// shadow camera, so the ground there was bent differently from the ground you see, and the rings' edges cast long
	// false shadows (v1.24.0)
	float dd = max(length(wp.xz - curve_centre) - curve_from, 0.0);
	VERTEX.y = h + y_bias - dd * dd / (2.0 * earth_r) - MODEL_MATRIX[3].y;
	v_world = vec3(wp.x, h, wp.z);
	float e = max(cell, ring_cell) * 0.5;
	float hl = hgt_v(wp.xz - vec2(e, 0.0), ring_cell); float hr = hgt_v(wp.xz + vec2(e, 0.0), ring_cell);
	float hu = hgt_v(wp.xz - vec2(0.0, e), ring_cell); float hd = hgt_v(wp.xz + vec2(0.0, e), ring_cell);
	NORMAL = normalize(vec3(hl - hr, 2.0 * e, hu - hd));
	TANGENT = normalize(vec3(1.0, 0.0, 0.0) - NORMAL * NORMAL.x);
	BINORMAL = normalize(vec3(0.0, 0.0, 1.0) - NORMAL * NORMAL.z);
}

// smooth (cubic) sampling of the photo up close, so its 8 m squares don't show as blocks: 4 filtered taps
vec4 cubic_w(float v) {
	vec4 n = vec4(1.0, 2.0, 3.0, 4.0) - v;
	vec4 s = n * n * n;
	float x = s.x; float y = s.y - 4.0 * s.x; float z = s.z - 4.0 * s.y + 6.0 * s.x;
	return vec4(x, y, z, 6.0 - x - y - z) * (1.0 / 6.0);
}
vec3 bicubic(sampler2D t, vec2 uv, float size) {
	uv = uv * size - 0.5;
	vec2 fxy = fract(uv);
	uv -= fxy;
	vec4 xc = cubic_w(fxy.x); vec4 yc = cubic_w(fxy.y);
	vec4 c = uv.xxyy + vec2(-0.5, 1.5).xyxy;
	vec4 s = vec4(xc.xz + xc.yw, yc.xz + yc.yw);
	vec4 off = (c + vec4(xc.yw, yc.yw) / s) / size;
	vec3 s0 = textureLod(t, off.xz, 0.0).rgb; vec3 s1 = textureLod(t, off.yz, 0.0).rgb;
	vec3 s2 = textureLod(t, off.xw, 0.0).rgb; vec3 s3 = textureLod(t, off.yw, 0.0).rgb;
	float sx = s.x / (s.x + s.y); float sy = s.z / (s.z + s.w);
	return mix(mix(s3, s2, sx), mix(s1, s0, sx), sy);
}

// how much a colour looks like bare soil or ripe crop (yellow-brown rather than green)
float wsoil_hint(vec3 c) { return clamp((c.r - c.g) * 6.0 + 0.5, 0.0, 1.0); }

// sample a tiling texture twice at different scales and angles so the repeat can't be seen
vec3 tile2(sampler2D t, vec2 p, float s) {
	vec2 q = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * p;
	return mix(texture(t, p / s).rgb, texture(t, q / (s * 2.7) + 0.37).rgb, 0.4);
}
// detail as a brightness multiplier around 1, so the satellite colour is kept and only the grain is added
vec3 grain(sampler2D t, vec2 p, float s) {
	vec3 c = tile2(t, p, s);
	vec3 avg = textureLod(t, vec2(0.5), 12.0).rgb + 0.02;
	vec3 g = c / avg;
	return mix(vec3(dot(g, vec3(0.333))), g, 0.35);   // keep the grain, drop the texture's own colour cast
}

void fragment() {
	vec2 p = v_world.xz;
	float dist = length(v_world - CAMERA_POSITION_WORLD);
	// the slope worked out per pixel from the height data (v1.14.0): the coarse far rings (128-2048 m
	// triangles) used to light whole hillsides flat; now every valley and ridge is shaded as on the map
	{
		float e = cell;
		float dwn = d_weight(p);
		vec3 nw;
		if (has_detail_n && dwn >= 0.999) {
			nw = d_normal(p);   // the baked slope map: one read instead of about 20 (v1.17.0, smoother VR)
		} else {
			if (dwn > 0.0) e = clamp(dist * 0.0035, 2.0, max(cell, 2.0));
			float hl = hgt(p - vec2(e, 0.0)); float hr = hgt(p + vec2(e, 0.0));
			float hu = hgt(p - vec2(0.0, e)); float hd = hgt(p + vec2(0.0, e));
			nw = normalize(vec3(hl - hr, 2.0 * e, hu - hd));
			if (has_detail_n && dwn > 0.0) nw = normalize(mix(nw, d_normal(p), dwn));
		}
		vec3 tw = normalize(vec3(1.0, 0.0, 0.0) - nw * nw.x);
		vec3 bw = normalize(vec3(0.0, 0.0, 1.0) - nw * nw.z);
		NORMAL = normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz);
		TANGENT = normalize((VIEW_MATRIX * vec4(tw, 0.0)).xyz);
		BINORMAL = normalize((VIEW_MATRIX * vec4(bw, 0.0)).xyz);
	}
	vec2 ouv = p / (2.0 * half_size) + 0.5;
	float edge = max(abs(p.x), abs(p.y));
	float inside = 1.0 - smoothstep(half_size - 1800.0, half_size - 150.0, edge);

	vec3 photo = texture(ortho, ouv).rgb;
	float dw = d_weight(p);
	vec4 dm = vec4(0.0);
	if (dw < 1.0) {
		if (dist < 1800.0 && inside > 0.99) {
			photo = mix(bicubic(ortho, ouv, 4096.0), photo, smoothstep(1200.0, 1800.0, dist));
		}
		// close up: sharpen the 10 m photo a little (hedges, tracks and field edges read crisper)
		float near = 1.0 - smoothstep(600.0, 2600.0, dist);
		vec3 soft = textureLod(ortho, ouv, 2.0).rgb;
		photo = max(photo + (photo - soft) * 0.45 * near, vec3(0.0));
	}
	if (dw > 0.0) {
		// the 1 m picture: real tree crowns, roads, water and field texture (EA LIDAR and OS OpenMap Local)
		vec2 duv = d_uv(p);
		photo = mix(photo, texture(detail_photo, duv).rgb, dw);
		dm = texture(detail_mask, duv);
	}
	// the 3D buildings stand here: paint over the photo's blurry roofs with garden and street colours
	// (in the detail square the sharp OS outline, where the 3D buildings' own map has a building too)
	float rm0 = texture(roofmask, ouv).r;
	float rm = mix(rm0, dm.a * smoothstep(0.1, 0.4, rm0), dw) * inside * (1.0 - smoothstep(roof_fade * 0.8, roof_fade, dist));
	if (rm > 0.01) {
		vec3 around = textureLod(ortho, ouv, 4.0).rgb;
		vec3 yard = mix(around * vec3(0.78, 0.9, 0.72), vec3(0.11, 0.15, 0.08), 0.45);
		yard *= 0.85 + 0.3 * vnoise(p / 6.0);
		photo = mix(photo, yard, clamp(rm * 1.15, 0.0, 1.0));
	}
	float l = dot(photo, vec3(0.3, 0.59, 0.11));
	photo = mix(vec3(l), photo, saturation) * exposure;
	photo.g *= 1.03;
	vec3 farc = texture(far_map, p / far_size + 0.5).rgb;
	// (v1.17.1) the painted countryside beyond the real map, calmer: its blotches read as a pattern from high up
	farc = mix(farc, textureLod(far_map, p / far_size + 0.5, 9.0).rgb, 0.55);
	vec3 col = mix(farc, photo, inside);
	vec4 lc = texture(landcover, ouv) * inside;
	lc.r = mix(lc.r, dm.r, dw);
	lc.b = mix(lc.b, dm.b, dw);
	float road = dm.g * dw;
	// towns (v1.17.0): streets, pavements, roofs and gardens instead of open grass; sharp roads everywhere
	float town = 0.0;
	float pave = 0.0;
	float lawn = 0.0;
	float drive = 0.0;
	if (has_urban) {
		vec4 ub = texture(urban, ouv) * inside;
		town = ub.r * smoothstep(0.04, 0.3, ub.b);   // inside a town and among houses (not the airfield or parks)
		float road8 = ub.g * (1.0 - dw);             // outside the 1 m square: OS roads at 8 m
		float near_road = textureLod(urban, ouv, 2.0).g * inside;
		vec4 dm_soft = dw > 0.0 ? textureLod(detail_mask, d_uv(p), 2.5) : vec4(0.0);
		// pavements: a pale strip beside the roads in towns
		pave = clamp((max(near_road * (1.0 - dw), dm_soft.g * dw) - max(road8, road)) * 3.0, 0.0, 1.0) * town;
		vec3 tar = mix(vec3(0.085, 0.087, 0.092), vec3(0.055, 0.056, 0.06), ub.a);
		col = mix(col, tar * (0.9 + 0.2 * vnoise(p / 9.0)), clamp(road8 * 1.4, 0.0, 1.0));
		road = max(road, clamp(road8 * 1.4, 0.0, 1.0));
		col = mix(col, vec3(0.25, 0.245, 0.23) * (0.85 + 0.3 * vnoise(p / 3.0)), pave * 0.55);
		// v1.23.0 (Sam: the ground between the houses looked smudged): gardens are lawns with real grass, drives and
		// patios are paving close round each house, instead of the blurry satellite colour with concrete grain over it
		float near_bld = dw > 0.0 ? textureLod(detail_mask, d_uv(p), 1.6).a : textureLod(roofmask, ouv, 1.0).r;
		drive = clamp(near_bld * 1.8 - rm * 1.6 - 0.25, 0.0, 1.0) * town * (1.0 - road) * (1.0 - pave);
		drive *= smoothstep(0.35, 0.65, vnoise(p / 4.0) * 0.5 + 0.5 * vnoise(p / 11.0 + 3.0) + 0.15);   // not round every side
		lawn = town * (1.0 - road) * (1.0 - pave) * (1.0 - drive);
		float g2 = vnoise(p / 7.0) * 0.6 + vnoise(p / 2.6 + 4.0) * 0.4;
		vec3 lawn_col = mix(vec3(0.105, 0.165, 0.055), col * vec3(0.8, 0.95, 0.7), 0.3) * (0.86 + 0.28 * g2);
		// borders, shrubs and hedges: darker patches here and there
		lawn_col = mix(lawn_col, vec3(0.05, 0.075, 0.03), smoothstep(0.66, 0.82, vnoise(p / 3.1 + 7.0)) * 0.7);
		col = mix(col, lawn_col, lawn * 0.85);
		col = mix(col, vec3(0.23, 0.22, 0.205) * (0.82 + 0.3 * vnoise(p / 1.8)), drive * 0.75);
	}

	// runway: real tarmac colour, cleaner than the 10 m photo
	vec2 rd = rw.xy; vec2 rp = vec2(-rd.y, rd.x);
	float ru = dot(p, rd); float rv = dot(p, rp);
	float runway = (1.0 - smoothstep(rw.z * 0.5 - 2.0, rw.z * 0.5 + 2.0, abs(ru))) * (1.0 - smoothstep(rw.w * 0.5 - 0.5, rw.w * 0.5 + 1.5, abs(rv)));
	col = mix(col, vec3(0.20, 0.205, 0.21), runway * 0.85);
	runway = max(runway, road);   // roads get the tarmac texture too (their colour is already in the picture)

	// what kind of surface: green plants, bare/ripe fields, built-up, tarmac
	float green = clamp((col.g - max(col.r, col.b)) * 9.0 + 0.3, 0.0, 1.0);
	// built-up land that looks green in the photo is grass (the airfield, parks, playing fields)
	float built = clamp(lc.g, 0.0, 1.0) * (1.0 - runway) * (1.0 - 0.6 * rm) * (1.0 - 0.85 * green);
	built = max(built * (1.0 - lawn), max(pave, drive)) * (1.0 - runway);   // towns: lawns are grass, drives and pavements paving
	float grassy = max(max(green, lc.a), lawn);
	float wgrass = (1.0 - built) * (1.0 - runway) * grassy;
	float wsoil = (1.0 - built) * (1.0 - runway) * (1.0 - grassy);

	float fade = 1.0 - smoothstep(250.0, 2200.0, dist);
	// arable fields (not woods, grassland, water, towns, roofs or the runway)
	float arable = clamp(1.0 - (lc.r + lc.g + lc.b + lc.a) * 1.5, 0.0, 1.0) * (1.0 - runway) * (1.0 - rm) * (1.0 - town);
	// patches inside the fields (soil, crop and grass vary over tens of metres, not in 10 m squares)
	float mfade = 1.0 - smoothstep(1500.0, 6000.0, dist);
	if (mfade > 0.001) {
		float m = vnoise(p / 23.0) * 0.6 + vnoise(p / 71.0 + 5.0) * 0.4;
		col *= mix(1.0, 0.9 + 0.2 * m, mfade * (1.0 - runway) * (1.0 - 0.5 * built) * (1.0 - town));
		// detail between the photo's 10 m and the textures' few metres: tufts, patches and worn ground,
		// drawn here (not from a texture) so it stays sharp when seen at a low angle from the air
		float dfade = (1.0 - smoothstep(200.0, 1600.0, dist)) * (1.0 - runway) * (1.0 - 0.5 * built);
		if (dfade > 0.001) {
			vec2 w = p + vec2(vnoise(p / 13.0), vnoise(p / 13.0 + 9.0)) * 6.0;
			float d = vnoise(w / 3.3) * 0.55 + vnoise(w / 8.5 + 3.0) * 0.45;
			d = smoothstep(0.2, 0.8, d);
			// (v1.24.0) calmer in crops: a sown field is even, its pattern runs along the rows (drawn below), not in blotches
			col *= mix(1.0, 0.76 + 0.48 * d, dfade * 0.85 * (1.0 - 0.6 * arable));
			col = mix(col, col * vec3(1.06, 1.0, 0.86), smoothstep(0.62, 0.8, d) * dfade * 0.6 * wsoil_hint(col));
		}
	}
	// arable fields: the pairs of tractor tracks ("tramlines", 24 m apart) that show from the air. Since v1.24.0 they
	// run along each real field (field_dir), with the drill rows and the long streaks a sown field has; before, the
	// direction came from noise and ignored the field edges
	if (arable > 0.01 && dist < 4000.0) {
		float fdv = has_field_dir ? texture(field_dir, ouv).r * step(0.999, inside) : 0.0;
		float ang = fdv > 0.002 ? (fdv * 255.0 - 1.0) / 254.0 * 3.14159265 + 1.5707963 : vnoise(p / 1100.0 + 2.0) * 6.2832;
		vec2 across = vec2(cos(ang), sin(ang));
		float u = dot(p, across);
		float v = dot(p, vec2(-across.y, across.x));
		float af = arable * (1.0 - smoothstep(2500.0, 4000.0, dist));
		float fw = fwidth(u);
		float m = mod(u, 24.0);
		float d = min(min(m, 24.0 - m), abs(m - 1.9));
		float line = (1.0 - smoothstep(0.2, 0.55 + fw, d)) * (1.0 - smoothstep(0.8, 3.0, fw));
		// the wheels flatten the crop down to the soil: brown in a green crop, shadowed in a ripe one
		float g_hint = clamp((col.g - col.r) * 8.0 + 0.5, 0.0, 1.0);
		vec3 track = mix(col * vec3(0.7, 0.64, 0.56), col * vec3(0.95, 0.78, 0.6), g_hint);
		col = mix(col, track, line * af);
		// long streaks along the rows (drill and sprayer passes, swaths): fade out before they would shimmer
		float sf = af * (1.0 - smoothstep(0.5, 2.5, fw));
		if (sf > 0.001) {
			float st = vnoise(vec2(u / 2.2, v / 55.0)) * 0.6 + vnoise(vec2(u / 0.7, v / 18.0) + 7.0) * 0.4;
			col *= mix(1.0, 0.88 + 0.24 * st, sf);
		}
		// the drill rows themselves, 25 cm apart, only where a pixel is small enough to show them
		float rf = af * (1.0 - smoothstep(0.03, 0.1, fw));
		if (rf > 0.001) {
			col *= 1.0 + 0.12 * sin(u * 25.1327) * rf;
		}
	}
	if (fade > 0.001) {
		// a coarse layer of the ground textures too, breaking up the smooth patches between photo pixels
		col *= mix(vec3(1.0), grain(grass_col, p, 19.0) * wgrass + grain(soil_col, p, 23.0) * wsoil + vec3(built + runway), 0.35 * fade);
		vec3 g = grain(grass_col, p, 3.0) * wgrass + grain(soil_col, p, 4.0) * wsoil
			+ grain(concrete_col, p, 5.0) * built + grain(asphalt_col, p, 5.0) * runway;
		col *= mix(vec3(1.0), g, 0.75 * fade * (1.0 - 0.45 * arable));
		vec3 n = tile2(grass_nrm, p, 3.0) * wgrass + tile2(soil_nrm, p, 4.0) * wsoil
			+ tile2(concrete_nrm, p, 5.0) * built + tile2(asphalt_nrm, p, 5.0) * runway;
		NORMAL_MAP = n;
		NORMAL_MAP_DEPTH = 1.2 * fade;
	}
	// woods read darker from above; the 3D trees stand on top of them nearby (the 1 m picture has them already)
	col *= 1.0 - 0.12 * lc.r * (1.0 - dw);

	// water: dark, glassy, rippling
	float water = smoothstep(0.35, 0.7, lc.b);
	if (water > 0.0) {
		col = mix(col, vec3(0.05, 0.09, 0.08), water * 0.8);
		vec2 wv = vec2(sin(p.x * 0.7 + TIME * 1.3) + sin(p.y * 0.9 - TIME * 1.1), cos(p.x * 0.5 - TIME * 0.9) + cos(p.y * 0.6 + TIME * 1.4));
		float wf = 1.0 - smoothstep(60.0, 600.0, dist);
		wv += vec2(sin(dot(p, vec2(2.3, 1.7)) + TIME * 2.9) + sin(dot(p, vec2(-1.9, 3.1)) - TIME * 3.4), cos(dot(p, vec2(3.3, -1.2)) + TIME * 3.1) + cos(dot(p, vec2(1.1, 2.7)) - TIME * 2.6)) * 0.45 * wf;
		NORMAL_MAP = mix(NORMAL_MAP, normalize(vec3(wv * 0.04, 1.0)) * 0.5 + 0.5, water);
		NORMAL_MAP_DEPTH = mix(NORMAL_MAP_DEPTH, 1.0, water);
	}
	// snow (v1.28.0): fields and gardens white, woods and towns patchy, the runway and roads cleared, water dark
	if (snow > 0.0) {
		float drift = vnoise(p / 23.0) * 0.6 + vnoise(p / 4.7) * 0.4;
		float cover = snow * (1.0 - water) * (1.0 - 0.85 * runway) * (1.0 - 0.45 * built) * (1.0 - 0.35 * lc.r);
		cover *= smoothstep(0.15, 0.45, drift + 0.35 * (1.0 - built));
		col = mix(col, vec3(0.78, 0.82, 0.88) * (0.94 + 0.06 * drift), clamp(cover, 0.0, 1.0));
	}
	// shadows of the clouds drifting over the ground
	if (cloud_shadow > 0.0) {
		float c = texture(cloud_map, (p + shadow_shift + cloud_offset) / (cloud_scale * 24000.0)).r;
		float sh = smoothstep(1.0 - cloud_cover, 1.0 - cloud_cover + 0.18, c);
		col *= 1.0 - cloud_shadow * sh;
	}
	// far away (v1.17.1): fields are too small to see, so the land's pattern evens out, and the air in between turns
	// it to haze towards the horizon (strongest from high up, where the fog itself is thin)
	float far_k = smoothstep(8000.0, 80000.0, dist);
	if (far_k > 0.0) {
		vec3 avg = mix(textureLod(far_map, p / far_size + 0.5, 9.0).rgb, textureLod(ortho, ouv, 6.0).rgb * exposure, inside);
		col = mix(col, mix(col, avg, 0.85), far_k);
		col = mix(col, haze_col, smoothstep(25000.0, 350000.0, dist) * 0.9);
	}
	ALBEDO = col;
	if (debug_view == 1) {
		vec2 w = p + vec2(vnoise(p / 13.0), vnoise(p / 13.0 + 9.0)) * 6.0;
		ALBEDO = vec3(vnoise(w / 3.3), 1.0 - smoothstep(200.0, 1600.0, dist), built);
	}
	ROUGHNESS = mix(mix(0.92, 0.75, runway + built * 0.5), 0.05, water);
	SPECULAR = mix(0.3, 0.6, water);
}
