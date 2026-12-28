// The angel of the Lord, only ever light: a tall, soft blaze. UV0 is metres right and up from its middle.
float2 q = UV0 / max(0.35 + 0.65 * Glory, 0.01);
float r = length(q), w = atan2(q.y, q.x);
float shimmer = 1 + 0.05 * sin(Clock * 2.3) + 0.03 * sin(Clock * 5.7 + 1);
float heart = exp(-(q.x * q.x / 0.022 + q.y * q.y / 0.9));
float body = exp(-(q.x * q.x / 0.17 + q.y * q.y / 1.5));
// Fine rays that drift slowly.
float rays = 0;
for (int k = 0; k < 4; k++) rays += sin(w * (9 + 7 * k) + k * 2.1 + Clock * (0.10 + 0.05 * k) * (k % 2 ? 1 : -1));
rays = pow(saturate(0.5 + rays * 0.16), 3);
float3 c = float3(1.0, 0.95, 0.84) * heart * 7 + float3(1.0, 0.83, 0.56) * body * 1.7;
c += float3(1.0, 0.74, 0.42) * (rays * 0.55 * exp(-r / 1.6) + 0.30 * exp(-r / 1.2));
Cover = Glory * smoothstep(6.8, 4.5, r);
return c * shimmer * Glory * smoothstep(6.8, 4.5, r);
