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
// Bronze with a few slanting glints.
float3 n = normalize(LN), l = LP * 0.01;
float2 uv = float2(abs(n.x) > abs(n.y) ? l.y : l.x, l.z);
float glint = smoothstep(0.88, 0.91, sin((uv.x + uv.y * 0.8) * 1.7));
return lerp(lerp($terracotta$, $wheat-deep$, 0.35), $wheat$, glint * 0.7);
