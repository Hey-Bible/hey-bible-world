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
    // Small fields: which one this is (x), how far inside it (y).
    float2 field(float2 p)
    {
        float turn = floor(noise(p / 900 + 5) * 4) * 0.42;
        float2 q = float2(p.x * cos(turn) - p.y * sin(turn), p.x * sin(turn) + p.y * cos(turn));
        q += (float2(noise(p / 60), noise(p / 60 + 30)) - 0.5) * 26;
        float2 size = float2(150, 62);
        float row = floor(q.y / size.y);
        q.x += hash(float2(row, 3)) * size.x;
        float2 cell = float2(floor(q.x / size.x), row), at = float2(q.x, q.y) - cell * size;
        float2 rim = min(at, size - at);
        return float2(hash(cell + 11), min(rim.x, rim.y));
    }
} T;
// The whole land. UV0: terrace wall, track. UV1: village, water. UV2: desert, river bank.
// Noise uses the place in the world. Textures use the place in the mesh, whose pivots are 30 m apart,
// because so far from the middle of the world a position is only good to a centimetre.
float3 n = normalize(VN);
float2 p = WP.xy * 0.01, l = LP.xy * 0.01;
float away = length(WP - Cam) * 0.01;
float broad = T.fbm(p / 95), mid = T.fbm(p / 13 + 7), fine = T.fbm(p / 2.1 + 3), region = T.fbm(p / 2600 + 5);
float dry = saturate(UV2.x), bank = saturate(UV2.y), level = smoothstep(0.985, 0.997, n.z);

float3 gravel = T.colour(Trail_colour, Trail_colourSampler, l / 2.5);
float3 soil = T.earth(Sand_colour, Sand_colourSampler, l / 3.0) * float3(0.80, 0.76, 0.70);
float3 farGravel = T.colour(Trail_colour, Trail_colourSampler, l / 15);
float stony = smoothstep(0.42, 0.62, mid * 0.6 + fine * 0.4) * lerp(1, 0.25, level);
float3 c = lerp(soil * 0.80, lerp(gravel, farGravel, 0.35) * float3(1.75, 1.70, 1.60), stony * 0.85);
float3 straw = float3(0.255, 0.222, 0.150), green = float3(0.120, 0.135, 0.062);
float grassy = smoothstep(0.40, 0.66, broad * 0.45 + mid * 0.30 + fine * 0.25 + (region - 0.5) * 0.3);
c = lerp(c, lerp(straw, green, smoothstep(0.40, 0.68, T.fbm(p / 60 + 31) + (region - 0.5) * 0.5)) * (0.55 + 0.9 * fine), grassy * 0.66 * (1 - dry));

// Scrub on slopes nobody farms: from far off, dark dots on pale stone.
float scrub = smoothstep(0.52, 0.66, T.noise(p / 5.5 + 13) * 0.6 + T.noise(p / 2.6) * 0.4) * smoothstep(0.44, 0.58, T.fbm(p / 340 + 71));
c = lerp(c, float3(0.070, 0.080, 0.036), scrub * 0.75 * (1 - dry) * (1 - level) * (1 - UV1.x));

// Winter fields on level ground: ploughed earth, young grain, stubble.
float2 field = T.field(p);
float3 crop = field.x < 0.34 ? float3(0.185, 0.135, 0.092) : field.x < 0.72 ? float3(0.115, 0.150, 0.050) : float3(0.300, 0.250, 0.150);
crop *= (0.72 + 0.5 * mid) * (0.86 + 0.28 * frac(field.x * 17));
float farmed = level * smoothstep(0.40, 0.48, T.fbm(p / 1300 + 23) + 0.05) * (1 - smoothstep(0.15, 0.5, dry)) * (1 - UV1.x) * (1 - saturate(UV0.y * 4 - 2));
c = lerp(c, crop, farmed * smoothstep(1.0, 4.0, field.y) * 0.85);
c *= 0.82 + 0.36 * T.fbm(p / 320 + 11);

