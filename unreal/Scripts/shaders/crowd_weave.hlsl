// The threads of the cloth, on a body that turns and bends: the mesh has no tangents that follow it.
float3 n = normalize(Facing) * Side;
float3 dx = ddx(WP), dy = ddy(WP);
float2 ux = ddx(UV), uy = ddy(UV);
float3 px = cross(dy, n), py = cross(n, dx);
float3 u = px * ux.x + py * uy.x, v = px * ux.y + py * uy.y;
float big = max(max(dot(u, u), dot(v, v)), 1e-12);
u /= sqrt(big);
v /= sqrt(big);
return normalize(u * Bump.x + v * Bump.y + n * max(Bump.z, 0.2));
