# Ug - Caveman Island

You're a caveman (a new random name every run) stranded on a randomly generated island.
Gather, craft, eat, fight off raptors, and build a **Wooden Raft** to escape.

## Island after island

The raft takes the whole tribe on to the **next island**, and each one is harder than the last.
You keep your cavemen, everything you carry, your wounds and your hunger, and health is topped up to at
least 60 on the voyage. A tribemate who was down when the raft left is fished out with nothing.
**Difficulty:** choosing Play (or Host net game) asks first: **Normal**, or **Kids (easy)**, where tiredness,
hunger and thirst build up ten times slower. The choice lasts the whole run and is remembered for next time.

Dying (the whole tribe) starts a new game back on Island 1 with new cavemen. The HUD shows `Island N  Day D`.

| per island past the first | |
|---|---|
| animals | +25% more |
| beast health and damage | +12% |
| predators | bolder (+1 aggression every 2 islands, up to +3) |
| things lying on the ground | -8% (never below half) |
| hunger | +6% faster |
| weather | clear days rarer, cold/heat/smoke drain +20%, denser rain/snow/ash and a darker sky |

Island sizes vary: each one rolls a size from about 70% to 100% of the map, and later islands tend to be bigger.

## Installing

**Windows, the easy way (no Python needed):** download **`Ug-windows-<version>.zip`**, unzip it anywhere
(your Documents or Desktop, not inside Program Files), open the `Ug` folder and double-click **`Ug.exe`**.
The first time, Windows may say "Windows protected your PC" because the game isn't signed by a big company:
click **More info**, then **Run anyway**. To make a desktop shortcut, right-click `Ug.exe` > **Show more
options** > **Send to** > **Desktop (create shortcut)**. Updating works from the title screen as usual (see
Updating below). If the game ever crashes, the error is saved in `ug_crash.txt` in the same folder.
To build that zip yourself: `python tools/make_windows_exe.py` (it lands in `dist/`; the first run sets up a
build environment with PyInstaller in `build/`, using Python 3.13 if it's installed).

**Windows, from the source:**
1. Install Python 3.9 or newer from [python.org](https://www.python.org/downloads/windows/), ticking
   **"Add python.exe to PATH"** in the installer. (A version or two behind the newest is safest: pygame-ce
   sometimes takes a while to support a brand-new Python.)
2. Get the game: on GitHub click **Code > Download ZIP** and unzip it, or `git clone` it.
3. Double-click **`install_windows.bat`** in the game folder. It makes a private Python environment (`.venv`)
   with pygame-ce and numpy, and puts **Ug** shortcuts on the Desktop and in the Start menu. Run it again
   any time; it's safe to repeat.
4. Play from the shortcut, or double-click `run_game.bat` (it shows a console window, handy if something goes
   wrong).

**Any computer with Python:** `pip install -r requirements.txt`, then `python -m game.main`.

**Raspberry Pi 4 / Linux:** build the package on your PC with `python tools/make_pi_dist.py` (it lands in
`dist/`), copy it over, then: `tar xzf Ug-pi-*.tar.gz && cd Ug && ./install_pi.sh` once (installs the libraries,
a private Python environment, and a Games menu entry), and `./run_game.sh` to play. On a Pi the game starts on
the **Low** performance preset.

**Controls and performance:** both are on the title screen and in the pause menu. **Controls** rebinds every
action, with separate Keyboard & Mouse and Gamepad pages. **Performance** sets the frame rate (60 / 30), how
often far-away animals think (or **Asleep**: not at all until you come near), whether nearby animals think all at
once or **Take turns** (one each frame, the rest carry on as they were), light or full effects, the world's render resolution (100%, 75%, half or quarter:
sprites shrink to match, the HUD and name tags stay sharp), who puts the picture together (**Screen drawing**: the
processor, or the graphics chip, which is much lighter on a Pi) and an FPS counter, with High, Low (Pi) and Lowest
presets. On a Pi 4, start with **Lowest** and work up.

**Updating:** choose **Update game** on the title screen. It asks GitHub whether there's a newer version and,
if you say so, installs it and restarts the game. If your game folder is a git clone it uses git (and won't
touch files you've changed: commit or stash them first). Otherwise it downloads the newest zip and unpacks it
over the folder, noting the version in `.ug_version`. Your `settings.json` is always kept. The Windows `Ug.exe`
version updates the same way (the game's files sit beside the .exe); only if a future version needs a new
Python library would you need a fresh `Ug-windows` zip.

## Animals
29 species - dinosaurs, paleolithic beasts and a few odd island creatures - live on the island, each with its own model, stats and
habits. All of their numbers come from **`data/animals.csv`** (edit it to rebalance).
* **Carnivores** hunt, much more at night; the 9-10 aggression ones (Utahraptor, T. rex) track you from far
  away. By day the night hunters doze and only snap if you walk right up to them.
* **Herbivores** keep to themselves. Hit one and it may fight back - the bigger it is, the likelier. Mammoth
  and Triceratops herds all turn on you, and adults defend their calves. Rhinos, boars, Pachys and cave
  bears are territorial and charge if you get close.
* **The food chain:** hungry carnivores hunt smaller animals - herbivores and smaller predators alike (a T. rex
  takes raptors, a sabre-tooth takes hyenas and wolves). Packs (raptors, dire wolves, hyenas, compies) take on
  something a size bigger, calves are easy targets, and armoured animals are safe from all but the biggest.
  The T. rex even goes after the giants. Big predators (T. rex, Spinosaurus, Utahraptor, sabre-tooth, cave bear,
  Megalania) chase whatever is nearest: if another animal is closer to it than you are, it goes for that instead
  (unless you've just hurt it) - lead one into a herd to get away.
  Prey bolts with its herd, or turns and fights if it's brave. When a predator attacks a mammoth, triceratops or
  stegosaurus, its herd and any of its kind nearby gang up on the predator.
  After a kill the predator eats for a while, then leaves the hide, bones and some meat for you to scavenge;
  a herbivore that kills an attacker leaves the whole carcass. Nearby players hear about it. A hunting
  predator ignores you unless you get close or attack it.
* **Provoking them at your campfire:** hit a beast that's prowling at the edge of the light and it either bolts
  off into the dark (and leaves your camp alone for a while), or - if it's furious enough - charges into the
  firelight after you for a few seconds before the fear wins. The T. rex and Spinosaurus snap after 1 hit;
  raptors, the sabre-tooth and cave bear after 2; wolves, hyenas and compies after 3 (big or very aggressive
  beasts need one fewer). Every hit adds to their rage, which cools off over time. Pack hunters (raptors,
  wolves, hyenas, compies) count their packmates: a lone one needs an extra hit before it dares come in and
  bolts more easily, a pack of 3 needs one hit fewer and a pack of 4+ two fewer - and the pack charges in or
  runs off together. Ignore a prowler long enough (about 25-45 s, much sooner for a big pack) and it loses
  patience and rushes in on its own.
* **Fire:** `repelled` animals won't approach a torch or campfire, `wary` ones circle a torch and avoid
  campfires, the T. rex and Spinosaurus only fear campfires, armoured and cold-blooded beasts fear nothing.
* **Specials:** Dilophosaurus spits venom (slows you), Smilodon pounces (stuns), Megalania's bite is
  venomous, Pteranodons dive from the sky and steal food, Parasaurolophus honks bring predators, Ankylosaurus
  and Glyptodon armour halves damage except from spears / thrown / heavy weapons, beavers fell trees, the
  T. rex roars and shakes the ground, Compsognathus swarms scatter when one dies, only elk stags fight.
* **Tail fighters:** a Stegosaurus or Ankylosaurus doesn't come at you head first - it swings round to put its
  back to you, then sweeps its tail across behind it (spikes, or a club that stuns you as well as sending you
  flying). The turn is your warning: get out of the swing, or come at it from the front. Tamed ones and the
  ones you ride fight with their tails too, hitting anything round them.
* **Packs fan out:** a group attacking the same thing spreads round it instead of piling onto one spot -
  pteranodons and bats circle with room for their wings, raptors and wolves surround you.
* Kills drop meat and parts (Horn, Tusk, Bone Plate, Thick Scale, Giant Tooth, hides, feathers...) for
  bone/horn/tusk weapons, scale and bone-plate armour, and a Feather Hat (animals notice you later).

## Biomes and weather
Every island mixes several kinds of land, picked by how wet and how cool each part is:
* **Grassland** - open plains of tall grass (dry grass burns fast: a thrown torch sets whole fields alight).
* **Forest** - broadleaf trees and bushes, vines, sticks and berries.
* **Jungle** - the wettest lowlands: palms, banana trees and other trees, thick undergrowth, lots of vines, big leaves and fruit.
* **Evergreen forest** - pines on the cool high ground: big logs, tree resin, sticks; wolves, bears, elk and boar.
* **Rock quarry** - boulders and stone on the peaks, with **caves** hollowed into it (see Island extras).
* **Beach** - palms, coconut palms, shells and hermit crabs.

and rolls some of these: **desert** (with palm-
ringed **oases**), a **volcano** (basalt slopes, a smoking crater of deadly lava), **tar pits** (sticky pools
that slow you to a crawl; animals won't go in) and an **elephant graveyard** (mammoth skulls, ribcages and
bone piles to harvest for Big Bones and Tusks).

Each biome rolls its own weather from its own odds (`game/weather.py`): Clear, Hot, Rainy, Cold, Snowy, Smoky.
The panel under the minimap shows what you're in and what it's costing you.
* **Rain** soaks you (a Lean-To keeps you dry); being **wet**, **cold** or in **snow** drains stamina and burns
  food. Fur clothing keeps cold out (Hide Wrap 25%, Hide Shirt 45%, Hide Armor 50%, **Fur Cloak** 70%), a torch
  helps a little, and standing within 5 m of a **campfire** cancels the cold and dries you.
* **Heat** (and the volcano) drains stamina too - a **Leaf Hat** halves it, water or an oasis cools you.
* **Smoke** saps stamina. Rain makes torches burn faster.
* **Storms:** when it rains, **lightning** strikes now and then - usually a tall tree, which may catch fire. Don't
  stand next to it. Rain that keeps on **floods** the lowlands: beaches and low ground go under shallow water that
  slows you down and soaks you, until it drains away after the rain stops.
* **Seasons:** on ordinary islands (not Winter Wonderland or Volcano Isle), **winter** comes on days 6-8 (and again
  every 9 days). The evening before, the air turns bitter as a warning. In winter snow covers the island, the
  berry bushes go bare, it's snowy and cold everywhere, and Woolly Mammoths migrate in with the Sabre-tooths
  behind them. Then spring melts it all away.

## Night, torches and campfires
Nights are dark: without a light you only see what the moon shows. At dusk more raptors come out, they
spot you from twice as far and bite more often.
* A **Torch** lights itself at dusk and burns for about 2.5 minutes of darkness (the bar under hunger).
  It's snuffed at dawn and keeps its remaining time; when it burns out the next one lights. Raptors are
  wary of torchlight: they circle just out of reach and only dart in now and then.
* Raptors won't come near a **Campfire** - camp by one and they prowl at the edge of the light.

## Throwing
**Whatever weapon you're holding is what you throw** (empty-handed, you throw a rock from your bag; a bow
shoots its arrows instead). How far it flies depends on what it is:

| Weapon | Range |
|---|---|
| Spears | 10 m (17 m with an Atlatl) |
| Rocks | 9 m (15 m with a Sling) |
| Knives | 8 m |
| Axes, picks, hammers | 7 m |
| Clubs and maces | 5 m |

A thrown item leaves your bag, flies in an arc (snapping onto a beast roughly in front of you) and becomes a
pickup where it lands: on a beast, a tree, a boulder or the ground. Go and get it back! A **spear that hits a
boulder breaks into a Long Stick**. Anything that lands in deep water is lost.
Carry a **Sling** (rocks) or an **Atlatl** (spears) to throw further, harder and faster.

## Stamina
**Running is automatic**: with the keyboard you run whenever you move and have the breath for it. With a
controller **your pace follows the stick**: pushed up to half way you walk (slower the less you push), 90% or
more is a full run, and in between you jog (costing part of the running stamina). You slow to a walk when stamina
drops below 15, and pick the pace back up once it's over 40, or nearly full if hunger has shrunk the tank (walking recovers it slowly, standing still much
faster). Running, attacking, throwing and especially chopping trees or breaking boulders use stamina - and every bit of effort makes you hungrier. Stand still to get your breath back; sleeping fills
it up. Below 30 stamina you slow down (to 60% when empty), swings get slower, and if you run it dry you
can't run again until it recovers. Hunger shrinks the stamina bar (the shaded end) and slows recovery.

## Tools, traps and tricks
* **Tools must be in hand:** chopping needs the Stone Axe held, breaking boulders the Stone Pick or Stone Hammer.
  The game never switches what you're holding for you (pickups and crafting only fill empty hands).
* **Bare hands hurt:** punching trees, rocks or walls with nothing in hand costs a little health.
* **Boomerang** (a Strong Stick): throw it (R / B) and it curves out ~11 m and comes back, hitting every
  animal along the way. Walk into it to catch it; if it hits a tree or rock it drops.
* **Toss food** (G) throws your selected consumable: tossed **meat** draws hungry or hostile
  predators off you - they stop to eat it and are lazy for a while afterwards - and **fruit / berries** draw in
  timid herbivores. Beasts you've just been hitting ignore it.
* **Grass Hut** (10 Dry Grass, 6 Strong Sticks, 4 Vines): a round thatched hut you can walk into. Sleep in it at
  night (heals 50, a Lean-To heals 30); standing in it keeps rain and snow off and halves the cold.
* **Grass Skirt** (8 Dry Grass, 2 Vines): breezy clothing that keeps off 30% of the heat (the Leaf Hat: 50%).
* **Wall** (3 Big Logs): a solid palisade section nobody can walk through. Break it with an axe or the
  **Stone Hammer** (Hard Rock + Short Stick + Vine); large beasts stuck behind one will batter it down.
* **Pointy Stick** (the sharp stick): held and used like a spear - long reach, throwable - but much weaker.
  Whittle one from a Long Stick while you carry any knife (the knife isn't used up). Recipes can ask for a
  tool like that with `@knife` in `data/recipes.csv`.
* **Spike Pit** (9 Pointy Sticks): animals don't see it. Big beasts get spiked every time they cross (and
  slowly wreck it); tiny, small and medium ones fall in, stick fast and die. You can cross your own pits slowly.
* **Spike Wall** (3 Pointy Sticks): a low barricade of stakes, placed like a wall with the points facing away
  from you. It blocks beasts and jabs anything that bumps into it (10 damage; big beasts that batter it take
  more, the harder they hit). It's much more fragile than a wall (24 vs 60) and every jab wears it down; it
  breaks back into a Pointy Stick. Walking into it yourself hurts a little (standing next to it doesn't).

## Bone upgrades
Lash bone onto a regular tool or weapon to upgrade it (the old one is used up):

| Upgrade | From | Better how |
|---|---|---|
| Bone Axe / Bone Pick / Bone Hammer | Stone tool + Big Bone + Vine | harder hitting; each swing does 1.5x the work |
| Studded Club | Club + 3 Small Bones + Vine | 19 damage (Club 14) |
| Bone-Tipped Spear | Wooden Spear + Sharp Bone + Vine | 22 damage, throws for 26 |
| Serrated Knife | Stone Knife + 2 Sharp Bones + Vine | 16 damage |
| Bone Bow | Bow + Big Bone + 2 Vines | arrows hit 35% harder |
| Bone Boomerang | Boomerang + Big Bone | throws for 21 (14) |

## Tar
* **Tar** is scooped up at the tar pits, or boiled down from 2 Tree Resin by a fire (the **Tar** crafting tab).
* **Tarred weapons** (Tar tab): every club and mace, spear and knife has a tarred variety, made from the weapon
  + 1 Tar. Same damage, but whatever it hits is stuck and slowed for 5 seconds (thrown tarred spears: 6 s).
  The Tar Spear is the tarred Wooden Spear, and **Tar Arrows** (2 Arrows + Tar, makes 2) do the same from a Bow.
* The weapon cycle shows your best plain *and* best tarred weapon of each kind, so you can switch between them.

## Knives and spears
* Knives have their own **stab** animation: the blade is drawn back by the hip, then thrust straight out in a lunge.
* **Knives and spears break on rock.** Hacking at a boulder, basalt or an ore rock with one snaps it. About half of
  what it was made from drops (an upgraded weapon falls apart into its base weapon's pieces too), and you switch
  to your next-best one of that kind. Use a pick or a hammer on rock.

## Copper and iron
* **Ore rocks** (rocks with glinting copper or rusty iron lumps) are found in volcanic regions: the ash slopes
  of islands with a volcano, and all over Volcano Isle. Islands without a volcano have none.
* **Copper Ore:** any pick breaks it (4 units of work). **Iron Ore** is too hard for stone or bone: it needs a
  **Copper Pick** or better (5 units). Each break drops 2-3 ore.
* **Smelter:** metal is worked at a smelter, a rock chimney stack with a hollow-log flue, **built onto a
  campfire**. Make a **Hollow Log** (a Big Log hollowed out with any knife), then build the Smelter (Hollow Log,
  6 Hard Rocks, 4 Flat Rocks) facing or standing by a campfire: the chimney goes up over the fire. A smelter is
  still a fire: it cooks meat, keeps you warm, lights the night, keeps beasts off and smokes from the top.
* **Metalwork** (its own crafting tab): Copper and Iron Knife, Axe, Pick, Hammer, Spear, Mace and Arrows (x4).
  Every metal recipe must be **crafted at a smelter** (within 4 m; the recipe shows "at a smelter").
* Better tools work faster: each swing does stone 1, bone 1.5, copper 2, iron 3 units of work (a tree takes 3,
  so an iron axe fells one in a single swing), and hammers knock walls down faster too. Iron gear is the
  strongest in the game (Iron Mace 44, Iron Spear 38 / thrown 42, Iron Arrow 32).
* **Campfires show on the minimap** as little flickering flames.

## Survival extras
* **Thirst:** a second bar beside Hunger. It drains faster in the heat and kills slowly at zero. Press Space
  at a **spring** (little stone pools scattered over every island, one near where you land), a lake or an oasis
  pool to drink (not the sea). Rain tops you up a little; fruit is juicy (+10),
  coconuts very (+30); each piece of meat you eat makes you a little thirstier (-5).
  A **Water Skin** (Small Hide + Vine) fills when you drink and is drunk later like food (F / X).
* **Food spoils:** Raw Meat in the bag rots one piece every ~2 minutes (Cooked Meat ~5; faster in the heat),
  and raw meat lying on the ground rots too. **Rotten Meat** makes you sick, but predators love it as a lure.
  A **Drying Rack** (4 Long Sticks, 3 Vines, 3 Hard Rocks) smokes up to 6 Raw Meat in 45 s:
  **Smoked Meat** never spoils and mends wounds.
* **Gate** (2 Big Logs, 2 Strong Sticks, 3 Vines): a wall section that cavemen and tame wolves walk through and
  animals can't. Big beasts can still batter it down.
* **Heavy logs:** every Big Log you carry slows you (down to 55%). Let a tribemate keep watch.
* **Great boulders** (3-5 per island) hide a cache. Two cavemen pressing Space on one within 1.5 s heave it aside;
  alone, it takes 10 blows with a pick or hammer.

## Hunting extras
* **Meat Bait:** whenever you carry meat, the weapon cycle includes Meat Bait (a hunk of meat on a bone). Throw
  (R / B) lobs one piece of meat to land just in front of the nearest beast you're facing: predators stop to
  eat it and are lazy for a while after. It throws Rotten Meat first, then Raw, Cooked and Smoked. It's the
  easy way to tame a wolf.
* **Tame a wolf:** toss meat to a dire wolf. Every meal it eats from your hand builds trust (cooked or smoked
  counts double), and at 3 it joins you. It follows you, fights anything that threatens the tribe, growls when
  a predator is near at night, and sails with you to the next island.
* **Bow** (2 Bendy Sticks, Vine): hold it and press throw (R / B) to shoot. **Arrows** (2 Short Sticks +
  Sharp Rock = 3) reach 20 m and are often found again; **Fire Arrows** (2 Arrows, Resin, Dry Grass) set the
  target area alight. Space at an animal also shoots, but if you carry a **knife**, Space
  up close stabs with your best knife instead. Space at trees, bushes and rocks is a free-hand swipe that gathers
  as normal, and never wastes an arrow.
* **Weapon cycling** (1 / 2, D-pad up / down) shows bare hands plus only the **best one you own of each kind**:
  club, spear, knife, axe, pick, hammer, bow, boomerang, bola, rock (and Meat Bait while you have meat).
  No scrolling past three lesser knives.
  Special varieties keep their own entry: a **Tar Spear** shows alongside your best normal spear, and the bow
  appears twice when you carry both kinds of arrow - **Bow - Arrows** and **Bow - Fire Arrows** - so you choose
  which it shoots (if the chosen kind runs out it uses the other).
* **Bola** (3 Hard Rocks, 3 Vines): a throwing weapon that tangles legs. Small and medium animals barely move
  for 4-6 s; big ones shrug it off sooner.
* **Tar Spear** (Wooden Spear + 2 Tar): whatever it hits (stabbed or thrown) is stuck at half speed for a while.
  Scoop **Tar** with Space at the tar pits.
* **Flaming torch:** a Torch goes in the weapon slot (4 damage as a club). Throw it (R / B) and it flies
  burning - the lit one in your hand at night, otherwise a fresh one. It scares every beast
  nearby into running and sets dry things alight. **Fire spreads** through grass, bushes, trees, huts and walls,
  much faster in hot, dry places and hardly at all in rain or snow. It burns anything standing in it, you included.
  Animals keep away from wildfires like campfires.
* **Trophies** work when carried: **Fang Necklace** (3 Sharp Teeth + Vine): predators are warier of you;
  **Claw Necklace** (2 Big Claws + Vine): +20% damage; **Tusk Charm** (Tusk + Vine): faster breath and
  cheaper running; **Alpha Trophy** (from an island boss): -20% damage taken and +10% damage.
* **Cave paintings:** build a **Painting Rock** (3 Flat Rocks, 4 Red Berries, Small Bone) and press Space to paint
  every new kind of beast the tribe has killed. Each kind gives +3% damage (up to +30%), for the rest of the game.

## Island extras
* **Island bosses:** every island has one legendary beast (e.g. "Old Scar the Cave Bear"), much bigger and tougher
  than normal, guarding a lair heaped with rare loot. It isn't scared off by torches and goes back to its lair if
  you run. Its health bar shows when you're close. It drops the **Alpha Trophy**.
* **Island quirks** (Island 2 on): Barren Isle (few trees), Isle of Long Nights, Isle of Tiny Beasts (small, weak,
  lots of them), Isle of Giants, Stormy Isle, Bountiful Isle, Isle of the Other Tribe, and:
  * **Isle of Gigantism:** about a third as many beasts, but each is twice the size, three times the health and
    hits much harder.
  * **Volcano Isle:** a huge volcano with rivers of lava running down from the crater, lava pools all over and
    scorched ash around them. Smoke rises from the lava near you, the air is smoky and hot, and eruptions come often.
  * **Winter Wonderland:** everything under snow (snowy trees and rocks, icy shallows), snow or bitter cold all
    day, few palms or berries. Mostly Sabre-tooths, Woolly Mammoths, Rhinos, Dire Wolves, Elk and Cave Bears.
    Christmas music (traditional carols, caveman style). Bring fur clothes and keep a campfire going.
* **Big Raft** (8 Big Logs, 12 Vines, 2 Big Hides): sail with it and you choose between two destination quirks
  (Left / Right or the D-pad on the end screen) and arrive fully healed, fed and watered. The Wooden Raft takes
  you somewhere random.
* **Events:** every few minutes (more often on later islands) one of these happens:
  * a **volcanic eruption** (islands with lava): ash, and burning rocks falling around you. Watch for their shadows.
  * a **stampede**: a herd charging across the island through where you stand.
  * an **eclipse**: the sun goes dark for a minute and the night hunters come out.
* **The other tribe** (half of the islands from Island 2 on): a camp with a totem, a fire, a hut and 3-4 rival
  cavemen. Now and then one sneaks up, snatches something from your bag and runs home (kill it to get your
  thing back). Bring food to their totem (Space) to trade for a useful gift; after a trade they're friendly and
  stop stealing. Hit one and the whole tribe comes at you with clubs. A big offering of meat calms them down.
  Space won't club a peaceful rival by accident: you point at the totem instead. To start a fight on purpose,
  press Space at him again within 3 seconds.
* **Caves:** dark hollows in the rocky high ground (2-3 per island), walled in all round by solid cave rock (too
  big to break, even with a pick) with a single mouth, which faces the easiest ground to walk in from. Inside
  it's pitch dark day or night (your torch lights itself). Inside you'll find Cave Bats, which swarm and nip and hate
  light, a Cave Bear sleeping, copper and iron ore on any island, bones and lost odds and ends, and **ancient
  paintings**: read one (Space) and the beasts painted there join your tribe's paintings (+3% damage each).
* **Quicksand:** hidden pools in the desert and the jungle (only a slightly darker, smoother patch gives it away).
  Step in and you sink: you can barely move, and you go under completely in about 24 seconds. **Mash Space** to
  struggle out (each press heaves you a little the way you're facing). A tribemate standing beside you can press
  Space to haul you out at once. Animals know to avoid it.
* **Migrations:** most dawns from Day 2, a herd (mammoths, elk, parasaurs, gallimimus...) walks from one shore to
  the other through the middle of the island. Its route is drawn on the minimap as a gold dotted arrow, which
  makes it a good place for spike pits and an ambush. Startle them and they scatter, then carry on.
* **Herds panic from wildfire:** beasts within 13 m of a blaze stop what they're doing and run directly away from
  it. Burn the grass behind a herd and it stampedes the other way, into your traps.
* **The spirit totem** (marked on the minimap with a blue diamond): press Space and it sets the tribe a quest -
  slay a number of some beast on the island, bring certain things (tusks, fish, feathers, a dinosaur egg, a clay
  pot...), or defeat the island's boss. Complete it and it grants a permanent **blessing** that lasts on every
  island: **Bear** (hit 15% harder), **Wolf** (8% faster), **Turtle** (10% less damage), **Owl** (see further in
  the dark), **Mammoth** (bigger stamina tank), **Fish** (wade and swim at full speed; fishing is easier) or
  **Snake** (venom can't hurt you). One quest per island. The current quest and your blessings show in the panel
  under the minimap.
* **Tribe members:** some islands have a **stranded caveman** who waves to you as you come near. Talk to him
  (Space) and he joins your tribe. Once the other tribe is a good friend (3 trades), you can also recruit one of
  them the same way. Tribe members fight beside you, and when there's no fight they fetch things lying near you
  and hand them over. They sail with you to the next island. Tribe members and tamed animals plan a way round
  trees and rocks; if one gets wedged it tries another way round, and if that fails it scrambles to open ground.
* **Cause of death:** the death screen says what killed you ("Killed by a Velociraptor", "fire", "thirst",
  "a falling rock from the volcano"...).
* **Personality:** every caveman rolls a trait (shown under the name): **Brave** (flung less far), **Glutton**
  (hungrier, but food does 50% more), **Clumsy** (hits 15% harder, sometimes fumbles the weapon), **Swift**
  (12% faster, running costs more), **Tough** (15% less damage) or **Sneaky** (noticed later). Traits survive the voyage.

## Fishing, eggs, riding and pottery
* **Fishing:** fish swim in the shallows as dark shadows (running splashes scare them off). A **Fishing Spear**
  (Long Stick, 2 Sharp Bone, Vine) jabs them with Space, usually catching one (any other spear sometimes works).
  With a **Bone Hook** (Small Bone, 2 Vines; whittled with a knife), stand at the water's edge near a fish and press
  Space to cast. Keep still until it bites (the hook can snap). Cook **Raw Fish** at a campfire like meat.
* **Dinosaur eggs:** nests (twig rings with speckled eggs) sit beside some raptor, gallimimus, parasaur, pachy,
  triceratops, stegosaurus, ankylosaur and dilophosaur herds. Take an egg (Space) and the parents come after you,
  tracking whoever carries it for a couple of minutes. Eat it (a good meal), or press Space at a campfire with
  nothing to cook and the egg goes in the warm ashes. Keep the fire burning and in about 75 seconds it hatches a
  baby that imprints on you. Babies follow you and fight, and grow up over a day and a half.
* **Riding:** win over a **mammoth or triceratops calf** by selecting fruit in your CONSUMABLE slot and pressing
  Space at it until it trusts you (Red Fruit counts double). Hatchlings of the big herbivores (and gallimimus) can
  be ridden too. Once it's **fully grown**, press Space beside it to climb on. Mounts are fast (mammoths and trikes
  are steady, gallimimus very quick), never tire, carry Big Logs as if they weighed nothing, and trample smaller
  beasts underfoot. Space while riding attacks with the mount (tusks, horns, plates), or hops you down if nothing
  is in front. Grown pets give you room: they stop further back, step aside if they're crowding you or standing
  on something lying nearby, and only hold still when you walk up to them facing them. Space picks things up and
  uses a fire or other thing in front of you before it climbs on.
* **Pottery:** dig **Clay** (Space) on the banks of lakes and oases and on muddy shores where grass or jungle meets
  the sea, or pick up lumps lying there. Fire 3 Clay into a **Clay Pot** in a smelter (Pottery tab). A pot:
  * fills at fresh water as a **Pot of Water** (a full drink, twice a Water Skin's),
  * cooks **Stew** at a fire (2 Raw Meat and 2 Red Berries, or 2 Raw Fish and a Red Fruit): it feeds a lot, heals
    and mends wounds, and you keep the pot,
  * carried empty, keeps your meat and fish fresh three times longer.
* **Sling Turret** (3 Strong Sticks, 2 Bendy Sticks, 4 Vines, Small Hide; Traps tab, built from the CONSUMABLE slot):
  load it with rocks (Space; up to 12) and it slings them at any predator or angry beast within 14 m.

## Coconuts and bananas
- **Coconut palms** grow on the beaches. Shake one (act) or hit it with anything thrown and coconuts drop;
  they grow back after a few minutes. A coconut feeds you and quenches a lot of thirst, and leaves a
  **Coconut Shell**. 4 shells and 2 vines make **Coconut Armor** (blocks 40% of damage, and it's cool to wear).
  A **Coconut Helmet** (2 shells, a vine) is worn as well as any body armor and adds 12% to it.
  Coconuts also go in the weapon slot: 5 damage as a bonk, or throw one (6 damage, 8 m). Hit a tree or a rock
  with one (or throw it at one) and it cracks open into a Coconut Shell.
- **Banana trees** grow in the jungle: pick a bunch, come back later for more (an axe fells an empty one for Big Leaves).
  Bananas also lure timid herbivores when tossed.
- **Banana peels**: eating a banana leaves its peel. Hold a Banana as your weapon (it does all of 1 damage)
  and the throw button (R / B) tosses a peel down; with no peels left it throws a banana instead (1 damage, and
  where it lands it draws in timid herbivores). Out of bananas but still carrying peels? The peels themselves go in the
  weapon slot, and throw tosses them the same way. Don't hit a tree or rock with it: the banana splats, your
  knuckles hit the bark (3 damage) and all that's left is the peel. Any beast that walks over it **slips and falls
  flat** for a few seconds (big ones longer, and they land harder), and can't attack while it's down.
  The peel is squashed flat by the fall. Toss one in front of a charging raptor.
  Cavemen slip too - yours included. **Run** over a peel and you land flat on your back for a moment (2 damage);
  **walk** over it (stick half way or less) and you pick it up. A peel you've just thrown is safe to run over for
  a couple of seconds. Other-tribe cavemen and your own tribe members slip on them like any beast (and your tribe
  leaves peels lying where they are instead of fetching them).

## Sea shells
Spiral Shells wash up on every beach - and some of them are **hermit crabs**. Tucked into its shell a crab looks
just like any other shell; come close and out pop the legs and it scuttles off. Run it down (or throw something)
for a Raw Fish and a shell.
* **Shell Knife** (Shell, Short Stick, Vine): a quick beach blade, a bit weaker than stone. Shell tools are
  **fragile**: each hit or harvest has a 15% chance to shatter it, and a thrown one usually breaks where it lands.
* **Shell Horn** (2 Shells, Sharp Rock): pick it as your consumable and blow it (F / X). Your pets and tribe
  members drop what they're doing and come running (from up to 90 m), plant-eaters nearby scatter, and blown
  beside a spirit totem whose blessing is spent, it wakes the totem for one more quest. It isn't used up.
* **Shell Necklace** (5 Shells, Vine): carry it and beasts notice you a little later; the other tribe warms to
  you twice as fast when you trade, and never sends thieves after you.

## Health and wounds
Raptor hits cost health, and **half of each hit is also a wound** that lowers your max health
(the striped red end of the health bar). Health doesn't come back on its own:
* berries, fruit and raw meat heal health, but only up to your wounded max;
* **cooked meat** heals wounds (raising max health again) as well as health.

**Hunger hurts:** at 50% hunger and below you lose 1 health per second, at 25% and below 2 per second,
and 3 per second when it's empty (the hunger bar shows the current rate). Eat before it gets to half.
Hunger alone never kills you: it wears you down to 1 health and stops there - but then your stamina drains
away almost as fast as it comes back, so you can't run and every swing is slow ("weak!" on the hunger bar)
until you eat. At 1 health, anything else that hurts you will finish you off.

Cook raw meat at a Campfire. Sleeping in a Lean-To at night also heals 30 (up to the max).

## Playing together
The title screen has **Play**, **Host net game** and **Join net game**.

**Local co-op (up to 4 on one screen):** in any game, press **START** (or BACK) on another controller and a
new caveman joins the tribe next to you. Player 1 uses the keyboard/mouse and/or the first controller. The
camera stays between you; player 2's panels are on the right. Wander far apart and the screen **splits**
(halves for two, quarters for three or four, with the island map in the spare quarter) and each player turns
their own view; come back together and it merges again, turned the way player 1 had it. Set *Split screen* to
*Off* on the HUD screen to share one screen instead, with a leash that keeps you together.

**Net play (up to 4):** the host's computer runs the island; everyone needs the same copy of the game.
* **Host:** choose *Host net game*. You start playing straight away; the top of the screen and the pause
  menu show the **game name** (e.g. `mossy-mammoth-42`, it's the password) and your addresses. Friends can
  drop in any time.
* **Join:** choose *Join net game*. Games on your network are listed - pick one - or type the host's address
  (over the internet: their **Tailscale** `100.x` address, or their internet address if they forwarded
  **TCP port 47790**). Type the game name (capitals, spaces and dashes don't matter) and your name.
* Your own caveman moves instantly (it's predicted and corrected by the host); everyone else glides
  smoothly between updates. A guest uses roughly 5-30 KB/s.
* The game name never crosses the network (the guest proves it knows it), five wrong names lock an address
  out for a minute, and guests can only send controls and a fixed set of commands. Only join people you know.
* The pause menu doesn't pause a net game. *Leave net game* takes you back to the title; if the host leaves,
  the game ends for everyone. Only the host can start a new island (R after the tribe falls), and guests
  follow along to it.

**Dying with friends:** a downed caveman drops their belongings where they fell (one pile per kind of thing,
with a number over it saying how many; walk over a pile to take all of it) and is back beside a living
tribemate after 15 seconds. It's game over only when the whole tribe is down. Anyone who launches the raft
sails the whole tribe away.

**Cavemen:** each player gets one of six models - the classic caveman, Redbeard, the Elder, the Brute,
the Youngster - and the cavewoman for the women's names in `data/names.txt`. Every new island rolls a
new caveman (name and look) for each player on this screen; net guests keep the name they typed.

The crafting menu doesn't pause the game - the world (and the raptors) keep going while you craft.
Big beasts (mammoths, rhinos, triceratops, bears, the T. rex... and the Pachy's head-butt) send you flying
like a ragdoll: you tumble through the air, bounce, and lie flat for a moment before getting up.

## Controls
| Key | |
|---|---|
| WASD / arrows | move (relative to the screen) |
| Space | context action: attack, shake/chop trees, pick berries, mine boulders, use fire / lean-to / raft |
| Q / E | turn the camera 45 degrees (smoothly; tap repeatedly to keep turning) |
| C / Tab | crafting menu: Q/E (or A/D) switch category, W/S choose, Enter or click to craft |
| 1 / 2 or mouse wheel | previous / next weapon |
| 3 / 4 | previous / next consumable |
| F | use the selected consumable |
| R or right-click | throw whatever weapon you hold (empty-handed: a rock from your bag) |
| G | toss your selected food (a lure) |
| F11 or Alt+Enter | fullscreen on/off |
| M | music on/off (sound effects: in the pause menu) |
| R | new caveman, new island (after death or escape) |
| Esc | pause menu: keep playing, fullscreen, music, quit (Y quits) |

### Xbox controller
Plug in any time (wired or Bluetooth; anything SDL recognises as a game controller works).
| Button | |
|---|---|
| Left stick | move (any direction): half way or less walks, 90%+ runs (stamina permitting); scroll menus |
| A / RT | act / attack; confirm |
| B or LT | throw (in menus: back) |
| X | use the selected consumable |
| Y / View | crafting |
| LB / RB, or flick right stick | turn the camera |
| D-pad up/down | previous / next weapon (moves through menus) |
| D-pad left/right | previous / next consumable |
| Start | pause menu |

The bottom bar shows the controls for whatever you used last (controller, or keyboard and mouse), and the
WEAPON / CONSUMABLE panel in the bottom-left shows what's selected and which buttons change it.

**Building from the CONSUMABLE slot:** anything you have the materials to build (Wall, Spike Wall, Gate, Campfire,
rafts...) shows up in the consumable list next to your food. Select it and a see-through copy appears where it
will go, 1.8 m in front of you, facing the way it will be built (red if there's no room). Press F / X to build it.
When you run out of a food, the slot moves to your next food, never onto a building, so mashing 'eat' won't
put up a wall by accident.
The controller rumbles when you're hit.

## How the 3D works
Everything is viewed from a fixed **45 degree elevation** with an orthographic camera, and the
camera rests on 45 degree steps (it turns smoothly between them; sprites switch to the nearest rendered
direction halfway). Because of that, every object can be **pre-rendered**:

* `blender/build_assets.py` builds every model procedurally in Blender and renders it from
  8 directions (plus walk/attack frames) into `assets/sprites/<asset>/<anim>_<dir>_<frame>.png`,
  with `manifest.json` holding each sprite's anchor (its ground point in pixels) and the scale
  (`ppu`, pixels per metre).
* The game picks the direction from `object facing + camera yaw` (`Camera.sprite_dir`).
* The terrain is a random heightmap drawn as flat-shaded low-poly triangles, lit by the same
  camera-relative key light as the Blender renders. Each chunk is drawn once per camera angle and cached.

Sound effects (swings, hits, chops, raptor screeches, crackling fire, caveman grunts...) are synthesised
by `python tools/build_sfx.py` into `assets/sfx/`; the grunts and the music's chants come from a little
formant voice synth in `tools/voice.py` (its `WORDS` table is the caveman's vocabulary).

Music is synthesised by `python tools/build_music.py` into `assets/music/` (original tunes: marimba,
oom-pah tuba, kazoo, log drums, slide whistle, pan pipes, steel drum, ocarina, didgeridoo, war drums). Each song
is a list of note patterns in that file, easy to edit; `python tools/build_music.py title battle` rebuilds just those.

| Track | When |
|---|---|
| `title` | title and join screens (M toggles music there too) |
| `day`, `day_beach`, `day_march` | daytime; the tune changes with each new day and island |
| `night`, `night_ocarina` | night, taking turns the same way |
| `winter`, `winter_night` | Winter Wonderland: "Jingle Bells" + "Deck the Halls" by day, a music-box "O Christmas Tree" at night (traditional carols) |
| `battle` | something is hunting you (an angry beast within 20 m, or the island boss on the loose); fades back a few seconds after it's over |
| `death`, `victory` | jingles |

The game starts fullscreen (scaled from 1280x720, so it's sharp on any monitor); your fullscreen and
music choices are saved in `settings.json`.

Re-render sprites with `build_assets.bat` (Blender path is set inside; override with the `BLENDER`
env var). Pass names to render only some: `build_assets.bat caveman raptor item_*`, `--quick` for a preview.

## Data
* `data/names.txt` - caveman names (from `spreadsheets.ods`).
* `data/recipes.csv` - recipes, adapted from the spreadsheet so every ingredient exists on the island.
  The `category` column becomes the crafting menu's tabs; recipes you can make right now float to the top.
* Island size is `MAP` in `game/config.py` (384 m); ground-item density, raptor counts and torch burn time are
  at the top of `game/game.py`.
* `game/items.py` - item stats (food, damage, tools, armour, placeables).

To add an item: add a model function `it_<snake_name>` + entry in `ITEMS` in `blender/build_assets.py`,
render it, add it to `ITEMS` in `game/items.py`, then use it in `recipes.csv` or the spawn tables in `game/game.py`.

## Layout
```
game/config.py     settings (screen, map size, light direction, day length)
game/camera.py     45 degree projection + yaw steps
game/world.py      island generation + cached terrain renderer
game/sprites.py    loads pre-rendered sprites
game/entities.py   props, pickups, caveman, raptor AI
game/game.py       rules, crafting, day/night, HUD, Esc menu, drawing
game/extras.py     thirst, spoiling, taming, fire, bosses, quirks, events, rival tribe, traits
game/features.py   fishing, seasons, caves, quicksand, riding, eggs, migrations, fire panic, sling turret,
                   pottery, tribe members, spirit totem quests and blessings, lightning and floods
game/pad.py        controllers -> per-player key actions (extra controllers drop in as new players)
game/net.py        net plumbing (framing, LAN discovery, joining, game-name proofs; adapted from Skulls & Stuff)
game/netplay.py    NetHost / NetClient: snapshots, prediction, commands
game/tropics.py    coconut palms, banana trees, banana peels (slipping beasts), shell horn, fragile shell tools
game/menus.py      title screen, join screen and update screen
game/gpu.py         the graphics chip stretches the world and lays the HUD over it (Performance > Screen drawing)
game/updater.py    "Update game": fetches the newest version from GitHub (git pull or zip)
game/audio.py      music player (title, day / night rotation, battle, jingles) and sound effects
game/settings.py   saved preferences (fullscreen, music)
tools/build_music.py  synthesises the music
tools/build_sfx.py    synthesises the sound effects
tools/voice.py        caveman voice synth (grunts, chants)
tools/make_pi_dist.py      packs the Raspberry Pi / Linux version
tools/make_windows_exe.py  builds the Windows version with Ug.exe (PyInstaller)
tools/ug_launcher.py       Ug.exe's starting point: loads the game from the files beside it
tools/win_setup.py         icon and shortcuts for install_windows.bat
game/fauna.py      animal species (from data/animals.csv) and their behaviour
blender/animals.py    the animal models (two parametric bodies + per-species parts)
blender/items2.py     animal drops and the gear made from them
blender/biomes.py     desert / volcano / tar pit / graveyard props, Fur Cloak, Leaf Hat
blender/extras.py     drying rack, gate, painting rock, totem, spring, and the extras' item icons
blender/metals.py     ore rocks, copper / iron gear, smelter, tarred weapons
blender/features.py   cave bat, dino nest, sling turret, spirit totem, fish / egg / clay / pottery icons
blender/tropics.py    coconut palm, banana tree, hermit crab, coconut / banana / shell item icons
game/weather.py    per-biome weather odds and rolling
```
`Ugg.py` is the original top-down prototype, left untouched.