float detail = 1 - smoothstep(300, 1500, away);
float2 g = T.bend(Trail_normal, Trail_normalSampler, l / 2.5) * 0.8 * stony + T.bend(Sand_normal, Sand_normalSampler, l / 3.0) * 0.5;
// Gullies too small for the measured heights.
float2 gully = float2(T.fbm(p / 38 + 7), T.fbm(p / 38 + 57)) + 0.5 * float2(T.fbm(p / 9), T.fbm(p / 9 + 31)) - 0.75;
g = g * detail + gully * (1 - level) * (0.30 + 0.35 * dry);
float3 nn = normalize(n + float3(g, 0));
float rough = 0.92;

float2 w = T.sides(n);
float2 ux = float2(LP.y, -LP.z) * 0.01, uy = float2(LP.x, -LP.z) * 0.01;
float steep = smoothstep(0.90, 0.76, n.z + (mid - 0.5) * 0.12);
float3 cliff = T.colour(Boulder_colour, Boulder_colourSampler, ux / 3.75) * w.x + T.colour(Boulder_colour, Boulder_colourSampler, uy / 3.75) * w.y;
c = lerp(c, cliff * float3(0.95, 0.88, 0.76), steep * 0.75);

float wall = smoothstep(0.35, 0.6, UV0.x + (fine - 0.5) * 0.3) * smoothstep(0.97, 0.9, n.z);
float3 stones = T.colour(Wall_colour, Wall_colourSampler, ux / 2) * w.x + T.colour(Wall_colour, Wall_colourSampler, uy / 2) * w.y;
stones = lerp(dot(stones, float3(0.3, 0.59, 0.11)), stones, 0.55);
float2 bx = T.bend(Wall_normal, Wall_normalSampler, ux / 2), by = T.bend(Wall_normal, Wall_normalSampler, uy / 2);
c = lerp(c, stones * float3(0.92, 0.89, 0.84), wall);
nn = normalize(lerp(nn, normalize(n + float3(by.x * w.y, bx.x * w.x, -bx.y * w.x - by.y * w.y) * 1.1), wall));

// The desert: bare chalk hills, banded where the slopes cut the layers, and grey marl by the river.
float band = T.noise(float2(WP.z * 0.01 / 7 + T.fbm(p / 300) * 5, 3));
float3 chalk = lerp(float3(0.33, 0.262, 0.185), float3(0.47, 0.405, 0.315), smoothstep(0.35, 0.7, band)) * (0.62 + 0.7 * T.fbm(p / 160 + 3) * (0.6 + 0.8 * mid));
c = lerp(c, chalk, dry * 0.88 * (1 - UV1.x * 0.5));
c = lerp(c, float3(0.075, 0.100, 0.036) * (0.6 + 0.9 * T.fbm(p / 24)), smoothstep(0.25, 0.75, bank + (mid - 0.5) * 0.8) * 0.9);

float3 dust = T.earth(Sand_colour, Sand_colourSampler, l / 2.5) * float3(1.0, 0.95, 0.88) * lerp(1.0, 1.5, dry);
float trodden = saturate(saturate(UV0.y * 2 - 1) * (0.70 + 0.6 * fine) + smoothstep(0.25, 0.8, UV1.x) * (0.55 + 0.5 * mid));
c = lerp(c, lerp(dust, gravel * 1.7, 0.25 * (1 - dry)), trodden * 0.85);

float water = smoothstep(0.45, 0.62, UV1.y + (fine - 0.5) * 0.15);
c = lerp(c, lerp(float3(0.018, 0.045, 0.060), float3(0.050, 0.060, 0.040), bank), water);
nn = normalize(lerp(nn, float3((T.noise(p / 1.3) - 0.5) * 0.03, (T.noise(p / 1.3 + 9) - 0.5) * 0.03, 1), water));
rough = lerp(rough, 0.16, water);

Nrm = nn;
Rough = rough;
Glow = 0;
return c;
