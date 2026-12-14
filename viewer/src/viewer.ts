import * as THREE from 'three';
import { MapControls } from 'three/addons/controls/MapControls.js';
import { CSS2DObject, CSS2DRenderer } from 'three/addons/renderers/CSS2DRenderer.js';
import { kindOf, placeLocations, primaryLocation, type Entity, type Event, type Place, type World } from './data.js';
import { flightPose, smoothstep } from './flight.js';
import { buildTerrainMesh } from './terrain/mesh.js';
import { boundsOf, frameFor, fromLocal, sampleHeight, toLocal, type LocalFrame, type Mosaic, type TileJson } from './terrain/mosaic.js';
import { applyLighting, markerMaterial, type Theme } from './theme.js';

export interface ViewerOptions {
  stage: HTMLElement;
  labels: HTMLElement;
  mosaic: Mosaic;
  tileJson: TileJson;
  world: World;
  theme: Theme;
  stride: number;
  exaggeration: number;
  onSelect: (id: string) => void;
}

export interface Viewer {
  setExaggeration(value: number): void;
  flyBetween(from: Place, to: Place, seconds: number, done: () => void): void;
  focusEntity(entity: Entity): void;
  resetView(): void;
  highlight(id: string | null): void;
  setActivePlaces(ids: Set<string>): void;
  triangleCount(): number;
}

interface Marker {
  placeId: string;
  lon: number;
  lat: number;
  elevation: number;
  alternative: boolean;
  pin: THREE.Object3D;
  label: CSS2DObject;
}

type Animation = (now: number) => boolean;

const PIN_HEIGHT = 1400;

