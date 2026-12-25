# MONARK X AR: portal bosses after the Obsidian Shardmaw

One boss per portal, one on one, in a sealed arena. Solo Leveling is the reference for scale, menace and mood only. Every name, design and story here is original. Numbers are starting values from the GDD rank multipliers (E boss = 500 HP / 14 ATK) and have not been playtested.

## What the player discovers by fighting
The System shows only `???` when a boss appears. Hitting it unseals its Codex page, and what is unsealed stays after a death.

| Unsealed | How |
|---|---|
| Name and title | First hit that lands |
| Stats | Deal 25% of its HP (across all attempts) |
| Each attack's name and counter | Block or dodge that attack once |
| Weakness | Hit the weak point 3 times |
| Three memories (backstory) | Boss reaches 75%, 50%, 25% HP |
| Armour piece | Break that part of the boss: 3 heavy hits or counters on it |
| Weapon | First kill |
| Potion recipe | Kill it without drinking a potion |

Broken parts change the fight: the plate falls off, the body under it takes +25% damage, and the piece drops.

## Movement rules (every boss)
- Each attack is wind-up, strike, recover. Wind-up is at least 0.9 s for anything that needs a real step, and the recovery is the player's opening.
- Every boss has one **delayed** swing that punishes an early dodge, one combo of varying length, and one punish for drinking a potion in its face.
- Weight comes from the hips and feet first; the weapon drags behind and overshoots. Idle breathes and circles, it never stands still.
- Phase 2 at 50% HP changes the moveset, not just the damage.
- Poise fills with hits. When full, the boss kneels for 3 s and takes a critical.

## Roster
| Rank | Boss | HP | ATK | DEF | Poise | Speed | Weak to |
|---|---|---|---|---|---|---|---|
| D | Hask, the Gravebound Warden | 900 | 21 | 8 | 60 | Slow | Hits on the open ribs |
| C | Ysmere, the Rimeblind | 1,600 | 32 | 10 | 50 | Very fast | Standing still (she hunts by sound) |
| B | Gorrum Ninemask, the Drum-Father | 2,750 | 49 | 20 | 120 | Slow | Breaking the mask he wears |
| A | Skarrith, the Amber Regent | 4,500 | 70 | 24 | 90 | Extreme | Wing roots, just after a dive |
| S | Pyrrhaxis, the Infernal Shard-Wyrm | 7,500 | 105 | 45 | 200 | Heavy | Throat, while it glows |
| SS | The Smiling Saint | 12,000 | 154 | 60 | 260 | Still, then sudden | Its hands |
| SSS | Othran, the Gold-Eyed Sovereign | 19,000 | 224 | 70 | 220 | Fast | Parries |
| SSS++ | The Mirror Ascendant | 30,000 | 336 | yours | yours | Yours | Doing what you never do |
| CATACLYSM | Vel'Zahrun, the Last Dawn | 50,000 | 490 | 120 | 400 | Colossal | The crack in its crown |

### D: Hask, the Gravebound Warden (green `#3DFF8A`)
- **Look:** 2.7 m gaunt dead knight. Rotted black plate over dried sinew, ribs open on the left with green light inside, a closed helm split by growing obsidian antlers, a torn floor-length burial cloak. Stooped, one shoulder lower.
- **Personality:** patient and dutiful. He salutes before he fights and never strikes a kneeling player.
- **Backstory:** the last guard of a plague cemetery. When the portal opened under it he held the gate alone for eleven nights, and nobody came to tell him he could stop.
- **Weapon:** *Lychgate*, a 2.2 m slab cleaver forged from the cemetery's iron gate, hinges still on it.
- **Armour set:** *Warden's Vigil* (antler helm, rib plate, gauntlets, burial cloak). Full set: once per fight, survive a killing blow at 1 HP.
- **Potion:** *Grave Dew*, heals 25% over 10 s and keeps healing while blocking.
- **Moves:** Gate Slam (overhead, held 0.4 s too long), Threshold Sweep (wide, step back), Drag and Rise (blade scraped along the floor, then an upward cut), Shoulder Bar (punishes potions), Two Tolls (one or two swings, never the same).
- **Phase 2:** throws the cloak off, holds the cleaver in one hand and grabs with the other.

### C: Ysmere, the Rimeblind (blue `#2F7BFF`)
- **Look:** 2.1 m, tall and thin, long white hair, eyes sealed under a band of ice, layered hunting leathers and fur frozen stiff, cracked porcelain-pale skin with blue light in the cracks.
- **Personality:** curious and cruel. Tilts her head to listen, and laughs when missed.
- **Backstory:** a huntress who sold her sight to a frozen god so that her prey could never hide. Her own village was the first thing she heard.
- **Weapon:** *Hush and Hollow*, twin curved ice-glass sabres.
- **Armour set:** *Rimeblind Leathers* (ice band, furred mantle, bracers, boots). Full set: a dodge at the last moment slows her kind of enemy for 1 s.
- **Potion:** *Stillwater*, 6 s in which enemies lose track of you while you don't attack.
- **Moves:** Listening Step, Five Cuts, Falling Icicle (leap), Crossed Hush (delayed scissor cut), Whiteout (fog; only her sabre light shows).
- **Phase 2:** breaks the ice band. She can see, and the stand-still trick stops working.

