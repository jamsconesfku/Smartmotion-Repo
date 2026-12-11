shader_type spatial;
render_mode cull_disabled, diffuse_lambert_wrap, specular_schlick_ggx;
// v1.24.0: the leaves of the near trees. Each tree's crown is about 90 cards, each with a clump of twigs and leaves
// on it (assets/textures/leaves_col.png, scripts/make_leaf_texture.py), so up close a tree has a ragged, leafy outline
// with sky showing through it, instead of a smooth blob. The cards' normals point out from the middle of the crown,
// so the whole crown is lit as one rounded mass (sunlit on one side, shaded on the other) rather than as flat cards.
// The trunk, branches and a darker inner crown are on the tree's other surface (shaders/tree.gdshader).
uniform sampler2D leaves : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float wind = 1.0;
uniform float snow = 0.0;   // v1.28.0: snow on the tops of the crowns

varying vec3 v_wpos;
varying float v_shade;

float h31(vec3 p) { return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }

void vertex() {
	vec3 org = MODEL_MATRIX[3].xyz;
	// the same sway as the rest of the tree, plus a small flutter of each clump
	float sway = (sin(TIME * 1.3 + org.x * 0.07 + org.z * 0.05) + 0.4 * sin(TIME * 2.9 + org.z * 0.11)) * 0.012 * wind;
	float k = max(VERTEX.y - 0.35, 0.0);
	VERTEX.x += sway * k;
	VERTEX.z += sway * 0.6 * k;
	float fl = sin(TIME * 4.7 + dot(VERTEX, vec3(23.0, 17.0, 31.0)) + org.x) * 0.004 * wind;
	VERTEX += NORMAL * fl;
	v_wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_shade = COLOR.a;   // how deep in the crown this clump is (1 outside, darker inside)
}

void fragment() {
	vec4 t = texture(leaves, UV);
	float dist = length(v_wpos - CAMERA_POSITION_WORLD);
	// cards seen almost edge-on would smear the picture into streaks: let them fade out (the face's own direction,
	// from how the position changes across the pixel; NORMAL is the crown's rounded normal, not the card's)
	vec3 fn = normalize(cross(dFdx(v_wpos), dFdy(v_wpos)));
	float edge_on = abs(dot(fn, normalize(CAMERA_POSITION_WORLD - v_wpos)));
	ALPHA = t.a * smoothstep(0.08, 0.32, edge_on);
	// further away the smaller copies of the picture are softer: a lower cut-off keeps the crown as full as up close
	ALPHA_SCISSOR_THRESHOLD = mix(0.5, 0.28, smoothstep(40.0, 400.0, dist));
	// each tree's colour (COLOR.rgb, set per tree) times the leaves' own light and dark (texture mean is about 0.39)
	float tint = h31(floor(v_wpos * 1.3));
	vec3 col = COLOR.rgb * t.rgb * 2.8 * mix(0.92, 1.08, tint);
	col *= mix(0.7, 1.0, v_shade);
	if (snow > 0.0) col = mix(col, vec3(0.8, 0.83, 0.88), snow * 0.5 * smoothstep(0.2, 0.8, dot(NORMAL, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz)));
	ALBEDO = col;
	// the normals point out of the crown on both sides of a card (Godot turns them round for the back face)
	if (!FRONT_FACING) NORMAL = -NORMAL;
	ROUGHNESS = 0.8;
	SPECULAR = 0.12;
	AO = mix(0.6, 1.0, v_shade);
	AO_LIGHT_AFFECT = 0.25;
	BACKLIGHT = vec3(0.20, 0.27, 0.06);   // sun shining through the leaves
}
