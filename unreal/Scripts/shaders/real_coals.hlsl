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
// Glowing coals under gray ash. The glow breathes, and it grows where incense burns.
float2 p = WP.xy * 0.01;
float cracks = T.fbm(p * 62 + WP.z * 0.3), slow = T.fbm(p * 14 + Clock * 0.11);
float heat = smoothstep(0.38, 0.72, cracks * 0.55 + slow * 0.55);
float3 ash = float3(0.055, 0.048, 0.042) * (0.6 + 0.8 * cracks);
return ash + lerp(float3(0.9, 0.09, 0.01), float3(1.0, 0.42, 0.10), heat) * heat * (1.1 + 0.5 * Host) * Fire;
