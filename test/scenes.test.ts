import { readFile } from 'node:fs/promises';
import { parse, stringify } from 'yaml';
import { beforeAll, describe, expect, it } from 'bun:test';
import { checkData } from '../src/check.js';
import { checkScene, loadScenes, missingVerses, resolvePosition, type SceneSpec } from '../src/scenes.js';
import type { Entity } from '../src/types.js';
import type { BibleIndex } from '../src/validate/bible.js';
import { runValidation } from '../src/validate/run.js';
import { sampleWith } from './helpers.js';

const ROOT = new URL('..', import.meta.url).pathname;
const PATH = 'scenes/nativity/shepherds.yaml';

let entities: Map<string, Entity>;
let text: string;

beforeAll(async () => {
  entities = new Map([...(await checkData(ROOT)).entities].map(([id, e]) => [id, e.entity]));
  text = await readFile(`${ROOT}/${PATH}`, 'utf8');
});

/** The problems with the shepherds' spec after `edit` changes it. */
function problemsAfter(edit: (spec: any) => void, path = PATH): string[] {
  const data = parse(text);
  edit(data);
  return checkScene({ path, data }, entities).map((p) => p.message);
}

describe('the shepherds scene', () => {
  it('passes every check', () => {
    expect(problemsAfter(() => {})).toEqual([]);
  });

  it('presents its viewpoint as a staging choice, not a claim', () => {
    const { staging } = parse(text) as SceneSpec;
    expect(staging.viewpoint.basis).toBe('staging-choice');
    expect(staging.viewpoint.claim).toBeUndefined();
  });
});

describe('references to the data', () => {
  it('rejects entities that do not exist', () => {
    expect(problemsAfter((s) => (s.event = 'event.nope'))).toEqual(['refers to "event.nope", which does not exist']);
    expect(problemsAfter((s) => (s.place = 'place.nope'))).toEqual(['refers to "place.nope", which does not exist']);
    expect(problemsAfter((s) => (s.cast[0].entity = 'person.nope'))).toEqual(['refers to "person.nope", which does not exist']);
  });

  it('rejects claims and positions that do not exist', () => {
    expect(problemsAfter((s) => (s.positions[1].claim = 'place.bethlehem-judah#nope'))).toEqual([
      'refers to claim "place.bethlehem-judah#nope", which does not exist',
    ]);
    expect(problemsAfter((s) => (s.positions[2].position = 'alternative 2'))).toEqual(['"event.birth-of-jesus#day" has no alternative 2 (it has 1)']);
    expect(problemsAfter((s) => (s.positions[2].position = 'alternative 1'))).toEqual([]);
    expect(problemsAfter((s) => (s.cast[1].claims = ['person.nope#x']))).toEqual(['refers to "person.nope", which does not exist']);
  });

  it('rejects two positions on one question', () => {
    expect(problemsAfter((s) => s.positions.push({ ...s.positions[2], position: 'alternative 1' }))).toEqual([
      'takes two positions on "event.birth-of-jesus#day"',
    ]);
  });

  it('rejects people and places that are not part of the event', () => {
    expect(problemsAfter((s) => (s.place = 'place.nazareth'))).toEqual([
      'place.nazareth is not one of the places of event.announcement-to-the-shepherds',
    ]);
    expect(problemsAfter((s) => (s.cast[0].entity = 'person.magi'))).toEqual([
      'person.magi is not a participant in event.announcement-to-the-shepherds',
    ]);
  });

  it('keeps verses inside the event, and shots inside the scene', () => {
    const errors = problemsAfter((s) => (s.verses = ['Luke 2:8-21']));
    expect(errors).toEqual(['Luke 2:8-21 is outside the passages of event.announcement-to-the-shepherds (Luke 2:8-20)']);
    expect(problemsAfter((s) => (s.shots[3].verses = ['Luke 2:15']))).toEqual([
      'shots.heavenly-host: Luke 2:15 is outside the verses of the scene (Luke 2:8-14)',
    ]);
  });

  it('needs a location, and a stated position on it, to place a village', () => {
    expect(problemsAfter((s) => s.positions.shift())).toEqual([
      'props.bethlehem uses "place.bethlehem-judah#location", so positions must say which position the scene takes on it',
    ]);
    expect(
      problemsAfter((s) => {
        s.props.find((p: any) => p.id === 'bethlehem').claim = 'place.bethlehem-judah#a-village';
      }),
    ).toEqual(['"place.bethlehem-judah#a-village" gives no location for props.bethlehem']);
  });

  it('resolves a default position and an alternative', () => {
    expect(resolvePosition(entities, 'place.bethlehem-judah#location')).toMatchObject({ location: { lat: 31.704306 } });
    expect(resolvePosition(entities, 'event.birth-of-jesus#day', 'alternative 1')).toMatchObject({ basis: 'tradition' });
  });
});

