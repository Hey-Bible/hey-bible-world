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
float ridge = T.fbm(float2(atan2(LP.y, LP.x) * 5, LP.z * 0.02));
Nrm = normalize(VN);
Rough = 0.95;
Glow = 0;
return float3(0.20, 0.165, 0.125) * (0.45 + 1.0 * ridge) * (0.8 + 0.4 * Rnd);
