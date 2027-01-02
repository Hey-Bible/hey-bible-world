// The light around an angel who looks like a man: a soft shine that is strongest close to him. It is drawn on the far side of a hull around
// him, so he stands before it from wherever somebody looks.
float facing = abs(dot(normalize(VN), normalize(Cam - WP)));
float r = sqrt(saturate(1 - facing * facing));
float shimmer = 1 + 0.04 * sin(Clock * 1.7) + 0.02 * sin(Clock * 4.3 + 1);
float glow = (exp(-r * r * 4.2) - exp(-4.2)) * smoothstep(1.0, 0.7, r);
Cover = 0;
float away = smoothstep(125, 190, length(Cam.xy - Middle.xy));  // somebody who stands in his light still sees the others
return float3(1.0, 0.84, 0.58) * glow * 1.6 * shimmer * (0.6 + 0.4 * Glory) * Near * away * (Side < 0 ? 1 : 0);
