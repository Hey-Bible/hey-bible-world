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
// White polished limestone in large blocks with fine joints.
float3 n = normalize(LN);
float3 l = LP * 0.01;
float2 w = T.sides(n);
float2 uv = float2(w.x > w.y ? l.y : l.x, l.z);
float flat_ = step(0.6, n.z);
if (flat_ > 0) uv = l.xy;
float2 size = flat_ > 0 ? float2(1.8, 1.2) : float2(4.4, 1.2);
float row = floor(uv.y / size.y);
float2 cell = float2((uv.x + T.hash(float2(row, 9)) * 4) / size.x, uv.y / size.y);
float2 at = (0.5 - abs(frac(cell) - 0.5)) * size;
float joint = 1 - smoothstep(0.006, 0.020, min(at.x, at.y));
float far = saturate(length(WP - Cam) * 0.0001 - 0.2);
joint *= 1 - far;
float3 c = float3(0.80, 0.765, 0.69) * (0.93 + 0.10 * T.hash(floor(cell)));
float vein = abs(T.fbm(uv * 1.3 + 3 * T.fbm(uv * 0.7)) - 0.5);
c *= 1 - 0.07 * (1 - smoothstep(0.0, 0.05, vein));
c *= 0.90 + 0.16 * T.fbm(float2(uv.x * 0.6, uv.y * 0.12));
c *= 1 - 0.34 * joint;
Nrm = n;
Rough = 0.50 + 0.2 * T.fbm(uv * 2.0);
Glow = 0;
return c;
