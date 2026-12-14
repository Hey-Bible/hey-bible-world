import * as THREE from 'three';
import { elevationColor, terrainMaterial, type Theme } from '../theme.js';
import { heightAtPixel, isWater, pixelToLonLat, toLocal, type LocalFrame, type Mosaic } from './mosaic.js';

/**
 * One mesh for the whole mosaic, sampling every `stride`-th pixel. Heights are in metres on the y
 * axis; vertical exaggeration is the mesh's y scale. Triangles touching a pixel with no data
 * (outside the terrain bbox) are left out.
 */
export function buildTerrainMesh(mosaic: Mosaic, frame: LocalFrame, stride: number, theme: Theme): THREE.Mesh {
  const nx = Math.floor((mosaic.width - 1) / stride) + 1;
  const ny = Math.floor((mosaic.height - 1) / stride) + 1;
  const positions = new Float32Array(nx * ny * 3);
  const colors = new Float32Array(nx * ny * 3);
  const valid = new Uint8Array(nx * ny);
  const color = new THREE.Color();
  const water = new THREE.Color(theme.water);

  for (let j = 0; j < ny; j++) {
    for (let i = 0; i < nx; i++) {
      const px = i * stride;
      const py = j * stride;
      const k = j * nx + i;
      const { lon, lat } = pixelToLonLat(mosaic, px, py);
      const { x, z } = toLocal(frame, lon, lat);
      const h = heightAtPixel(mosaic, px, py);
      valid[k] = Number.isNaN(h) ? 0 : 1;
      positions.set([x, Number.isNaN(h) ? 0 : h, z], k * 3);
      (isWater(mosaic, px, py) ? water : elevationColor(theme, h, color)).toArray(colors, k * 3);
    }
  }

  const indices: number[] = [];
  for (let j = 0; j < ny - 1; j++) {
    for (let i = 0; i < nx - 1; i++) {
      const a = j * nx + i;
      const b = a + 1;
      const c = a + nx;
      const d = c + 1;
      if (valid[a] && valid[c] && valid[b]) indices.push(a, c, b);
      if (valid[b] && valid[c] && valid[d]) indices.push(b, c, d);
    }
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  const mesh = new THREE.Mesh(geometry, terrainMaterial(theme));
  mesh.name = 'terrain';
  return mesh;
}
