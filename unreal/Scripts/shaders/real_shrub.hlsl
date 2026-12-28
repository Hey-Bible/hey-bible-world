float3 c = lerp(float3(0.115, 0.115, 0.055), float3(0.215, 0.180, 0.105), smoothstep(0.3, 0.9, frac(UV0.x * 0.4 + Rnd * 0.9)));
c *= lerp(0.35, 1.1, UV0.y);
Nrm = normalize(VN);
Rough = 0.8;
Glow = c * 0.4;
return c;
