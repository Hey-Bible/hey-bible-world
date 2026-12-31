// Where a point of somebody in the crowd is now: cast/looped.py says how the picture is laid out. All copies share it, and
// each is at another moment of the loop. The frames in between are filled in. Then the head turns: necks.py says where the neck is,
// and the app how far. What is below the neck stays, and so do hands beside the head.
float at = frac(Now * Rate + Phase) * Frames;
int a = (int)floor(at) % (int)Frames, b = (a + 1) % (int)Frames;
int2 spot = (int2)round(Number);
int block = (int)(2 * Rows);
float t = frac(at);
float3 off = 100 * lerp(Moves.Load(int3(spot.x, a * block + spot.y, 0)).rgb, Moves.Load(int3(spot.x, b * block + spot.y, 0)).rgb, t);
Facing = lerp(Moves.Load(int3(spot.x, a * block + (int)Rows + spot.y, 0)).rgb, Moves.Load(int3(spot.x, b * block + (int)Rows + spot.y, 0)).rgb, t);
if (abs(Look) < 0.001 || Bend.z <= 0)
{
	return off;
}
float share = smoothstep(Bend.x, Bend.y, Rest.z) * (1 - smoothstep(Bend.z, 1.4 * Bend.z, length(Rest.xy - Neck.xy)));
float c = cos(Look * share), s = sin(Look * share);
float2x2 turn = float2x2(c, -s, s, c);
float3 to = Rest + off;
to.xy = Neck.xy + mul(turn, to.xy - Neck.xy);
// Neck.z: how far a head cloth gives way to the shoulders, or, below zero, how far the skin under a collar draws in. Hands do not,
// and neither does a hem far below that has the colour of the head cloth.
float gives = smoothstep(Bend.x - 25, Bend.x - 12, Rest.z) * (Neck.z >= 0 ? 1 : 1 - smoothstep(Bend.z, 1.4 * Bend.z, length(Rest.xy - Neck.xy)));
to.xy += normalize(to.xy - Neck.xy + 0.001) * Neck.z * gives * abs(sin(Look)) * (1 - share);
Facing.xy = mul(turn, Facing.xy);
return to - Rest;
