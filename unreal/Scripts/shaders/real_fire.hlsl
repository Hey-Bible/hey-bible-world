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
// Flames on upright cards. UV0 runs from 0 to 1 across and up.
float2 q = float2((UV0.x - 0.5) * 2, UV0.y);
float2 n = float2(q.x * 1.6 + Rnd * 9, q.y * 1.7 - Clock * 1.9);
float sway = (T.fbm(float2(q.y * 1.6 - Clock * 1.3, 3)) - 0.5) * 1.1 * q.y;
float shape = abs(q.x + sway) / (0.62 * pow(saturate(1 - q.y), 0.75) * smoothstep(-0.05, 0.16, q.y) + 0.001);
float body = saturate(1.15 - shape - (1 - T.fbm(n * 2)) * (0.35 + 0.9 * q.y));
float heat = smoothstep(0.0, 0.55, body);
float3 c = lerp(float3(1.0, 0.17, 0.02), float3(1.0, 0.62, 0.20), heat) * heat * lerp(3.4, 1.5, q.y);
c *= smoothstep(0, 0.05, q.y) * smoothstep(1, 0.75, abs(q.x));
return c;
