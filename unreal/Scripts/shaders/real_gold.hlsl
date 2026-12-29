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
// Beaten plates of gold with a seam between them.
float3 n = normalize(LN);
float3 l = LP * 0.01;
float2 w = T.sides(n);
float2 uv = float2(w.x > w.y ? l.y : l.x, l.z);
if (abs(n.z) > 0.6) uv = l.xy;
float2 size = float2(1.1, 0.9);
float2 cell = uv / size;
float2 at = (0.5 - abs(frac(cell) - 0.5)) * size;
float far = saturate(length(WP - Cam) * 0.0001 - 0.2);
float seam = (1 - smoothstep(0.006, 0.02, min(at.x, at.y))) * (1 - far);
float2 dent = float2(T.fbm(uv * 3.1) - 0.5, T.fbm(uv * 3.1 + 40) - 0.5) * 0.10 + (T.hash(floor(cell)) - 0.5) * 0.05;
Nrm = normalize(n + (w.x > w.y ? float3(0, dent.x, dent.y) : float3(dent.x, 0, dent.y)));
Rough = 0.34 + 0.16 * T.fbm(uv * 1.7) + 0.2 * seam;
Glow = 0;
return float3(0.95, 0.66, 0.27) * (0.86 + 0.18 * T.hash(floor(cell) + 7)) * (1 - 0.5 * seam);