describe('staging', () => {
  it('needs a claim with a location before a viewpoint can say it rests on one', () => {
    const located = (claim?: string) => (s: any) => Object.assign(s.staging.viewpoint, { basis: 'located-claim', claim });
    expect(problemsAfter(located()).join()).toContain('/staging/viewpoint');
    expect(problemsAfter(located('place.shepherds-fields#near-bethlehem'))).toEqual([
      'the viewpoint rests on "place.shepherds-fields#near-bethlehem", which gives no location',
    ]);
    // The shepherds' field is not at the village, so it cannot rest on the village's location.
    expect(problemsAfter(located('place.bethlehem-judah#location'))).toEqual([
      'the viewpoint rests on "place.bethlehem-judah#location", but is 0.9 km from its location',
    ]);
    const there = (s: any) => {
      located('place.bethlehem-judah#location')(s);
      Object.assign(s.staging.viewpoint, { lat: 31.704306, lon: 35.207639 });
    };
    expect(problemsAfter(there)).toEqual([]);
    // A staging choice cannot borrow a claim's authority.
    expect(problemsAfter((s) => (s.staging.viewpoint.claim = 'place.bethlehem-judah#location'))).not.toEqual([]);
  });

  it('must say so when something is drawn larger than life', () => {
    expect(problemsAfter((s) => (s.props.find((p: any) => p.kind === 'village').scale = 4))).toEqual([
      'props.bethlehem is drawn larger than life, so staging.choices needs a "village-scale" entry that says so',
    ]);
  });
});

describe('depiction', () => {
  it('never lets the angel of the Lord be drawn as a figure', () => {
    const asFigure = problemsAfter((s) => {
      s.cast[1] = {
        entity: 'person.angel-of-the-lord',
        depict: 'figures',
        members: [{ id: 'angel', look: 'shepherd-adult', pose: 'standing', at: [0, 0], facing_deg: 0 }],
      };
    });
    expect(asFigure).toEqual(['person.angel-of-the-lord must be depicted as light, never as a figure (see MANIFESTO.md)']);
  });

  it('does not let a light have a figure\'s members or a look', () => {
    expect(problemsAfter((s) => (s.cast[1].members = s.cast[0].members))).not.toEqual([]);
    expect(problemsAfter((s) => (s.cast[1].look = 'winged'))).not.toEqual([]);
  });
});

describe('structure', () => {
  it('matches the id to the path', () => {
    expect(problemsAfter(() => {}, 'scenes/nativity/fields.yaml')).toEqual(['the path must match the id: expected scenes/nativity/shepherds.yaml']);
  });

  it('rejects duplicate ids, late key frames and shots of things that are not there', () => {
    expect(
      problemsAfter((s) => {
        s.props[0].id = 'elder';
        s.shots[0].key_frame_at = 5;
        s.shots[1].id = 'watch';
      }),
    ).toEqual([
      'duplicate cast or prop id "elder"',
      'duplicate shot id "watch"',
      'shots.watch: key_frame_at must be less than seconds',
      'shots.watch: shows "fire", which is not in the cast or props',
    ]);
  });

  it('reports schema errors by field', () => {
    expect(problemsAfter((s) => (s.time_of_day = 'midnight'))).toEqual(['/time_of_day: must be one of "dawn", "day", "dusk", "night"']);
    expect(problemsAfter((s) => (s.style = 'realistic'))).toEqual(['(top level): unknown field "style"']);
  });
});

