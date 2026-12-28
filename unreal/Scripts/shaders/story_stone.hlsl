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
// Plain plaster with a few drawn stones, as an illustrator would hint at a stone wall.
float3 n = normalize(LN), l = LP * 0.01;
float2 uv = float2(abs(n.x) > abs(n.y) ? l.y : l.x, l.z);
float3 c = lerp($house$, $cream$, frac(Rnd * 5.7) * 0.7);
c = lerp(c, lerp($house$, $terracotta$, 0.22), step(0.8, frac(Rnd * 3.1)));
float2 cell = uv / float2(0.62, 0.34);
float row = floor(cell.y);
cell.x += frac(row * 0.5) + T.hash(float2(row, 3)) * 0.3;
float pick = T.hash(floor(cell) + floor(Rnd * 97));
float2 d = abs(frac(cell) - 0.5) - float2(0.30, 0.22);
float stone = 1 - smoothstep(0.08, 0.13, length(max(d, 0)));
float upright = 1 - smoothstep(0.4, 0.6, n.z);
c = lerp(c, c * float3(0.86, 0.80, 0.74), stone * step(0.80, pick) * upright);
return lerp(c, $cream-deep$, 1 - upright);
