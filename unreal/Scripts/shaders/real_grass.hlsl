float3 c = lerp(float3(0.36, 0.285, 0.145), float3(0.150, 0.165, 0.065), smoothstep(0.45, 0.8, frac(UV0.x * 0.5 + Rnd * 0.8)));
c *= lerp(0.45, 1.1, UV0.y);
Nrm = normalize(VN);
Rough = 0.8;
Glow = c * 0.6;
return c;
