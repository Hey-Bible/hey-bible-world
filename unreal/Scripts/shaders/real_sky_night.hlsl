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
// A clear night without a moon, drawn brighter than a real one, and the lights of the heavenly host.
float3 d = normalize(WP - Cam);
float up = saturate(d.z);
float side = atan2(Ahead.x * d.y - Ahead.y * d.x, dot(Ahead.xy, d.xy)) * 57.2958, rise = asin(clamp(d.z, -1, 1)) * 57.2958;
float3 c = lerp(float3(0.034, 0.050, 0.078), float3(0.0085, 0.0150, 0.0320), smoothstep(0.0, 0.45, up));

// Stars: many faint, few bright. The band of the Milky Way crosses the sky.
float3 pole = normalize(float3(0.55, 0.62, 0.45));
float band = exp(-pow(dot(d, pole) / 0.20, 2)) * (0.45 + 0.9 * T.fbm(float2(atan2(d.y, d.x) * 5, d.z * 8)));
c += float3(0.016, 0.017, 0.022) * band * smoothstep(0.02, 0.25, up);
for (int layer = 0; layer < 2; layer++)
{
    float gap = layer == 0 ? 1.5 : 4.2;
    float2 grid = float2(side * cos(rise / 57.2958), rise) / gap + layer * 37;
    for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++)
    {
        float2 cell = floor(grid) + float2(a, b);
        float2 mid = cell + float2(T.hash(cell + 3), T.hash(cell + 91));
        float r = length(grid - mid) * gap;
        float bright = pow(T.hash(cell + 17), layer == 0 ? 6 : 3) * (layer == 0 ? 0.35 + band * 0.5 : 1.6);
        float wide = layer == 0 ? 0.035 : 0.050;
        bright *= 2.2;
        float3 tone = lerp(float3(1.0, 0.86, 0.70), float3(0.75, 0.86, 1.0), T.hash(cell + 61));
        c += tone * bright * exp(-r * r / (wide * wide)) * smoothstep(0.01, 0.16, up);
    }
}

// Haze lit by the glory, low over the hills.
c += float3(0.55, 0.38, 0.19) * Glory * 0.10 * exp(-pow(length(float2((side - 15) * 0.8, rise - 2)) / 20, 2));

// The host: soft lights with a bright heart, appearing from the angel outwards.
float2 sky = float2(side * cos(rise / 57.2958), rise);
for (int s = 0; s < 2; s++)
{
    float gap = s == 0 ? 5.4 : 2.7;
    float2 h = sky / gap + s * 19;
    for (int e = -1; e <= 1; e++) for (int f = -1; f <= 1; f++)
    {
        float2 cell = floor(h) + float2(e, f);
        float2 mid = (cell - s * 19 + 0.5 + 0.85 * (float2(T.hash(cell + 7), T.hash(cell + 57)) - 0.5)) * gap;
        if (mid.y < 6 || abs(mid.x) > 95 || T.hash(cell + 23) > 0.85) continue;
        float far = length(mid - float2(15, 4)) / 95;
        float level = saturate(Host * 1.7 - 0.7 * far) * (0.86 + 0.14 * sin(Clock * 2.6 + T.hash(cell) * 40));
        float size = lerp(0.16, 0.42, T.hash(cell + 31)) * (s == 0 ? 1 : 0.45);
        float2 q = (sky - mid) * float2(1.25, 0.8);
        float r2 = dot(q, q) / (size * size);
        c += level * (float3(1.0, 0.88, 0.68) * 2.6 * exp(-r2 * 3) + float3(1.0, 0.70, 0.36) * 0.50 / (1 + r2 * 1.6) * exp(-r2 / 40));
    }
}
return c;
