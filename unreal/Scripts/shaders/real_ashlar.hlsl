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
    // The sand texture is more orange than the pale soil of limestone hills, so it keeps only part of its colour.
    float3 earth(Texture2D t, SamplerState s, float2 uv) { float3 c = colour(t, s, uv); return lerp(dot(c, float3(0.3, 0.59, 0.11)), c, 0.30); }
    // Which way a wall faces, as weights for its two upright projections.
    float2 sides(float3 n) { float2 w = pow(abs(n.xy) + 1e-3, 6); return w / (w.x + w.y); }
} T;
// Dressed limestone in level courses.
float3 n = normalize(LN);
float3 l = LP * 0.01;
float2 w = T.sides(n);
float2 uv = float2(w.x > w.y ? l.y : l.x, l.z);
float row = floor(uv.y / 1.05);
float2 cell = float2((uv.x + T.hash(float2(row, 5)) * 3) / 2.3, uv.y / 1.05);
float2 at = abs(frac(cell) - 0.5);
float joint = smoothstep(0.485, 0.497, max(at.x, at.y)) * step(n.z, 0.6);
float3 c = float3(0.52, 0.455, 0.35) * (0.86 + 0.22 * T.hash(floor(cell)));
c *= 0.80 + 0.36 * T.fbm(uv * 0.9) * (0.7 + 0.6 * T.fbm(float2(uv.x * 0.5, uv.y * 0.08)));
c *= 1 - 0.35 * joint;
Nrm = n;
Rough = 0.85;
Glow = 0;
return c;
