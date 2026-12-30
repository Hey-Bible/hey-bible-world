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
// "Laid with stones of all sorts": large slabs, each of its own stone.
float3 n = normalize(LN);
float2 uv = abs(n.z) > 0.5 ? LP.xy * 0.01 : float2(LP.x + LP.y, LP.z) * 0.01;
float2 cell = uv / float2(2.4, 1.6);
cell.x += 0.5 * fmod(abs(floor(cell.y)), 2);
float2 at = (0.5 - abs(frac(cell) - 0.5)) * float2(2.4, 1.6);
float pick = T.hash(floor(cell)), more = T.hash(floor(cell) + 31);
float far = saturate(length(WP - Cam) * 0.00008 - 0.15);
float joint = (1 - smoothstep(0.012, 0.035, min(at.x, at.y))) * (1 - far);
float3 c = float3(0.56, 0.505, 0.41);
c = pick > 0.62 ? float3(0.50, 0.385, 0.285) : c;
c = pick > 0.78 ? float3(0.66, 0.62, 0.54) : c;
c = pick > 0.93 ? float3(0.36, 0.335, 0.30) : c;
c *= 0.88 + 0.2 * more;
c *= 0.78 + 0.40 * T.fbm(uv * 0.22) ;
c *= 0.88 + 0.22 * T.fbm(uv * 5);
c *= 1 - 0.45 * joint;
Nrm = n;
Rough = 0.72 + 0.15 * T.fbm(uv * 3);
Glow = 0;
return c;
