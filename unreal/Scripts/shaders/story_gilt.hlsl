// The same gold as the plates, but lighter and plain, so that pillars and vessels stand out from the walls.
float3 n = normalize(LN);
return lerp($wheat$, $light$, 0.34 + 0.18 * n.z);
