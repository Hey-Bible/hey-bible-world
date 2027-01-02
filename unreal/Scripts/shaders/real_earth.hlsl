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
// A trodden floor of earth in a yard or a house: packed soil with worn and dusty places, and small stones pressed into it. Works in the
// floor's own space, so it stays put wherever the yard stands.
float3 n = normalize(LN);
float2 p = LP.xy * 0.01;
float2 q = float2(p.x * 0.80 - p.y * 0.60, p.x * 0.60 + p.y * 0.80) + 3.7;  // turned, so that the two layers never repeat together
float broad = T.fbm(p / 2.6 + 5), mid = T.fbm(p / 0.75 + 19), fine = T.fbm(p / 0.16 + 3);

float3 packed = lerp(T.earth(Sand_colour, Sand_colourSampler, p / 1.9), T.earth(Sand_colour, Sand_colourSampler, q / 3.1), 0.4) * float3(0.62, 0.54, 0.455);
float3 gravel = lerp(T.colour(Trail_colour, Trail_colourSampler, p / 1.7), T.colour(Trail_colour, Trail_colourSampler, q / 2.6), 0.35) * float3(1.42, 1.30, 1.16);
float stony = smoothstep(0.46, 0.64, broad * 0.55 + mid * 0.45);
float3 c = lerp(packed, gravel, 0.25 + 0.60 * stony);
float worn = smoothstep(0.50, 0.66, T.fbm(q / 1.9 + 47));
c = lerp(c, packed * 1.22, worn * 0.55);  // pale dust where feet go
c *= 0.74 + 0.34 * broad + 0.18 * mid;
c *= 0.90 + 0.20 * fine;

float2 bump = T.bend(Trail_normal, Trail_normalSampler, p / 1.7) * (0.45 + 0.75 * stony) * (1 - 0.5 * worn) + T.bend(Sand_normal, Sand_normalSampler, p / 1.9) * 0.55;
Nrm = normalize(n + float3(bump, 0) * smoothstep(0.5, 0.9, n.z));
Rough = 0.94;
Glow = 0;
return c;
