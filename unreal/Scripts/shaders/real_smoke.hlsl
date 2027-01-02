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
// Smoke of incense on an upright card: a thin warm column that breaks into curls higher up. UV0 runs from 0 to 1 across and up. Host says how much there is.
float y = UV0.y, t = Clock * 0.16 + 3.0;
float x = (UV0.x - 0.5) * 2;
float sway = (T.fbm(float2(y * 2.2 - t * 1.6, 5)) - 0.5) * 0.9 * smoothstep(0.02, 0.6, y) + 0.10 * sin(y * 9 - t * 5) * smoothstep(0.05, 0.5, y);
float wide = lerp(0.045, 0.62, pow(saturate(y), 1.15));
float q = (x - sway) / wide;
float column = exp(-q * q * 1.7);
float2 n = float2(x * 2.4 - sway * 2.0, y * 4.6 - t * 3.1);
float curl = T.fbm(n + 1.6 * float2(T.fbm(n * 0.9 + 11), T.fbm(n * 0.9 + 37)));
float body = column * smoothstep(0.30, 0.74, curl + 0.30 * (1 - y));
body *= smoothstep(0.0, 0.03, y) * smoothstep(1.0, 0.45, y) * smoothstep(1, 0.8, abs(x));
float rises = smoothstep(y - 0.12, y + 0.12, saturate((Host - 0.24) / 0.26) * 1.25);  // the first smoke climbs
Cover = saturate(body * rises * (0.28 + 0.34 * Host)) * 0.85;
float3 lit = lerp(float3(1.0, 0.56, 0.26) * 0.75, float3(0.62, 0.55, 0.46) * 0.42, smoothstep(0.0, 0.22, y));
return lit * (0.7 + 0.5 * curl) + float3(1.0, 0.90, 0.74) * 0.22 * Glory;
