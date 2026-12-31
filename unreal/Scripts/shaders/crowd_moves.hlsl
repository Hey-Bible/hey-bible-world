// Where a point of somebody in the crowd is now: cast/looped.py says how the picture is laid out. All copies share it, and
// each is at another moment of the loop. The frames in between are filled in. Then the head turns: necks.py says where the neck is,
// and the app how far. What is below the neck stays, and so do hands beside the head.
float at = frac(Now * Rate + Phase) * Frames;
int a = (int)floor(at) % (int)Frames, b = (a + 1) % (int)Frames;
int2 spot = (int2)round(Number);
int block = (int)(2 * Rows);
float t = frac(at);
float3 off = 100 * lerp(Moves.Load(int3(spot.x, a * block + spot.y, 0)).rgb, Moves.Load(int3(spot.x, b * block + spot.y, 0)).rgb, t);
if (Faces > 0.5)
{
	// What a face does is at the end of the picture: blink, speak, smile and look aside. cast/face_rows.py says how far each point goes.
	int row = (int)(Frames * block) + spot.y, rows = (int)Rows;
	float own = frac(Phase * 7.31), turns = Now / 4.3 + own * 17, which = floor(turns);
	float when = 0.1 + 0.8 * frac(sin(which * 12.9898 + own * 78.233) * 43758.5453);
	float blink = 1 - smoothstep(0.05, 0.13, abs(frac(turns) - when) * 4.3);
	// Words come in runs with a pause between them, and syllables are not all alike. They follow no text.
	float run = smoothstep(-0.35, 0.05, sin(6.2832 * (Now / 5.7 + own)) + 0.45 * sin(6.2832 * (Now / 2.3 + own * 3)));
	float beat = 0.5 + 0.5 * sin(6.2832 * (Now * 3.1 + own * 5) + 1.7 * sin(6.2832 * Now * 0.83));
	float speak = Speaks * run * beat * (0.55 + 0.45 * sin(6.2832 * (Now * 1.37 + own * 9)));
	// Eyes are never quite still, unless they rest on somebody.
	float darts = Now / 1.9 + own * 11, to = 0.3 * (frac(sin(floor(darts) * 4.898 + own * 41.7) * 43758.5453) - 0.5);
	float from = 0.3 * (frac(sin((floor(darts) - 1) * 4.898 + own * 41.7) * 43758.5453) - 0.5);
	float aside = Gaze + (1 - Warm) * lerp(from, to, saturate(frac(darts) * 1.9 / 0.07));
	off += 100 * (blink * Moves.Load(int3(spot.x, row, 0)).rgb + speak * Moves.Load(int3(spot.x, row + rows, 0)).rgb
		+ Warm * Moves.Load(int3(spot.x, row + 2 * rows, 0)).rgb - aside * Moves.Load(int3(spot.x, row + 3 * rows, 0)).rgb);
}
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
