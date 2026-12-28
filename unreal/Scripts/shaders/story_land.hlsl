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
#define CUT(at, v) smoothstep(at - fwidth(v), at + fwidth(v), v)
// Fields as flat shapes with clean, hand-cut edges.
float2 p = WP.xy * 0.01;
float2 q = p + (float2(T.noise(p / 9), T.noise(p / 9 + 40)) - 0.5) * 5;
float a = T.fbm(q / 90), b = lerp(T.fbm(q / 55 + 60), T.fbm(q / 260 + 60), smoothstep(500, 1100, length(p)));
float3 c = $grass$;
c = lerp(c, $sage$, CUT(0.500, a));
c = lerp(c, $wheat$, CUT(0.560, b));
c = lerp(c, $meadow$, CUT(0.55, a));
float track = UV0.y + (T.noise(p / 4) - 0.5) * 0.2, yard = UV1.x + (T.noise(p / 7) - 0.5) * 0.4;
float dab = smoothstep(0.70, 0.72, T.noise(p * float2(0.5, 1.1) + 9)) * smoothstep(420, 200, length(p));
c = lerp(c, c * 0.90, dab);
float wall = CUT(0.40, UV0.x) * smoothstep(0.985, 0.97, normalize(VN).z);
c = lerp(c, $cream-deep$, wall);
c = lerp(c, $cream$ * float3(0.97, 0.92, 0.82), CUT(0.50, track));
c = lerp(c, $cream-deep$, CUT(0.43, yard));
float fleck = smoothstep(0.80, 0.82, T.noise(p * float2(0.9, 2.3) + 70)) * smoothstep(260, 90, length(p - Cam.xy * 0.01));
c = lerp(c, c * 0.92, fleck * saturate(CUT(0.50, track) + CUT(0.43, yard)));
float desert = smoothstep(1500, 7000, p.x - 0.25 * abs(p.y));
c = lerp(c, lerp($wheat$, $cream-deep$, 0.55), desert);
float level = WP.z * 0.01 + $base$ + dot(p, p) / 12742000.0 * 0.87;
return lerp(c, $sky$ * 0.8, smoothstep(-408, -413, level));