### B: Gorrum Ninemask, the Drum-Father (violet `#A35CFF`)
- **Look:** 3.4 m hunched, massive grey-hided brute with tusks, eight carved bone masks hanging from a chain and a ninth on his face, rope and hide robes, a war drum on his back.
- **Personality:** loud and theatrical. His mood follows the mask he wears.
- **Backstory:** he wears the faces of the eight chiefs who voted to surrender. He asks them for advice before every fight.
- **Weapon:** *Heartbeater*, a femur maul that is also the drumstick.
- **Armour set:** *Council of Nine* (mask, chain mantle, hide wraps, drum belt). Full set: every ninth hit is a critical.
- **Potion:** *Drumblood*, +30% damage for 12 s; your heartbeat is loud and enemies hear you.
- **Moves:** each mask swaps two attacks. Wrath: triple maul. Grief: ground shockwaves on the beat. Laughter: feints. The drum tells you the timing.
- **Phase 2:** all the masks speak at once and the beat goes irregular.

### A: Skarrith, the Amber Regent (amber `#FFB02E`)
- **Look:** 2.4 m upright insect noble. Black chitin like lacquered plate, amber light in the joints, a crown of mandibles, folded glass wings worn like a cape, one human-looking eye.
- **Personality:** polite, vain, learns. He repeats back the attack you use most.
- **Backstory:** hatched to be the queen's food-taster, he outlived the poison, then the queen.
- **Weapon:** *Courtesy*, a rapier-long sting grown from his forearm.
- **Armour set:** *Regent's Carapace* (crown, chest shell, arm blades, wing cape). Full set: poison and burn heal you for 10% of their damage.
- **Potion:** *Royal Amber*, stops all damage for 2 s, then you cannot move for 1 s.
- **Moves:** Bow (a counter stance), Needle Waltz, Ceiling Dive, Wing Shear, Second Helping (a bite grab that heals him).
- **Phase 2:** grows two more arms.

### S: Pyrrhaxis, the Infernal Shard-Wyrm (red `#FF3B1F`)
- **Look:** the red dragon of the key art: layered obsidian plates, wedge skull, swept horns, lava in the cracks. 9 m; the arena holds its head, neck, forelimbs and wings.
- **Personality:** ancient, contemptuous, easily bored.
- **Backstory:** the Shardmaw was a flake of its hide. It has come to see who broke it.
- **Weapon for the player:** *Wyrmsplinter*, a greatsword of its horn.
- **Armour set:** *Infernal Scale* (horned helm, chest, claws, greaves). Full set: blocking stores heat that your next punch releases.
- **Potion:** *Liquid Ember*, walk on lava unharmed for 15 s.
- **Moves:** Bite Lunge, Wing Wall, Tail Scythe, Glass Breath (the floor cracks where it will burn), Skyfall.
- **Phase 2:** its plates fall and become floor hazards. **Phase 3:** the throat never closes.

### SS: The Smiling Saint (crimson `#B0002A`)
- **Look:** 6 m kneeling temple statue with six arms and a serene smile too wide for its face. Under the cracked marble is wet red muscle. Its eyes follow the player.
- **Personality:** kind voice, terrible demands.
- **Backstory:** a village prayed to a statue for rain. Something inside heard them, and asked what they would give.
- **Weapon:** *Benediction*, a ring-bladed staff (each arm holds a relic of its own).
- **Armour set:** *Penitent's Marble* (half mask, collar, hand plates, sash). Full set: +40% defence while standing still.
- **Potion:** *Answered Prayer*, full heal, and lowers max HP by 10% until the portal is cleared.
- **Moves:** Kneel (obey or be struck), Six Mercies (six slaps, one is fake), Turning Gaze (move only when it blinks), Clasp.
- **Phase 2:** it stands up.

### SSS: Othran, the Gold-Eyed Sovereign (gold `#FFD54A`)
- **Look:** 2.9 m armoured king in black plate with gold in the cracks, a floating broken crown, a long mantle of shards, eyes like coins.
- **Personality:** weary, fair, absolute. He offers the player a chance to leave.
- **Backstory:** he beat every portal in his own world. Nobody told him what the last one makes of its winner.
- **Weapon:** *Verdict*, a longsword that he sheathes when he respects you.
- **Armour set:** *Crownless Regalia* (broken crown, cuirass, gauntlets, shard mantle). Full set: a perfect block returns the full hit.
- **Potion:** *King's Measure*, refills HP and mana to whichever is higher.
- **Moves:** Judgement (delayed draw cut), Three Laws, Kneel or Fall (gravity), Royal Guard (shard swords), Pardon (a grab).
- **Phase 2:** the crown lights and he fights with five floating blades.

### SSS++: The Mirror Ascendant (hue-cycling)
- **Look:** the player's own silhouette, coat and gear in black glass.
- **Personality:** speaks your past System messages back to you.
- **Backstory:** every time you died, it got up.
- **Weapon:** a copy of yours. **Armour set:** *Second Self*, takes the bonus of any set you own.
- **Potion:** *Undo*, returns you to your HP of 5 s ago.
- **Moves:** built from your most used attacks and dodge direction. **Phase 2:** uses what you never used.

### CATACLYSM: Vel'Zahrun, the Last Dawn (ultraviolet `#7A00FF`)
- **Look:** a dragon too large to see whole. Black obsidian, cracks cycling through every rank colour, a sunrise trapped behind its crown.
- **Personality:** gentle. It believes that it is ending pain.
- **Backstory:** the System was built to feed it one champion at a time.
- **Weapon:** *Lastlight*. **Armour set:** *Dawnbreaker*, joins two other set bonuses.
- **Potion:** *First Morning*, one use ever: revive at full.
- **Moves:** one signature attack from every earlier boss, then Sunrise (find its shadow or die). Three phases, two breathers.
