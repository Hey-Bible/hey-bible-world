// The light that grows beside the altar before the angel is there: the glow and the rays of story_aura.hlsl, on an upright card. UV0 runs from 0 to 1 across and up.
float2 q = (UV0 - 0.5) * 2 * float2(0.95, 1.30);
float body = length(float2(q.x, q.y - clamp(q.y, -0.62, 0.52)));
float glow = 0.95 * exp(-pow(body / 0.34, 2)) + 0.30 * exp(-pow(body / 0.60, 2));
float2 p = q - float2(0, 0.30);
float r = length(p), w = atan2(p.y, p.x) / 6.28318 * 24 + 0.15 * sin(Clock * 0.35), k = floor(w + 0.5);
float comes = smoothstep(0.0, 0.5, Glory), edge = length(q / float2(0.95, 1.30));
float reach = ((fmod(abs(k), 2) < 0.5 ? 0.97 : 0.80) + 0.02 * sin(Clock * 1.3 + k * 2.4)) * lerp(0.35, 1, comes);  // the rays grow out of it
float wide = 0.065 * saturate(1 - edge / reach), across = abs(w - k) * r * 6.28318 / 24;
float ray = smoothstep(wide + 0.016, wide - 0.016, across) * smoothstep(reach, reach - 0.25, edge);
float ground = smoothstep(-0.90, -0.25, q.y);
Cover = ground * saturate(max(glow, ray * 0.80)) * smoothstep(1.0, 0.9, edge) * 0.9 * comes * step(Glory, 0.575);  // from 0.6 on the angel is there, with his own light
return $light-core$;
