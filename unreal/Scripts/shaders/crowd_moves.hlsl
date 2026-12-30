// Where a point of somebody in the crowd is now: cast/looped.py says how the picture is laid out. All copies share it, and
// each is at another moment of the loop. The frames in between are filled in.
float at = frac(Now * Rate + Phase) * Frames;
int a = (int)floor(at) % (int)Frames, b = (a + 1) % (int)Frames;
int2 spot = (int2)round(Number);
int block = (int)(2 * Rows);
float t = frac(at);
float3 off = lerp(Moves.Load(int3(spot.x, a * block + spot.y, 0)).rgb, Moves.Load(int3(spot.x, b * block + spot.y, 0)).rgb, t);
Facing = lerp(Moves.Load(int3(spot.x, a * block + (int)Rows + spot.y, 0)).rgb, Moves.Load(int3(spot.x, b * block + (int)Rows + spot.y, 0)).rgb, t);
return off * 100;