describe('npm run check and npm run validate', () => {
  it('pass when there are no scenes', async () => {
    expect(await loadScenes(await sampleWith())).toEqual({ scenes: [], problems: [] });
  });

  it('report bad scene files by path', async () => {
    const root = await sampleWith({ 'scenes/nativity/a.yml': 'id: x', 'scenes/nativity/b.yaml': 'a: [', [PATH]: text });
    const { scenes, problems } = await checkData(root);
    expect(scenes).toEqual([]);
    const messages = problems.map((p) => `${p.path}: ${p.message}`);
    expect(messages[0]).toBe('scenes/nativity/a.yml: Scene specs must use the .yaml extension.');
    expect(messages[1]).toContain('scenes/nativity/b.yaml: Not valid YAML');
    // The sample data has Bethlehem but no shepherds.
    expect(messages).toContain(`${PATH}: refers to "event.announcement-to-the-shepherds", which does not exist`);
  });

  it('are found from a root that is not normalised', async () => {
    const root = await sampleWith({ [PATH]: text });
    expect((await loadScenes(`${root}/./`)).scenes.map((s) => s.path)).toEqual([PATH]);
  });

  it('check that the verses a scene names exist', async () => {
    const spec = parse(text) as any;
    const event = 'event.birth-of-jesus';
    Object.assign(spec, { id: 'nativity/birth', event, place: 'place.bethlehem-judah', verses: ['Luke 2:4-5'], positions: [], props: [] });
    spec.cast = [{ entity: 'person.jesus', depict: 'light', id: 'a', claims: ['place.bethlehem-judah#location'], at: [0, 0] }];
    spec.shots = [{ ...spec.shots[0], verses: ['Luke 2:4'], shows: ['a'] }];
    const good = await sampleWith({ 'scenes/nativity/birth.yaml': stringify(spec) });
    expect((await checkData(good)).problems).toEqual([]);
    expect((await runValidation(good, { cacheDerived: false })).content?.errors).toEqual([]);

    // The structural check cannot see this: it only compares chapter and verse numbers.
    const bible = { chapters: new Map([['Luk', [80, 52]]]), verses: new Set<string>(), strongs: new Map() } as unknown as BibleIndex;
    expect(missingVerses({ path: PATH, data: { ...spec, verses: ['Luke 2:60'], shots: [] } }, bible).map((p) => p.message)).toEqual([
      'Luke 2:60: verse 2:60 does not exist',
    ]);
  });
});

describe('the birth scene', () => {
  const path = 'scenes/nativity/birth.yaml';
  const after = async (edit: (spec: any) => void) => {
    const data = parse(await readFile(`${ROOT}/${path}`, 'utf8'));
    edit(data);
    return checkScene({ path, data }, entities).map((p) => p.message);
  };

  it('passes every check', async () => {
    expect(await after(() => {})).toEqual([]);
  });

  it('may use the verses and people of the events it runs on into, and no others', async () => {
    const errors = await after((s) => delete s.also);
    expect(errors).toContain('person.shepherds is not a participant in event.birth-of-jesus');
    expect(errors).toContain('Luke 2:15-16 is outside the passages of event.birth-of-jesus (Luke 2:6-7, Matthew 1:25, Matthew 2:1)');
    expect(await after((s) => (s.also = ['event.nope']))).toContain('refers to "event.nope", which does not exist');
  });

  it('needs an arrival cue when somebody walks in', async () => {
    const errors = await after((s) => s.shots.forEach((shot: any) => delete shot.cues.arrival));
    expect(errors).toEqual(['elder, younger, youth walk in, but no shot has an arrival cue']);
  });

  it('says that the shelter and the animals are our choice', async () => {
    const { staging } = parse(await readFile(`${ROOT}/${path}`, 'utf8')) as SceneSpec;
    expect(staging.choices.map((c) => c.id)).toEqual(expect.arrayContaining(['wooden-shelter', 'animals', 'house-over-the-cave']));
  });
});

