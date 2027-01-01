// The middle of the hull around an angel, from a corner of it and the way that corner faces. AURA_M in story_annunciation.py, in centimetres.
float3 size = float3(98, 98, 134), n = normalize(VN);
return WP - n * size * size / length(n * size);
