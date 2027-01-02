// The light that grows beside the altar before the angel is there: the soft shine of real_aura.hlsl, on an upright card. UV0 runs from 0 to 1 across and up.
float2 q = (UV0 - 0.5) * 2;
float r = length(q), comes = smoothstep(0.0, 0.5, Glory);
float shimmer = 1 + 0.04 * sin(Clock * 1.7) + 0.02 * sin(Clock * 4.3 + 1);
float glow = (exp(-r * r * 4.2) - exp(-4.2)) * smoothstep(1.0, 0.7, r) + 0.9 * exp(-dot(q * float2(5.5, 2.6), q * float2(5.5, 2.6)));
Cover = 0;
return float3(1.0, 0.84, 0.58) * glow * 1.4 * shimmer * comes * smoothstep(-0.80, -0.25, q.y) * step(Glory, 0.575);  // from 0.6 on the angel is there, with his own light