describe('the scene of the wise men', () => {
  const path = 'scenes/nativity/magi.yaml';
  const after = async (edit: (spec: any) => void) => {
    const data = parse(await readFile(`${ROOT}/${path}`, 'utf8'));
    edit(data);
    return checkScene({ path, data }, entities).map((p) => p.message);
  };
  const magi = (spec: any) => spec.cast.find((c: any) => c.entity === 'person.magi').members;

  it('passes every check', async () => {
    expect(await after(() => {})).toEqual([]);
  });

  it('shows only the people whom Matthew names in the house', async () => {
    const errors = await after((s) => (s.cast[0].entity = 'person.joseph'));
    expect(errors).toEqual(['person.joseph is not a participant in event.visit-of-the-magi']);
  });

  it('has the three gifts, one in the hands of each', async () => {
    const spec = parse(await readFile(`${ROOT}/${path}`, 'utf8'));
    expect(magi(spec).map((m: any) => m.gift)).toEqual(['gold', 'frankincense', 'myrrh']);
    expect(await after((s) => delete magi(s)[0].gift)).not.toEqual([]);
    expect(await after((s) => (s.cast[0].members[0].gift = 'gold'))).not.toEqual([]);
  });

  it('says that their number, the house and the hour are our choice', async () => {
    const { staging, positions } = parse(await readFile(`${ROOT}/${path}`, 'utf8')) as SceneSpec;
    expect(staging.choices.map((c) => c.id)).toEqual(expect.arrayContaining(['three-men', 'same-house', 'some-months-later', 'night']));
    expect(positions).toContainEqual(expect.objectContaining({ claim: 'person.magi#number', position: 'alternative 1' }));
  });
});

describe('the scene of Jesus among the teachers', () => {
  const path = 'scenes/childhood/teachers.yaml';
  const after = async (edit: (spec: any) => void) => {
    const data = parse(await readFile(`${ROOT}/${path}`, 'utf8'));
    edit(data);
    return checkScene({ path, data }, entities).map((p) => p.message);
  };

  it('passes every check', async () => {
    expect(await after(() => {})).toEqual([]);
  });

  it('needs the cue with which he asks, and the one that brings his parents', async () => {
    const without = (cue: string) => after((s) => s.shots.forEach((shot: any) => delete shot.cues[cue]));
    expect(await without('asking')).toEqual(['jesus ask questions, but no shot has an asking cue']);
    expect(await without('joining')).toEqual(['mary, joseph join later, but no shot has a joining cue']);
  });

  it('needs somebody who finds him', async () => {
    const errors = await after((s) => s.cast.flatMap((c: any) => c.members).forEach((m: any) => m.pose === 'finding' && (m.pose = 'following')));
    expect(errors).toEqual([expect.stringContaining('so someone must be asking and someone finding')]);
  });

  it('says that the number of teachers, the place and the clothes are our choice', async () => {
    const { staging } = parse(await readFile(`${ROOT}/${path}`, 'utf8')) as SceneSpec;
    expect(staging.viewpoint.basis).toBe('staging-choice');
    expect(staging.choices.map((c) => c.id)).toEqual(expect.arrayContaining(['three-teachers', 'low-benches', 'listeners', 'how-he-looks', 'teachers-clothes']));
  });
});

describe('the scene of Gabriel and Mary', () => {
  const path = 'scenes/nativity/annunciation.yaml';
  const after = async (edit: (spec: any) => void) => {
    const data = parse(await readFile(`${ROOT}/${path}`, 'utf8'));
    edit(data);
    return checkScene({ path, data }, entities).map((p) => p.message);
  };

  it('passes every check', async () => {
    expect(await after(() => {})).toEqual([]);
  });

  it('needs the cues with which he comes in and speaks', async () => {
    const without = (cue: string) => after((s) => s.shots.forEach((shot: any) => delete shot.cues[cue]));
    expect(await without('arrival')).toEqual(['gabriel walk in, but no shot has an arrival cue']);
    expect(await without('telling')).toEqual(['gabriel bring a message, but no shot has a telling cue']);
  });

  it('needs somebody who hears him', async () => {
    const errors = await after((s) => (s.cast[0].members[0].pose = 'seated'));
    expect(errors).toEqual(['gabriel is telling, so someone must be telling, and someone hearing or burning-incense']);
  });

  it('says that his looks, the light and the place are our choice, and does not show the Holy Spirit', async () => {
    const { staging, cast } = parse(await readFile(`${ROOT}/${path}`, 'utf8')) as SceneSpec;
    expect(staging.viewpoint.basis).toBe('staging-choice');
    expect(staging.choices.map((c) => c.id)).toEqual(expect.arrayContaining(['courtyard', 'how-gabriel-looks', 'no-wings', 'soft-light', 'wool']));
    expect(cast.map((c) => c.entity)).toEqual(['person.mary', 'person.gabriel']);
  });
});

