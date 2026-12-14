/**
 * The look of the viewer, in one place so it can be swapped (the manifesto: a new look is a new
 * renderer, the data stays the same). This one leans toward the Hey Bible "Storybook Sticker"
 * style: warm, flat-shaded colour bands and toon lighting. The matching CSS is theme.css.
 */
import * as THREE from 'three';

export interface Theme {
  background: string;
  fog: { color: string; near: number; far: number };
  water: string;
  /** Elevation (m) to colour stops, low to high. */
  elevation: [number, string][];
  marker: string;
  markerAlternative: string;
  sun: { color: string; intensity: number; direction: [number, number, number] };
  ambient: { color: string; intensity: number };
  /** Number of light bands in the toon ramp. */
  toonSteps: number;
}

export const STORYBOOK: Theme = {
  background: '#f6e7c8',
  fog: { color: '#f6e7c8', near: 90_000, far: 260_000 },
  water: '#86bfc4',
  elevation: [
    [-430, '#e9cf98'],
    [-200, '#e3cf9a'],
    [0, '#cfd39b'],
    [250, '#a8c389'],
    [500, '#bdb978'],
    [750, '#d1a96b'],
    [1000, '#b98a5f'],
    [1250, '#efe2c8'],
  ],
  marker: '#d9674a',
  markerAlternative: '#7d6aa8',
  sun: { color: '#fff1d6', intensity: 2.4, direction: [-0.6, 0.9, 0.35] },
  ambient: { color: '#f3dcc0', intensity: 1.1 },
  toonSteps: 4,
};

const tmp = new THREE.Color();
const tmp2 = new THREE.Color();

/** The terrain colour for an elevation, interpolated between the theme's stops. */
export function elevationColor(theme: Theme, elevation: number, out: THREE.Color): THREE.Color {
  const stops = theme.elevation;
  const first = stops[0]!;
  if (elevation <= first[0]) return out.set(first[1]);
  for (let i = 1; i < stops.length; i++) {
    const [h1, c1] = stops[i]!;
    const [h0, c0] = stops[i - 1]!;
    if (elevation <= h1) return out.copy(tmp.set(c0)).lerp(tmp2.set(c1), (elevation - h0) / (h1 - h0));
  }
  return out.set(stops[stops.length - 1]![1]);
}

export function toonGradient(steps: number): THREE.DataTexture {
  const data = new Uint8Array(steps * 4);
  for (let i = 0; i < steps; i++) {
    const v = Math.round(110 + (145 * i) / Math.max(1, steps - 1));
    data.set([v, v, v, 255], i * 4);
  }
  const texture = new THREE.DataTexture(data, steps, 1, THREE.RGBAFormat);
  texture.minFilter = THREE.NearestFilter;
  texture.magFilter = THREE.NearestFilter;
  texture.needsUpdate = true;
  return texture;
}

export function terrainMaterial(theme: Theme): THREE.Material {
  return new THREE.MeshToonMaterial({ vertexColors: true, gradientMap: toonGradient(theme.toonSteps) });
}

export function markerMaterial(theme: Theme, alternative: boolean): THREE.Material {
  return new THREE.MeshToonMaterial({ color: alternative ? theme.markerAlternative : theme.marker, gradientMap: toonGradient(3) });
}

export function applyLighting(theme: Theme, scene: THREE.Scene): void {
  scene.background = new THREE.Color(theme.background);
  scene.fog = new THREE.Fog(theme.fog.color, theme.fog.near, theme.fog.far);
  const sun = new THREE.DirectionalLight(theme.sun.color, theme.sun.intensity);
  sun.position.set(...theme.sun.direction);
  scene.add(sun, new THREE.AmbientLight(theme.ambient.color, theme.ambient.intensity));
}
