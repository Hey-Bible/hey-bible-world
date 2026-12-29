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
// White stone with a few drawn blocks.
float3 n = normalize(LN), l = LP * 0.01;
float2 uv = float2(abs(n.x) > abs(n.y) ? l.y : l.x, l.z);
float2 cell = float2(uv.x / 4.4, uv.y / 1.9);
cell.x += T.hash(float2(floor(cell.y), 3));
float2 d = abs(frac(cell) - 0.5) - float2(0.38, 0.30);
float block = (1 - smoothstep(0.04, 0.07, length(max(d, 0)))) * step(0.86, T.hash(floor(cell)));
float3 c = lerp($cream$, $white$, 0.45);
return lerp(c, c * float3(0.92, 0.89, 0.84), block * (1 - smoothstep(0.4, 0.6, n.z)));
