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
// Fieldstone walls with worn mud plaster, and a rolled earth roof. Works in the house's own space.
float3 n = normalize(LN);
float3 l = LP * 0.01 + Rnd * float3(13, 7, 0);
float2 w = T.sides(n);
float2 ux = float2(l.y, -l.z), uy = float2(l.x, -l.z);
float3 stones = T.colour(Wall_colour, Wall_colourSampler, ux / 1.9) * w.x + T.colour(Wall_colour, Wall_colourSampler, uy / 1.9) * w.y;
stones = lerp(dot(stones, float3(0.3, 0.59, 0.11)), stones, 0.62);
float3 mud = T.earth(Sand_colour, Sand_colourSampler, ux / 2.2) * w.x + T.earth(Sand_colour, Sand_colourSampler, uy / 2.2) * w.y;
float2 bx = T.bend(Wall_normal, Wall_normalSampler, ux / 1.9), by = T.bend(Wall_normal, Wall_normalSampler, uy / 1.9);
float patch = T.fbm((ux * w.x + uy * w.y) / 1.7 + Rnd * 50);
float plaster = smoothstep(0.44, 0.56, patch + (Rnd - 0.5) * 0.35);
float3 c = lerp(stones * float3(1.32, 1.27, 1.17), mud * float3(1.05, 1.0, 0.93), plaster * 0.85);
float3 nn = normalize(n + float3(by.x * w.y, bx.x * w.x, -bx.y * w.x - by.y * w.y) * lerp(1.2, 0.3, plaster));

float top = smoothstep(0.6, 0.85, n.z);
float3 roof = T.earth(Sand_colour, Sand_colourSampler, l.xy / 2.6) * float3(0.98, 0.92, 0.84) * (0.75 + 0.5 * T.fbm(l.xy / 1.3));
c = lerp(c, roof, top);
nn = normalize(lerp(nn, normalize(n + float3(T.bend(Sand_normal, Sand_normalSampler, l.xy / 2.6) * 0.6, 0)), top));

c *= 0.84 + 0.3 * frac(Rnd * 7.3);
c *= lerp(0.72, 1.0, smoothstep(-0.2, 0.9, l.z + T.noise(l.xy * 1.5) * 0.4));  // splashed earth at the foot
c *= 0.9 + 0.2 * T.fbm(float2(l.x + l.y, l.z * 0.25) * 2.2);  // rain streaks
Nrm = nn;
Rough = 0.93;
Glow = 0;
return c;
