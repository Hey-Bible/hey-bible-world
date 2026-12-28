import type { Frame } from '../unreal/country.js';
import type { BBox } from '../terrain/grid.js';

/** The sticker palette ("Storybook Sticker Style"), by role. The Unreal look has its own copy in unreal/Scripts/looks.py. */
export const PALETTE = {
  cream: '#ECE3D3', paper: '#F6EFE2', ink: '#33241F', brown: '#574133', stone: '#A79C8C',
  sky: '#B7CFD8', water: '#8FB3C2', wheat: '#D9BD78', house: '#E0CBA6', white: '#FFF8E8',
  terracotta: '#B25A38', plum: '#7C4A6B', gold: '#C98A1B', night: '#3B465E', leaf: '#5E7040',
} as const;
export type Colour = keyof typeof PALETTE;

export type Side = 'left' | 'right';

/** A curve between two places, for a way the sources do not describe. */
export interface Line {
  from: string;
  to: string;
  bend: number;
  /** Where the line crosses the edge, when the straight way to a place outside the map would run over the sea. */
  edge?: Frame;
}

interface JourneyText {
  event: string;
  title: string;
  /** The claim of the event that says how sure this is. */
  claim: string;
  text: string;
}

export type RoadJourney = JourneyText & { roads: string[]; colours: Record<string, Colour> };
export type LineJourney = JourneyText & { line: Line; colour: Colour };
export type MapJourney = RoadJourney | LineJourney;

export interface MapConfig {
  title: string;
  subtitle: string;
  view: BBox;
  width_px: number;
  places: { place: string; icon?: 'village' | 'city'; side: Side }[];
  waters: { name: string; at: Frame; turn_deg?: number }[];
  journeys: MapJourney[];
}
