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
// Slabs of a few colours.
float2 uv = LP.xy * 0.01, cell = uv / float2(4.8, 3.2);
cell.x += 0.5 * fmod(abs(floor(cell.y)), 2);
float pick = T.hash(floor(cell));
float3 c = lerp($cream-deep$, $house$, 0.5);
c = pick > 0.72 ? lerp($house$, $terracotta$, 0.22) : c;
c = pick > 0.88 ? $cream$ : c;
return c;
