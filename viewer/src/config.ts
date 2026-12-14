/** Settings for this slice of the world. Change these, not the code, to point the viewer elsewhere. */
export const CONFIG = {
  /** Where world.json, sources.json and terrain/ are served from. */
  dataBase: import.meta.env.VITE_DATA_BASE ?? './data/',
  /** Terrain tiles (TileJSON). Override to serve tiles from R2 once #12 lands. */
  terrainTileJson: import.meta.env.VITE_TERRAIN_TILEJSON ?? './data/terrain/tiles.json',
  /** Sample every nth tile pixel when building the mesh. 2 at zoom 10 is about 250 m between vertices. */
  meshStride: 2,
  verticalExaggeration: { min: 1, max: 6, default: 2.5 },
  /**
   * The Nativity window for the timeline, in historical years (negative is BC). Wide enough for the
   * dates usually proposed for the birth and for Luke's census of Quirinius (AD 6).
   */
  timeline: { from: -10, to: 7 },
  /** The guided flight. Ids are tried first, then names, so the viewer works with any data build. */
  journey: {
    from: { ids: ['place.nazareth'], names: ['Nazareth'] },
    to: { ids: ['place.bethlehem-judah', 'place.bethlehem'], names: ['Bethlehem'] },
    seconds: 14,
  },
};
