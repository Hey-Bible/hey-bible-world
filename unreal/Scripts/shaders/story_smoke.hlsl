// Smoke of incense as an illustrator draws it: three ribbons that wind around each other, each with a pale edge. UV0 runs from 0 to 1 across and up.
float y = UV0.y, x = (UV0.x - 0.5) * 2, t = Clock * 0.55;
float cover = 0, edge = 0;
for (int k = 0; k < 3; k++)
{
    float s = k * 2.1;
    float high = 0.92 - 0.16 * k;
    float way = (0.05 + 0.42 * y) * sin(y * (7.5 + k) - t + s) + 0.10 * y * sin(y * 15 - t * 1.4 + s);
    float wide = (0.030 + 0.085 * sin(3.14159 * saturate(y / high))) * smoothstep(high, high - 0.30, y) * (0.75 + 0.25 * sin(y * 11 + t + s));
    float away = abs(x - way);
    float in_ = smoothstep(wide + 0.008, wide - 0.008, away) * step(0.004, wide);
    edge = lerp(edge, smoothstep(wide * 0.55, wide * 0.55 + 0.02, away), in_);
    cover = max(cover, in_);
}
float rises = smoothstep(y - 0.05, y + 0.05, saturate((Host - 0.24) / 0.26) * 1.15);
Cover = cover * rises * smoothstep(0.0, 0.015, y) * smoothstep(1.0, 0.55, y) * 0.80;
return lerp($paper-shade$, $white$, edge);
