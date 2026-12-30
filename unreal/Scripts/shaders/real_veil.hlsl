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
// A Babylonian curtain of blue, purple, scarlet and fine linen, woven in bands.
float3 n = normalize(LN);
float2 uv = float2(LP.y, LP.z) * 0.01;
float band = frac(uv.y / 4.8) * 4.8, k = floor(uv.y / 4.8);
float3 blue = float3(0.030, 0.060, 0.22), purple = float3(0.13, 0.020, 0.12), scarlet = float3(0.33, 0.022, 0.020), linen = float3(0.62, 0.55, 0.42);
float3 c = band < 1.5 ? blue : band < 3.0 ? purple : scarlet;
float edge = min(abs(band - 1.5), min(abs(band - 3.0), min(band, 4.8 - band)));
c = edge < 0.10 ? linen : c;
float2 star = frac(float2(uv.x / 0.75, (band - 0.75) / 1.5)) - 0.5;
float dots = 1 - smoothstep(0.15, 0.17, length(star * float2(1, 2)) * (1 + 0.35 * cos(atan2(star.y * 2, star.x) * 8)));
c = lerp(c, linen * float3(1.1, 0.85, 0.45), dots * step(0.25, edge));
c = lerp(dot(c, float3(0.3, 0.59, 0.11)), c, 0.8) * 0.65;
c *= 0.85 + 0.25 * T.noise(uv * float2(160, 160));
Nrm = n;
Rough = 0.9;
Glow = 0;
return c;