describe('the scene of Gabriel and Zechariah', () => {
  const path = 'scenes/nativity/incense.yaml';
  const after = async (edit: (spec: any) => void) => {
    const data = parse(await readFile(`${ROOT}/${path}`, 'utf8'));
    edit(data);
    return checkScene({ path, data }, entities).map((p) => p.message);
  };

  it('passes every check', async () => {
    expect(await after(() => {})).toEqual([]);
  });

  it('needs the cues with which he burns incense and loses his voice', async () => {
    const errors = await after((s) => s.shots.forEach((shot: any) => { delete shot.cues.giving; delete shot.cues.silenced; }));
    expect(errors).toEqual(['zechariah put incense on the coals, but no shot has a giving cue', 'zechariah lose their voice, but no shot has a silenced cue']);
  });

  it('needs the angel', async () => {
    const errors = await after((s) => (s.cast[1].members[0].pose = 'standing'));
    expect(errors).toContain('zechariah is burning-incense, so someone must be telling, and someone hearing or burning-incense');
  });

  it('says which John is meant, what we chose, and what it leaves out', async () => {
    const { summary, staging } = parse(await readFile(`${ROOT}/${path}`, 'utf8')) as SceneSpec;
    expect(summary).toContain('John the Baptist');
    expect(staging.choices.map((c) => c.id)).toEqual(expect.arrayContaining(['right-side', 'no-wings', 'soft-light', 'how-he-appears', 'lampstand', 'priests-clothes', 'people-outside', 'moments-left-out']));
  });
});

describe('the scene of Mary and Elizabeth', () => {
  const path = 'scenes/nativity/visitation.yaml';
  const after = async (edit: (spec: any) => void) => {
    const data = parse(await readFile(`${ROOT}/${path}`, 'utf8'));
    edit(data);
    return checkScene({ path, data }, entities).map((p) => p.message);
  };

  it('passes every check', async () => {
    expect(await after(() => {})).toEqual([]);
  });

  it('needs the cue with which they take hands', async () => {
    const errors = await after((s) => s.shots.forEach((shot: any) => delete shot.cues.giving));
    expect(errors).toEqual(['mary, elizabeth take each other by the hand, but no shot has a giving cue']);
  });

  it('needs somebody who welcomes her', async () => {
    const errors = await after((s) => (s.cast[1].members[0].pose = 'standing'));
    expect(errors).toEqual(['mary is visiting, so someone must be visiting and someone welcoming']);
  });

  it('says that the town, the house and their looks are our choice, and does not show the Holy Spirit', async () => {
    const { staging, cast } = parse(await readFile(`${ROOT}/${path}`, 'utf8')) as SceneSpec;
    expect(staging.viewpoint.basis).toBe('staging-choice');
    expect(staging.viewpoint.reason).toContain('Nobody knows');
    expect(staging.choices.map((c) => c.id)).toEqual(expect.arrayContaining(['the-house', 'how-elizabeth-looks', 'hands', 'mary-alone', 'holy-spirit-not-shown']));
    expect(cast.map((c) => c.entity)).toEqual(['person.mary', 'person.elizabeth']);
  });
});

