// The angel of the Lord, only ever light: a tall star with rays. UV0 is metres right and up from its middle.
float2 q = UV0 / max(0.35 + 0.65 * Glory, 0.01) / (1 + 0.02 * sin(Clock * 2.3));
float r = length(q), w = atan2(q.y, q.x);
float beat = 1 + 0.03 * sin(Clock * 2.9);
float3 c = 0;
float cover = 0;
// Rays, every second one shorter.
float n = 20, k = floor(w / 6.28318 * n + 0.5), off = abs(w - k * 6.28318 / n) * r;
float reach = (fmod(abs(k), 2) < 0.5 ? 3.3 : 2.4) * beat;
float ray = step(off, 0.10 * saturate(1 - r / reach)) * step(0.4, r);
cover = max(cover, ray * 0.55);
// Three stars inside each other, tall and with sides that curve inwards.
float2 a = abs(q);
float s0 = pow(a.x / 1.5, 0.62) + pow(a.y / 2.35, 0.62), s1 = pow(a.x / 1.0, 0.70) + pow(a.y / 1.95, 0.70), s2 = pow(a.x / 0.6, 0.78) + pow(a.y / 1.6, 0.78);
c = $light$;
cover = max(cover, smoothstep(1.02, 0.98, s0) * 0.6);
cover = max(cover, smoothstep(1.02, 0.98, s1) * 0.9);
float heart = smoothstep(1.02, 0.98, s2);
c = lerp(c, $light-core$, heart);
cover = max(cover, heart);
float glow = exp(-r * r / 6.5) * 0.55;
c = lerp($light-edge$, c, saturate(cover / max(cover + glow * (1 - cover), 0.001)));
Cover = saturate(cover + glow * (1 - cover)) * Glory;
return c;
