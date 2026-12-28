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
    float3 colour(Texture2D t, SamplerState s, float2 uv) { return Texture2DSample(t, s, uv).rgb; }
    float2 bend(Texture2D t, SamplerState s, float2 uv) { return Texture2DSample(t, s, uv).xy * 2 - 1; }
    // Which way a wall faces, as weights for its two upright projections.
    float2 sides(float3 n) { float2 w = pow(abs(n.xy) + 1e-3, 6); return w / (w.x + w.y); }
} T;
float3 n = normalize(LN);
float3 l = LP * 0.01 + Rnd * 9;
float2 w = T.sides(n);
float2 ux = float2(l.y, -l.z), uy = float2(l.x, -l.z);
float top = smoothstep(0.5, 0.8, n.z);
float3 side = T.colour(Boulder_colour, Boulder_colourSampler, ux) * w.x + T.colour(Boulder_colour, Boulder_colourSampler, uy) * w.y;
float3 c = lerp(side, T.colour(Boulder_colour, Boulder_colourSampler, l.xy), top) * float3(1.0, 0.93, 0.80) * (0.7 + 0.45 * Rnd);
float2 bx = T.bend(Boulder_normal, Boulder_normalSampler, ux), by = T.bend(Boulder_normal, Boulder_normalSampler, uy);
c *= 0.75 + 0.5 * T.fbm(l.xy * 3 + l.z);
Nrm = normalize(n + float3(by.x * w.y, bx.x * w.x, -bx.y * w.x - by.y * w.y) * (1 - top));
Rough = 0.9;
Glow = 0;
return c;
