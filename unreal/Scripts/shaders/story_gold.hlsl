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
// Gold as an illustrator paints it: wheat, with broad slanting glints.
float3 n = normalize(LN), l = LP * 0.01;
float2 uv = float2(abs(n.x) > abs(n.y) ? l.y : l.x, l.z);
float glint = smoothstep(0.80, 0.83, sin((uv.x + uv.y * 0.8) * 0.9 + 2.0 * T.noise(uv * 0.15)));
return lerp(lerp($wheat$, $flame$, 0.22), $light$, glint * 0.8);
