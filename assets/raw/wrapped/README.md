# Bakgrunder till HEMMET 2026 Wrapped

Lägg en bild per kort här, med kortets namn: `questmaskinen.png`, `pvp.jpg` och så vidare.
`scripts/wrapped.py` skalar dem till `hemmet/ach/wrapped/<kort>.webp` vid nästa bygge.
Ett kort utan egen bild använder spelets bilder eller rörligt ljus, så det går att lägga till en bild i taget.

Stående format, 1080 × 1920 (9:16). `forstafemman` är undantaget: den visas som en liggande bild överst i kortet.

## Grundprompt till Gemini

Klistra in den först och lägg sedan till motivet från listan nedan.

> Painted fantasy illustration in the style of classic World of Warcraft (2004–2006 era): hand-painted textures,
> warm saturated colours, slightly exaggerated chunky shapes, soft painterly lighting, like a loading screen.
> Vertical 9:16 composition, 1080×1920. The main subject sits in the upper half. The lower 40 % of the image is calm
> and dark (shadow, night sky, ground or mist) so white text can be placed on top. No text, no letters, no logos,
> no UI, no watermarks, no recognisable characters. Mood: a warm, dark place to come home to – campfire light and gold.

## Motiv per kort

### Guildens år

| Kort (filnamn) | Motiv |
|---|---|
| `intro` | A cosy village at dusk in a lush forest, warm lantern light in the windows, a dirt road leading in, fireflies |
| `dorren` | A heavy wooden inn door with iron hinges swinging open at dawn, golden light spilling out onto cobblestones |
| `forstakvallen` | Hundreds of tiny adventurers gathered around a huge bonfire in a forest clearing at night, sparks rising |
| `levels` | A winding mountain path seen from above, lit by sunrise, little glowing markers along the road climbing upward |
| `sextio` | A lone heroic figure on a cliff edge at golden hour, back turned, overlooking a vast fantasy continent |
| `inloggade` | A crowded medieval city gate at evening, many small silhouettes streaming in, torches and banners |
| `massmordarna` | A battlefield after the fight at dusk, crows, broken spears and smoke, dramatic orange sky (no gore) |
| `doden` | A ghostly angel-like spirit healer with glowing wings in a misty graveyard at night, pale blue light |
| `vackta` | A beam of holy golden light falling on a fallen adventurer in a dark forest, a robed healer kneeling beside |
| `questmaskinen` | A quest board in a village square covered in parchment notes, a large glowing golden exclamation-mark-shaped lantern above it, warm evening light |
| `kramgo` | Two chunky fantasy adventurers (a dwarf and a gnome) hugging in front of a campfire, warm and funny |
| `humoret` | A rowdy tavern interior, tankards raised, someone dancing on a table, warm candlelight |
| `fiske` | A wooden fishing pier on a calm lake at sunset, a fishing rod with a bobber, a basket overflowing with fish |
| `hemlangtan` | A glowing blue hearthstone resting in an open palm, swirling magic, a warm inn faintly visible in the background |
| `flyget` | A gryphon flying over clouds and mountain peaks at sunset, seen from behind, a tiny rider on its back |
| `maten` | A rustic feast table: bread, roast meat, cheese wheels, and many more water bottles and mana drinks than food |
| `pvp` | Two armies clashing in a snowy mountain valley under a stormy sky, banners and siege towers, epic and chaotic |
| `stormpike` | A snowy dwarven fortress gate in the mountains, blue banners, a tired dwarf guard leaning on his axe |
| `onyxia` | A huge black dragon sleeping in a lava-lit cave, a raid of tiny adventurers sneaking in at the bottom |
| `hyjal` | A colossal world tree on a mountain at night under a green and purple sky, a battle at its roots |
| `barrow` | A dark crypt entrance under ancient roots, fog, faint torchlight, ten empty spaces waiting |
| `skatter` | An open treasure chest glowing purple, epic weapons and armour spilling out, coins on a stone floor |
| `yrken` | A crafting quarter: anvil with sparks, alchemy bottles, herbs drying, bandages rolled on a table |
| `outro` | Fireworks over a fantasy city at night, people silhouetted on a hill watching, snow falling, New Year mood |

### Ditt år

De här korten lånar guildens bilder tills de får egna:

| Kort | Lånar |
|---|---|
| `du-doden` | `doden` |
| `du-vackt` | `vackta` |
| `du-humor` | `humoret` |
| `du-mat` | `maten` |
| `du-skatter` | `skatter` |

De här har egna bilder:

| Kort | Motiv | Täcks av |
|---|---|---|
| `du-intro` | An empty stone threshold in front of a large open wooden guild-hall door at night, golden light, lanterns on both sides, empty softly lit centre | karaktären i mitten |
| `du-inflyttad` | A cosy small cottage with glowing windows, a welcome wreath on the door, moving crates and a bedroll by the porch, in the top third | kalendern, nedre 60 % |
| `du-vag` | A long winding mountain path seen from below, zig-zagging up to a glowing summit at the very top, lanterns, sunset | linjediagrammet i mitten |
| `du-storsta-dag` | A lone adventurer engulfed in a column of golden level-up light, arms raised, night forest | siffran i mitten |
| `du-siffror` | An adventurer's desk by candlelight: journal with tally marks, quill, coins, hearthstone, fishing bobber, rabbit figurine, map, in the top third | rutorna, nedre 55 % |
| `du-boss` | A huge silhouetted boss creature on a throne in a torch-lit dungeon hall, a lone adventurer seen from behind | texten nertill |
| `du-titel` | An empty grand hall with a golden banner unfurling, sunlight through tall windows, petals in the air | titeln i mitten |
| `du-raid` | A raid group of forty tiny adventurers charging up a massive stone stair toward a glowing portal | texten nertill |
