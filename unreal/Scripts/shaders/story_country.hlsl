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
    // Small fields: which one this is (x), how far inside it (y).
    float2 field(float2 p)
    {
        float turn = floor(noise(p / 900 + 5) * 4) * 0.42;
        float2 q = float2(p.x * cos(turn) - p.y * sin(turn), p.x * sin(turn) + p.y * cos(turn));
        q += (float2(noise(p / 60), noise(p / 60 + 30)) - 0.5) * 26;
        float2 size = float2(150, 62);
        float row = floor(q.y / size.y);
        q.x += hash(float2(row, 3)) * size.x;
        float2 cell = float2(floor(q.x / size.x), row), at = float2(q.x, q.y) - cell * size;
        float2 rim = min(at, size - at);
        return float2(hash(cell + 11), min(rim.x, rim.y));
    }
} T;
#define CUT(at, v) smoothstep(at - fwidth(v), at + fwidth(v), v)
// The whole land as flat shapes with clean, hand-cut edges. The vertex masks are those of real_country.
float3 n = normalize(VN);
float2 p = WP.xy * 0.01;
float away = length(WP - Cam) * 0.01;
float2 q = p + (float2(T.noise(p / 9), T.noise(p / 9 + 40)) - 0.5) * 5;
float far = smoothstep(900, 5000, away), dry = saturate(UV2.x), bank = saturate(UV2.y);
float a = lerp(T.fbm(q / 90), T.fbm(q / 700), far), b = lerp(T.fbm(q / 55 + 60), T.fbm(q / 900 + 60), far);
float3 c = $grass$;
c = lerp(c, $sage$, CUT(0.500, a));
c = lerp(c, $wheat$, CUT(0.575, b) * 0.9);
c = lerp(c, $meadow$, CUT(0.55, a));

// On the map, seen from far above: broad shapes, and hills shaded by hand.
float map = smoothstep(9000, 20000, Cam.z * 0.01);
float height = WP.z * 0.01 + (T.fbm(p / 5200) - 0.5) * 420;
float3 chart = lerp(lerp($grass$, $sage$, CUT(120, height)), $wheat$, CUT(640, height) * 0.75);
float lee = dot(n.xy, float2(0.7, -0.7));
chart = lerp(chart, chart * float3(0.80, 0.78, 0.80), CUT(0.045, lee));
c = lerp(c, chart, map);

float level = CUT(0.990, n.z);
float2 field = T.field(p);
float3 crop = field.x < 0.30 ? $wheat-deep$ : field.x < 0.55 ? $wheat$ : field.x < 0.8 ? $grass$ : $sage-deep$;
float farmed = level * step(dry, 0.3) * CUT(0.42, T.fbm(p / 1300 + 23)) * (1 - step(0.2, UV1.x));
c = lerp(c, crop, farmed * smoothstep(2, 3 + fwidth(field.y), field.y) * smoothstep(9000, 5000, away));

float bare = dry + (T.fbm(p / 420 + 5) - 0.5) * 0.5;
c = lerp(c, lerp($wheat$, $cream-deep$, 0.55), CUT(0.38, bare));
c = lerp(c, lerp($wheat$, $cream-deep$, 0.85), CUT(0.62, bare));
float seam = T.noise(float2(WP.z * 0.01 / 16 + T.fbm(p / 300) * 4, 3));
c = lerp(c, c * float3(0.93, 0.88, 0.84), CUT(0.62, seam) * CUT(0.5, bare) * (1 - level));
c = lerp(c, $sage-deep$, CUT(0.45, bank + (T.noise(p / 40) - 0.5) * 0.6));

float dab = smoothstep(0.70, 0.72, T.noise(p * float2(0.5, 1.1) + 9)) * smoothstep(420, 200, away);
c = lerp(c, c * 0.90, dab);
c = lerp(c, $cream-deep$, CUT(0.40, UV0.x) * smoothstep(0.985, 0.97, n.z));
float yard = UV1.x + (T.noise(p / 7) - 0.5) * 0.4;
c = lerp(c, $cream-deep$, CUT(0.43, yard));
c = lerp(c, $cream$ * float3(0.97, 0.92, 0.82), CUT(0.25, UV0.y + (T.noise(p / 4) - 0.5) * 0.12));
return lerp(c, $sky$ * float3(0.62, 0.74, 0.80), CUT(0.5, UV1.y));
