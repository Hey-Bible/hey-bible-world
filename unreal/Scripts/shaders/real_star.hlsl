// A star on an upright square card. UV0 runs from 0 to 1 across and up.
float2 q = (UV0 - 0.5) * 2;
float r = length(q);
float twinkle = 1 + 0.05 * sin(Clock * 5.1) + 0.04 * sin(Clock * 8.7 + 1);
float core = exp(-r * r * 1100) * 26;
float halo = 0.030 / (r * r * 60 + 0.05) * 0.8;
float ray = exp(-abs(q.x) * 95) * exp(-abs(q.y) * 4.6) * 1.5 + exp(-abs(q.y) * 95) * exp(-abs(q.x) * 6.5) * 1.1;
float2 d = float2(q.x + q.y, q.x - q.y) * 0.7071;
ray += (exp(-abs(d.x) * 120) * exp(-abs(d.y) * 12) + exp(-abs(d.y) * 120) * exp(-abs(d.x) * 12)) * 0.5;
float edge = smoothstep(1.0, 0.45, r);
return (float3(1.0, 0.95, 0.86) * core + float3(0.72, 0.84, 1.0) * (halo + ray)) * twinkle * edge;
