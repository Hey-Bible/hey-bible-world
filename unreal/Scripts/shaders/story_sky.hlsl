struct Tools
{
    float hash(float2 i) { float3 q = frac(float3(i.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return frac((q.x + q.y) * q.z); }
    float noise(float2 x)
    {
        float2 i = floor(x), f = frac(x);
        f = f * f * (3 - 2 * f);
        return lerp(lerp(hash(i), hash(i + float2(1, 0)), f.x), lerp(hash(i + float2(0, 1)), hash(i + 1), f.x), f.y);
    }
    float fbm(float2 x) { return (noise(x) * 8 + noise(x * 2.03 + 17) * 4 + noise(x * 4.1 + 41) * 2 + noise(x * 8.2 + 73)) / 15; }
} T;
float3 d = normalize(WP - Cam);
float up = saturate(d.z);
float3 c = lerp(lerp($cream$, $sky$, 0.35), $sky$, smoothstep(0.02, 0.16, up));
c = lerp(c, $sky$ * float3(0.86, 0.93, 0.98), smoothstep(0.2, 0.55, up));
// Flat clouds with round tops and level feet.
float turn = atan2(d.y, d.x) * 7;
for (int k = 0; k < 2; k++)
{
    float foot = 0.075 + 0.085 * k;
    float puff = 0;
    for (int j = -2; j <= 2; j++)
    {
        float i = floor(turn * (1.6 - 0.5 * k)) + j;
        float2 mid = float2(i + T.hash(float2(i, k + 5)), 0);
        float r = lerp(0.35, 1.0, T.hash(float2(i, k + 9))) * step(0.42, T.noise(float2(i * 0.23, k * 7 + 2)));
        float2 q = float2(turn * (1.6 - 0.5 * k), (up - foot) * 26);
        puff = max(puff, step(length(q - mid), r) * step(0, q.y));
    }
    c = lerp(c, lerp($cream$, $sky$, 0.12), puff * 0.9);
}
return c;
