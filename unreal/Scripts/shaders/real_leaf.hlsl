// Olive leaves: dull green above, silver below. UV0.x is a random number per leaf, UV0.y how far out it grows.
float3 above = lerp(float3(0.085, 0.105, 0.045), float3(0.135, 0.150, 0.075), UV0.x);
float3 below = float3(0.235, 0.255, 0.185);
float3 c = lerp(above, below, step(0.68, UV0.x) * 0.7) * lerp(0.6, 1.1, UV0.y) * (0.82 + 0.36 * Rnd);
Nrm = normalize(VN);
Rough = 0.62;
Glow = c * float3(0.75, 0.85, 0.35);
return c;
