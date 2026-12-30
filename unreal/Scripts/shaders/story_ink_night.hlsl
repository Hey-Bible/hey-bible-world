// Pic, Depth, Facing and Light are only here so that the engine makes those buffers available.
float2 uv = GetDefaultSceneTextureUV(Parameters, 1);
float2 px = View.BufferSizeAndInvSize.zw * max(1.0, View.ViewSizeAndInvSize.y / 1080.0) * 1.0;
// The ink goes on before the frames are smoothed over time: depth shifts a little with every frame, and lines drawn later would
// crawl even when nothing moves. The colours here are linear, and the drawing is mixed as it is seen.
float3 picture = pow(max(SceneTextureLookup(GetDefaultSceneTextureUV(Parameters, 14), 14, false).rgb, 0), 1 / 2.2);
float here = SceneTextureLookup(uv, 1, false).r;
float3 n = normalize(SceneTextureLookup(uv, 8, false).rgb + 1e-5);
float2 steps[4] = { float2(1, 0), float2(0, 1), float2(0.707, 0.707), float2(0.707, -0.707) };
float jump = 0, crease = 0;
for (int k = 0; k < 4; k++)
{
    float2 a = uv + steps[k] * px, b = uv - steps[k] * px;
    float da = SceneTextureLookup(a, 1, false).r, db = SceneTextureLookup(b, 1, false).r;
    // On any flat surface 1/depth changes evenly, so this is zero there however steeply it is seen.
    jump = max(jump, abs(here / da + here / db - 2));
    float3 na = normalize(SceneTextureLookup(a, 8, false).rgb + 1e-5), nb = normalize(SceneTextureLookup(b, 8, false).rgb + 1e-5);
    crease = max(crease, 1 - dot(na, nb));
}
float metres = here * 0.01;
float ink = smoothstep(0.012, 0.035, jump);
ink = max(ink, smoothstep(0.35, 0.75, crease) * smoothstep(420, 160, metres) * 0.85);
ink *= lerp(1.0, 0.22, smoothstep(200, 2500, metres));
float3 haze = pow($night-low$, 1 / 2.2);
float far = 1 - exp(-max(metres - 150, 0) / 5200);
picture = metres < 250000 ? lerp(picture, haze, far * 0.75) : picture;
// The angel is light, so no line is drawn across it. It writes only to the custom depth.
float2 here_uv = GetDefaultSceneTextureUV(Parameters, 13);
float light = SceneTextureLookup(here_uv, 13, false).r;
ink *= light < here ? 0 : 1;
float2 spot = floor(Parameters.SvPosition.xy / 1.5);
float grain = frac(sin(dot(spot, float2(12.9898, 78.233))) * 43758.5453) - 0.5;
// In the dark a brown line would shine, so lines are always darker than what they are drawn on.
float3 line_colour = min(pow($ink$, 1 / 2.2), picture * 0.42);
return pow(max(lerp(picture, line_colour, ink * 0.92) * (1 + grain * 0.018), 0), 2.2);