export function createViewer(options: ViewerOptions): Viewer {
  const { mosaic, world, theme } = options;
  const bounds = boundsOf(options.tileJson);
  const frame: LocalFrame = frameFor(bounds);
  let exaggeration = options.exaggeration;

  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  options.stage.appendChild(renderer.domElement);
  const labelRenderer = new CSS2DRenderer({ element: options.labels });

  const scene = new THREE.Scene();
  applyLighting(theme, scene);
  const camera = new THREE.PerspectiveCamera(45, 1, 50, 600_000);

  const terrain = buildTerrainMesh(mosaic, frame, options.stride, theme);
  terrain.scale.y = exaggeration;
  scene.add(terrain);

  const controls = new MapControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.maxPolarAngle = Math.PI * 0.47;
  controls.minDistance = 1500;
  controls.maxDistance = 350_000;
  controls.listenToKeyEvents(window);

  const groundAt = (x: number, z: number) => {
    const { lon, lat } = fromLocal(frame, x, z);
    const h = sampleHeight(mosaic, lon, lat);
    return (Number.isNaN(h) ? 0 : h) * exaggeration;
  };

  // Markers: one pin and label per located place, smaller pins for alternative locations.
  const markers: Marker[] = [];
  const pinGeometry = new THREE.ConeGeometry(260, PIN_HEIGHT, 12).rotateX(Math.PI).translate(0, PIN_HEIGHT / 2, 0);
  const headGeometry = new THREE.SphereGeometry(420, 16, 12).translate(0, PIN_HEIGHT, 0);
  for (const place of world.places) {
    // The first default location gets the main pin; every alternative location gets a small one.
    const locations = placeLocations(place).filter((l, i) => i === 0 || l.alternative !== undefined);
    for (const location of locations) {
      const alternative = location.alternative !== undefined;
      const elevation = sampleHeight(mosaic, location.lon, location.lat);
      if (Number.isNaN(elevation)) continue; // Outside the terrain slice.
      const material = markerMaterial(theme, alternative);
      const pin = new THREE.Group();
      pin.add(new THREE.Mesh(pinGeometry, material), new THREE.Mesh(headGeometry, material));
      pin.userData.placeId = place.id;
      const el = document.createElement('button');
      el.type = 'button';
      el.className = `marker${alternative ? ' alternative' : ''}`;
      el.dataset.open = place.id;
      el.textContent = alternative ? `${place.name}: alternative` : place.name;
      el.title = location.text;
      const label = new CSS2DObject(el);
      label.center.set(0.5, 1.6);
      scene.add(pin, label);
      markers.push({ placeId: place.id, lon: location.lon, lat: location.lat, elevation, alternative, pin, label });
    }
  }

  /** Places pins on the (exaggerated) ground and sizes them with distance, so they stay readable close up. */
  const positionMarkers = () => {
    for (const m of markers) {
      const { x, z } = toLocal(frame, m.lon, m.lat);
      const y = m.elevation * exaggeration;
      m.pin.position.set(x, y, z);
      const scale = Math.min(1, Math.max(0.08, camera.position.distanceTo(m.pin.position) / 60_000)) * (m.alternative ? 0.6 : 1);
      m.pin.scale.setScalar(scale);
      m.label.position.set(x, y + PIN_HEIGHT * scale, z);
    }
  };
  // Click a pin in the 3D view.
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let down: { x: number; y: number } | null = null;
  renderer.domElement.addEventListener('pointerdown', (e) => (down = { x: e.clientX, y: e.clientY }));
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > 4) return;
    const rect = renderer.domElement.getBoundingClientRect();
    pointer.set(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    const hit = raycaster.intersectObjects(markers.map((m) => m.pin), true)[0];
    let o: THREE.Object3D | null = hit?.object ?? null;
    while (o && !o.userData.placeId) o = o.parent;
    if (o) options.onSelect(o.userData.placeId as string);
  });

  // Camera
  const home = () => {
    const centre = toLocal(frame, (bounds.west + bounds.east) / 2, (bounds.south + bounds.north) / 2);
    return {
      position: new THREE.Vector3(centre.x - 25_000, 120_000, centre.z + 150_000),
      target: new THREE.Vector3(centre.x, 0, centre.z),
    };
  };
  const setPose = (position: THREE.Vector3, target: THREE.Vector3) => {
    camera.position.copy(position);
    controls.target.copy(target);
    camera.lookAt(target);
  };
  const initial = home();
  setPose(initial.position, initial.target);

  let animation: Animation | null = null;
  const tweenTo = (position: THREE.Vector3, target: THREE.Vector3, ms: number, done?: () => void) => {
    const p0 = camera.position.clone();
    const t0 = controls.target.clone();
    const start = performance.now();
    controls.enabled = false;
    animation = (now) => {
      const s = smoothstep((now - start) / ms);
      setPose(p0.clone().lerp(position, s), t0.clone().lerp(target, s));
      if (s < 1) return true;
      controls.enabled = true;
      done?.();
      return false;
    };
  };

  const resize = () => {
    const { clientWidth: w, clientHeight: h } = options.stage;
    renderer.setSize(w, h);
    labelRenderer.setSize(w, h);
    camera.aspect = w / Math.max(1, h);
    camera.updateProjectionMatrix();
  };
  window.addEventListener('resize', resize);
  resize();

  renderer.setAnimationLoop((now) => {
    const current = animation;
    // An animation may start the next one when it finishes (the flight follows its lead-in tween).
    if (current && !current(now) && animation === current) animation = null;
    if (!animation) controls.update();
    positionMarkers();
    renderer.render(scene, camera);
    labelRenderer.render(scene, camera);
  });

  const located = (place: Place) => {
    const loc = primaryLocation(place);
    return loc ? toLocal(frame, loc.lon, loc.lat) : null;
  };

  return {
    setExaggeration(value) {
      exaggeration = value;
      terrain.scale.y = value;
      positionMarkers();
      controls.target.y = groundAt(controls.target.x, controls.target.z);
    },

    flyBetween(from, to, seconds, done) {
      const a = located(from);
      const b = located(to);
      if (!a || !b) return;
      const p = flightPose(a, b, 0, groundAt);
      // Ease from wherever the camera is to the start of the flight, then fly.
      tweenTo(new THREE.Vector3(p.position.x, p.position.y, p.position.z), new THREE.Vector3(p.target.x, p.target.y, p.target.z), 1500, () => {
        const start = performance.now();
        controls.enabled = false;
        animation = (now) => {
          const t = Math.min(1, (now - start) / (seconds * 1000));
          const pose = flightPose(a, b, t, groundAt);
          setPose(new THREE.Vector3(pose.position.x, pose.position.y, pose.position.z), new THREE.Vector3(pose.target.x, pose.target.y, pose.target.z));
          if (t < 1) return true;
          controls.enabled = true;
          done();
          return false;
        };
      });
    },

    focusEntity(entity) {
      let place: Place | undefined;
      if (kindOf(entity.id) === 'place') place = entity as Place;
      else if (kindOf(entity.id) === 'event') {
        place = (entity as Event).places?.map((id) => world.entities.get(id) as Place | undefined).find((p) => p && primaryLocation(p));
      }
      const at = place ? located(place) : null;
      if (!at) return;
      const target = new THREE.Vector3(at.x, groundAt(at.x, at.z), at.z);
      tweenTo(target.clone().add(new THREE.Vector3(-6000, 9000, 12000)), target, 1600);
    },

    resetView() {
      const h = home();
      tweenTo(h.position, h.target, 1200);
    },

    highlight(id) {
      for (const m of markers) m.label.element.classList.toggle('selected', m.placeId === id);
    },

    setActivePlaces(ids) {
      for (const m of markers) m.label.element.classList.toggle('inactive', !ids.has(m.placeId));
    },

    triangleCount() {
      return (terrain.geometry.index?.count ?? 0) / 3;
    },
  };
}