describe('the scene of the naming of John', () => {
  const path = 'scenes/nativity/naming.yaml';
  const after = async (edit: (spec: any) => void) => {
    const data = parse(await readFile(`${ROOT}/${path}`, 'utf8'));
    edit(data);
    return checkScene({ path, data }, entities).map((p) => p.message);
  };

  it('passes every check', async () => {
    expect(await after(() => {})).toEqual([]);
  });

  it('says which John this is, in its name and in its summary', async () => {
    const { name, summary } = parse(await readFile(`${ROOT}/${path}`, 'utf8')) as SceneSpec;
    expect(name).toContain('John the Baptist');
    expect(summary).toContain('John the Baptist');
  });

  it('needs the cues with which the tablet is brought and written on', async () => {
    const errors = await after((s) => s.shots.forEach((shot: any) => { delete shot.cues.giving; delete shot.cues.writing; }));
    expect(errors).toEqual(['kinswoman bring the tablet, but no shot has a giving cue', 'zechariah write, but no shot has a writing cue']);
  });

  it('needs somebody who brings the tablet to the one who writes', async () => {
    const errors = await after((s) => (s.cast[3].members = s.cast[3].members.filter((m: any) => m.pose !== 'bringing-tablet')));
    expect(errors[0]).toContain('so someone must be cradling, cradled, writing and bringing-tablet');
  });

  it('says what we chose, and that the circumcision is not shown', async () => {
    const { staging } = parse(await readFile(`${ROOT}/${path}`, 'utf8')) as SceneSpec;
    expect(staging.viewpoint.basis).toBe('staging-choice');
    expect(staging.choices.map((c) => c.id)).toEqual(expect.arrayContaining(['who-came', 'circumcision-not-shown', 'signs', 'tablet', 'who-brings-it', 'hebrew-letters', 'words-not-heard']));
  });
});

describe('the scene of Simeon and Anna', () => {
  const path = 'scenes/nativity/presentation.yaml';
  const after = async (edit: (spec: any) => void) => {
    const data = parse(await readFile(`${ROOT}/${path}`, 'utf8'));
    edit(data);
    return checkScene({ path, data }, entities).map((p) => p.message);
  };
  const member = (spec: any, id: string) => spec.cast.flatMap((c: any) => c.members).find((m: any) => m.id === id);
  const without = (cue: string) => after((s) => s.shots.forEach((shot: any) => delete shot.cues[cue]));

  it('passes every check', async () => {
    expect(await after(() => {})).toEqual([]);
  });

  it('needs the cues that move the child, and that bring Anna', async () => {
    expect(await without('giving')).toEqual(['simeon take the child, but no shot has a giving cue']);
    expect(await without('joining')).toEqual(['anna join later, but no shot has a joining cue']);
    expect(await without('arrival')).toEqual(['mary, joseph, simeon walk in, but no shot has an arrival cue']);
  });

  it('never leaves the child without arms', async () => {
    expect(await after((s) => (member(s, 'simeon').pose = 'standing'))).toContain(
      'mary is carrying-child, joseph is carrying-birds, jesus is in-arms, anna is giving-thanks, so someone must be carrying-child and someone taking-child',
    );
  });

  it('needs both people of the hand-over for every pose that is built around it', async () => {
    for (const pose of ['giving-thanks', 'carrying-birds', 'carrying-child', 'taking-child', 'in-arms']) {
      const errors = await after((s) => {
        for (const c of s.cast) for (const m of c.members) m.pose = m.id === 'anna' ? pose : 'standing';
      });
      expect(errors).toContain(`anna is ${pose}, so someone must be carrying-child and someone taking-child`);
    }
  });

  it('needs to know where somebody who joins later waits', async () => {
    expect(await after((s) => delete member(s, 'anna').from)).not.toEqual([]);
  });

  it('says that the court, the hour, the birds and their ages are our choice', async () => {
    const { staging } = parse(await readFile(`${ROOT}/${path}`, 'utf8')) as SceneSpec;
    expect(staging.viewpoint.basis).toBe('staging-choice');
    expect(staging.choices.map((c) => c.id)).toEqual(expect.arrayContaining(['morning', 'people-in-the-courts', 'some-who-wait', 'finished-temple', 'simeons-age', 'annas-age', 'two-doves']));
  });
});
