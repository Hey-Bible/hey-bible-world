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
// Night, with flat clouds, a few drawn stars, and the lights of the heavenly host when Host rises.
// Ahead is the way the stage faces (east, south), so the lights keep clear of the back of the sky.
float3 d = normalize(WP - Cam);
float up = saturate(d.z);
float side = atan2(Ahead.x * d.y - Ahead.y * d.x, dot(Ahead.xy, d.xy)) * 57.2958, rise = asin(clamp(d.z, -1, 1)) * 57.2958;
float3 c = lerp($night-low$, $night-mid$, smoothstep(0.0, 0.13, up));
c = lerp(c, $night$, smoothstep(0.10, 0.42, up));

float2 grid = float2(side * cos(rise / 57.2958), rise) / 3.4;
for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++)
{
    float2 cell = floor(grid) + float2(a, b);
    float2 mid = cell + 0.15 + 0.7 * float2(T.hash(cell + 3), T.hash(cell + 91));
    float2 q = abs(grid - mid) * 3.4;
    float big = T.hash(cell + 17);
    float r = lerp(0.05, 0.30, pow(big, 7));
    float star = big > 0.85 ? pow(q.x / r, 0.55) + pow(q.y / r, 0.55) : length(q) / r;
    c = lerp(c, $cream$, step(star, 1) * step(0.55, T.hash(cell + 41)) * 0.95);
}

float turn = atan2(d.y, d.x) * 7;
for (int k = 0; k < 2; k++)
{
    float foot = 0.125 + 0.13 * k, puff = 0;
    for (int j = -2; j <= 2; j++)
    {
        float i = floor(turn * (1.6 - 0.5 * k)) + j;
        float2 mid = float2(i + T.hash(float2(i, k + 5)), 0);
        float r = lerp(0.35, 1.0, T.hash(float2(i, k + 9))) * step(0.5, T.noise(float2(i * 0.23, k * 7 + 4)));
        float2 q = float2(turn * (1.6 - 0.5 * k), (up - foot) * 26);
        puff = max(puff, step(length(q - mid), r) * step(0, q.y));
    }
    c = lerp(c, k == 0 ? $cloud$ : lerp($cloud$, $cloud-rose$, 0.5), puff * 0.75 * Clouds);
}

// The warm light of the glory spreads into the lower sky.
c = lerp(c, $light-edge$, Glory * 0.30 * exp(-pow(length(float2(side - 15, rise - 4)) / 26, 2)));

// The host: many-pointed lights, appearing from the angel outwards.
float2 sky = float2(side * cos(rise / 57.2958), rise);
float2 h = sky / 4.3;
for (int e = -1; e <= 1; e++) for (int f = -1; f <= 1; f++)
{
    float2 cell = floor(h) + float2(e, f);
    float2 mid = (cell + 0.5 + 0.62 * (float2(T.hash(cell + 7), T.hash(cell + 57)) - 0.5)) * 4.3;
    if (mid.y < 7 || abs(mid.x) > 88 || T.hash(cell + 23) > 0.92) continue;
    float far = length(mid - float2(15, 4)) / 95;
    float level = saturate(Host * 1.7 - 0.7 * far) * (0.90 + 0.10 * sin(Clock * 3 + T.hash(cell) * 40));
    float size = lerp(0.65, 2.1, pow(T.hash(cell + 31), 1.6)) * level;
    if (size < 0.02) continue;
    float2 q = sky - mid;
    float r = length(q) / size, w = atan2(q.y, q.x);
    float spikes = pow(abs(cos(w * 2)), 26) + 0.55 * pow(abs(sin(w * 2)), 26);
    c = lerp(c, $light-edge$, exp(-r * r * 2.2) * 0.75 * level);
    c = lerp(c, $light$, smoothstep(0.0, 0.10, 0.17 + spikes * 0.95 - r) * level);
    c = lerp(c, $light-core$, smoothstep(0.0, 0.06, 0.15 - r) * level);
}
return c;
