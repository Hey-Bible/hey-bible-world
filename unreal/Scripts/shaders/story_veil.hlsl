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
// Bands of blue, purple and scarlet between lines of linen.
float2 uv = float2(LP.y, LP.z) * 0.01;
float band = frac(uv.y / 4.8) * 4.8;
float3 c = band < 1.5 ? $blue-deep$ : band < 3.0 ? lerp($blue-deep$, $terracotta-deep$, 0.55) : lerp($terracotta$, $terracotta-deep$, 0.4);
float edge = min(abs(band - 1.5), min(abs(band - 3.0), min(band, 4.8 - band)));
return edge < 0.14 ? $light$ : c;
