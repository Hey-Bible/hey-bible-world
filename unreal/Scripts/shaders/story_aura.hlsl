// The light around an angel who looks like a man: a bright heart and rays, as on a sticker. It is drawn on the far side of a hull around him,
// so he stands before it from wherever somebody looks.
float3 v = normalize(Cam - WP), n = normalize(VN);
float facing = abs(dot(n, v));
float r = sqrt(saturate(1 - facing * facing)) * (1 + 0.012 * sin(Clock * 2.1));
float soft = max(fwidth(r), 0.002);
// Where around him this is, as he is seen: 0 is to the side.
float3 side = normalize(cross(float3(0, 0, 1), v)), up = cross(v, side);
float turn = atan2(dot(n, up), dot(n, side)) / 6.28318 * 22, k = floor(turn + 0.5);
float tip = 1 - 2 * abs(turn - k);  // 1 in the middle of a ray, 0 between two
float reach = lerp(0.70, fmod(abs(k), 2) < 0.5 ? 0.985 : 0.88, smoothstep(0.0, 1.0, tip)) + 0.012 * sin(Clock * 1.3 + k * 2.4);
float heart = smoothstep(0.52 + soft, 0.52 - soft, r), ring = smoothstep(0.68 + soft, 0.68 - soft, r), rays = smoothstep(reach, reach - 2 * soft, r);
Cover = (Side < 0 ? 1 : 0) * max(max(heart * 0.88, ring * 0.66), rays * 0.46) * (0.72 + 0.28 * Glory);
return lerp($light$, $light-core$, max(heart, 0.6 * ring));
