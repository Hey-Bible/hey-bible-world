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
// Ground around Bethlehem: gravel and dry soil, thin grass, limestone where it is steep, terrace walls.
float3 n = normalize(VN);
float2 p = WP.xy * 0.01;
float away = length(p);
float broad = T.fbm(p / 95), mid = T.fbm(p / 13 + 7), fine = T.fbm(p / 2.1 + 3);

float3 gravel = T.colour(Trail_colour, Trail_colourSampler, p / 2.4);
float3 soil = T.earth(Sand_colour, Sand_colourSampler, p / 3.3) * float3(0.80, 0.76, 0.70);
float3 farGravel = T.colour(Trail_colour, Trail_colourSampler, p / 17);
float stony = smoothstep(0.42, 0.62, mid * 0.6 + fine * 0.4);
float3 c = lerp(soil * 0.80, lerp(gravel, farGravel, 0.35) * float3(1.75, 1.70, 1.60), stony * 0.85);
float3 straw = float3(0.255, 0.222, 0.150), green = float3(0.120, 0.135, 0.062);
float grassy = smoothstep(0.40, 0.66, broad * 0.45 + mid * 0.30 + fine * 0.25);
c = lerp(c, lerp(straw, green, smoothstep(0.45, 0.7, T.fbm(p / 60 + 31))) * (0.55 + 0.9 * fine), grassy * 0.62);
c *= 0.82 + 0.36 * T.fbm(p / 320 + 11);

float2 g = T.bend(Trail_normal, Trail_normalSampler, p / 2.4) * 0.8 * stony + T.bend(Sand_normal, Sand_normalSampler, p / 3.3) * 0.5;
float3 nn = normalize(n + float3(g, 0));
float rough = 0.92;

float2 w = T.sides(n);
float2 ux = float2(WP.y, -WP.z) * 0.01, uy = float2(WP.x, -WP.z) * 0.01;
float steep = smoothstep(0.86, 0.72, n.z + (mid - 0.5) * 0.12);
float3 cliff = T.colour(Boulder_colour, Boulder_colourSampler, ux / 3.7) * w.x + T.colour(Boulder_colour, Boulder_colourSampler, uy / 3.7) * w.y;
c = lerp(c, cliff * float3(0.95, 0.88, 0.76), steep * 0.75);

float wall = smoothstep(0.35, 0.6, UV0.x + (fine - 0.5) * 0.3) * smoothstep(0.97, 0.9, n.z);
float3 stones = T.colour(Wall_colour, Wall_colourSampler, ux / 1.8) * w.x + T.colour(Wall_colour, Wall_colourSampler, uy / 1.8) * w.y;
stones = lerp(dot(stones, float3(0.3, 0.59, 0.11)), stones, 0.55);
float2 bx = T.bend(Wall_normal, Wall_normalSampler, ux / 1.8), by = T.bend(Wall_normal, Wall_normalSampler, uy / 1.8);
c = lerp(c, stones * float3(0.92, 0.89, 0.84), wall);
nn = normalize(lerp(nn, normalize(n + float3(by.x * w.y, bx.x * w.x, -bx.y * w.x - by.y * w.y) * 1.1), wall));

float3 dust = T.earth(Sand_colour, Sand_colourSampler, p / 2.7) * float3(1.0, 0.95, 0.88);
float trodden = saturate(UV0.y * (0.65 + 0.6 * fine) + smoothstep(0.25, 0.8, UV1.x) * (0.55 + 0.5 * mid));
c = lerp(c, lerp(dust, gravel * 1.7, 0.25), trodden * 0.85);

// East of the ridge the rain stops and the hills go bare: the Judean desert, down to the Dead Sea.
float desert = smoothstep(1500, 9000, p.x - 0.25 * abs(p.y));
c = lerp(c, float3(0.42, 0.345, 0.255) * (0.7 + 0.6 * T.fbm(p / 700)), desert * 0.85);
float level = WP.z * 0.01 + $base$ + dot(p, p) / 12742000.0 * 0.87;
float water = smoothstep(-408, -413, level);
c = lerp(c, float3(0.018, 0.045, 0.06), water);
nn = normalize(lerp(nn, float3(0, 0, 1), water));
rough = lerp(rough, 0.22, water);

Nrm = nn;
Rough = rough;
Glow = 0;
return c;
