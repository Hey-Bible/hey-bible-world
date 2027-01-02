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
// Smooth cast and beaten gold: pillars, mouldings, and the things in the holy room.
float3 n = normalize(LN);
float3 l = LP * 0.01;
float2 uv = float2(l.x + l.y * 0.73, l.z + l.y * 0.21);
float2 dent = float2(T.fbm(uv * 9) - 0.5, T.fbm(uv * 9 + 40) - 0.5) * 0.10;
Nrm = normalize(n + float3(dent.x, dent.y, 0.5 * (dent.x + dent.y)));
Rough = 0.30 + 0.20 * T.fbm(uv * 4.3);
Glow = 0;
return float3(0.93, 0.60, 0.21) * (0.84 + 0.22 * T.fbm(uv * 2.3));
