/** The guided camera flight between two points, as pure maths so it can be tested. */

export interface Vec3 {
  x: number;
  y: number;
  z: number;
}

export interface FlightOptions {
  /** Metres the camera trails behind the point it is passing over. */
  back: number;
  /** Minimum metres between the camera and the ground below and ahead of it. */
  clearance: number;
  /** How far ahead along the path the camera looks, as a fraction of the path. */
  lookAhead: number;
}

export const DEFAULT_FLIGHT: FlightOptions = { back: 7000, clearance: 3200, lookAhead: 0.12 };

export function smoothstep(t: number): number {
  const c = Math.min(1, Math.max(0, t));
  return c * c * (3 - 2 * c);
}

/**
 * The camera pose at time t (0–1) of a flight from `from` to `to` over the ground. `groundAt` gives
 * the (already exaggerated) ground height at a local x, z. The flight ends looking at `to` from
 * behind and above, which is where the orbit controls take over.
 */
export function flightPose(
  from: { x: number; z: number },
  to: { x: number; z: number },
  t: number,
  groundAt: (x: number, z: number) => number,
  options: FlightOptions = DEFAULT_FLIGHT,
): { position: Vec3; target: Vec3 } {
  const s = smoothstep(t);
  const dx = to.x - from.x;
  const dz = to.z - from.z;
  const length = Math.hypot(dx, dz) || 1;
  const ux = dx / length;
  const uz = dz / length;
  const along = { x: from.x + dx * s, z: from.z + dz * s };
  const ahead = Math.min(1, s + options.lookAhead);
  const target = { x: from.x + dx * ahead, z: from.z + dz * ahead };
  // Look ahead early in the flight and settle on the destination at the end.
  const settle = smoothstep((t - 0.75) / 0.25);
  const look = { x: target.x + (to.x - target.x) * settle, z: target.z + (to.z - target.z) * settle };
  const cam = { x: along.x - ux * options.back, z: along.z - uz * options.back };

  let ground = Number.NEGATIVE_INFINITY;
  for (const f of [0, 0.25, 0.5, 0.75, 1]) {
    ground = Math.max(ground, safe(groundAt(cam.x + (along.x - cam.x) * f, cam.z + (along.z - cam.z) * f)));
  }
  return {
    position: { x: cam.x, y: ground + options.clearance, z: cam.z },
    target: { x: look.x, y: safe(groundAt(look.x, look.z)), z: look.z },
  };
}

function safe(h: number): number {
  return Number.isFinite(h) ? h : 0;
}
