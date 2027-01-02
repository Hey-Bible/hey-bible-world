// The light around an angel who looks like a man: a soft glow close to him and straight rays, as on a sticker. It is drawn on the far side of
// a hull around him, so he stands before it from wherever somebody looks.
float3 v = normalize(WP - Cam), away = Middle - Cam;
float3 off = Cam + v * dot(away, v) - Middle;  // from his middle to where this line of sight passes him
float3 side = normalize(cross(float3(0, 0, 1), v)), up = cross(v, side);
float2 q = float2(dot(off, side), dot(off, up)) / 100;
// How far it is from the line between his knees and his head.
float body = length(float2(q.x, q.y - clamp(q.y, -0.62, 0.52)));
float glow = 0.95 * exp(-pow(body / 0.34, 2)) + 0.30 * exp(-pow(body / 0.60, 2));
// Every second ray is shorter. They start at his chest.
float2 p = q - float2(0, 0.30);
float r = length(p), w = atan2(p.y, p.x) / 6.28318 * 24 + 0.15 * sin(Clock * 0.35), k = floor(w + 0.5);
float edge = length(q / float2(0.95, 1.30)), reach = (fmod(abs(k), 2) < 0.5 ? 0.97 : 0.80) + 0.02 * sin(Clock * 1.3 + k * 2.4);
float wide = 0.065 * saturate(1 - edge / reach), across = abs(w - k) * r * 6.28318 / 24;
float ray = smoothstep(wide + 0.016, wide - 0.016, across) * smoothstep(reach, reach - 0.25, edge);  // soft, because the middle is a centimetre off here and there
float ground = smoothstep(-90, -25, WP.z - Middle.z);  // it fades toward the floor, or the hull would cut a hard line into it
Cover = (Side < 0 ? 1 : 0) * ground * saturate(max(glow, ray * 0.80)) * smoothstep(1.0, 0.9, edge) * (0.75 + 0.25 * Glory);
Cover *= smoothstep(125, 190, length(Cam.xy - Middle.xy));  // somebody who stands in his light still sees the others
return $light-core$;
