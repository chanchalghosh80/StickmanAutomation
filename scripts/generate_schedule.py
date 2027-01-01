"""Generate a complete 60-day (2-month) YouTube schedule for Stickman Horror & Survival Stories.

Creates:
- schedule/calendar_2months.json
- schedule/calendar_2months.csv
- schedule/calendar_2months.md

Balances all 4 series evenly:
  1. zombie   - Zombie Apocalypse: Dead Signal (Season 1 + Season 2 Episodes & Shorts)
  2. trapped  - 30 Days Trapped: Floor 13 (Season 1 + Season 2 Episodes & Shorts)
  3. haunted  - Haunted House: Blackwood Manor (Season 1 + Season 2 Episodes & Shorts)
  4. island   - Mysterious Island: Zero Coordinates (Season 1 + Season 2 Episodes & Shorts)
Default cadence: 1 Short daily (60 Shorts) + 1 Long Episode every alternate day (30 Episodes) = 90 videos.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"


EPISODE_SLOTS: Dict[str, List[dict]] = {
    "zombie": [
        {
            "ep_num": 1,
            "title": "I Survived Day 1 of the Zombie Outbreak (Stickman Horror Ep. 1)",
            "hook": "The emergency broadcast stopped mid-sentence—and then the sirens turned into screaming.",
            "arc": "Outbreak erupts at 2:14 AM; protagonist escapes the apartment block using a flickering flashlight and locks down a corner bodega.",
            "target_sec": 420,
            "thumb_headline": "DAY 1",
            "thumb_subline": "DON'T MAKE A SOUND",
            "chapter_outline": [
                "00:00 The Dead Broadcast",
                "01:10 Street Chaos",
                "02:45 First Infected Encounter",
                "04:30 Trapped in the Alley",
                "05:55 The Corner Store Barricade",
                "06:40 The Knock on the Metal Shutter",
            ],
        },
        {
            "ep_num": 2,
            "title": "We Found a Radio Signal Inside the Zombie Zone (Ep. 2)",
            "hook": "Someone was broadcasting coordinates from the city hospital—five words repeated every 40 seconds.",
            "arc": "Short on water, protagonist risks a daylight rooftop crossing to triangulate the signal and meets an untrustworthy survivor.",
            "target_sec": 480,
            "thumb_headline": "LIVE SIGNAL",
            "thumb_subline": "IT'S A TRAP?",
            "chapter_outline": [
                "00:00 Five Words on Static",
                "01:25 Rooftop Crossing",
                "03:10 The Silent Mall",
                "05:00 Meeting 'Rook'",
                "06:45 Horde Triggered",
                "07:40 The Hospital Gate",
            ],
        },
        {
            "ep_num": 3,
            "title": "The Night the Horde Found Our Safe House (Ep. 3)",
            "hook": "Rook swore the basement door was welded shut. He forgot about the drainage tunnel.",
            "arc": "Overnight siege beneath the hospital; generators die and the team has to fight through pitch darkness to reach an ambulance.",
            "target_sec": 510,
            "thumb_headline": "BREACHED",
            "thumb_subline": "NO WAY OUT",
            "chapter_outline": [
                "00:00 Power Failure",
                "01:30 The Drainage Grate",
                "03:15 Flashlight Duel in the Ward",
                "05:05 Rook's Secret",
                "07:00 Garage Escape",
                "08:10 Headlights in the Fog",
            ],
        },
        {
            "ep_num": 4,
            "title": "Last Bridge Out of the Dead City (Season 1 Finale)",
            "hook": "The military promised evacuation at dawn. They never mentioned the bridge was rigged to blow.",
            "arc": "High-stakes race to the river bridge as helicopters circle; devastating final choice before the bridge detonates.",
            "target_sec": 560,
            "thumb_headline": "FINAL EXIT",
            "thumb_subline": "03:00 LEFT",
            "chapter_outline": [
                "00:00 30 Minutes to Dawn",
                "01:40 Gridlocked Highway",
                "03:20 The Burning Checkpoint",
                "05:30 Running the Bridge",
                "07:45 Detonation Countdown",
                "09:00 The Radio Answers Back",
            ],
        },
        {
            "ep_num": 5,
            "title": "The Quarantine Wall Was Never Built to Keep Them In (S2 Ep. 1)",
            "hook": "Beyond the blasted river bridge stood a forty-foot concrete wall—and the scratches were on the outside.",
            "arc": "Reaching the supposed safe zone reveals an abandoned quarantine ring flooded with flares and a silent watchtower blinking SOS.",
            "target_sec": 450,
            "thumb_headline": "THE WALL",
            "thumb_subline": "OUTSIDE SCRATCHES",
            "chapter_outline": [
                "00:00 Across the Wreckage",
                "01:20 Concrete Silence",
                "02:55 The Outside Claw Marks",
                "04:20 Watchtower SOS",
                "05:55 Dead Perimeter",
                "07:00 Floodlights Snap On",
            ],
        },
        {
            "ep_num": 6,
            "title": "Trapped Inside the Flooded Subway Tunnels (S2 Ep. 2)",
            "hook": "The only road north went underground. Then the tunnel doors slammed behind the last train car.",
            "arc": "Navigating waist-deep subway tracks by emergency flare while something fast splashes through the dark two cars behind.",
            "target_sec": 490,
            "thumb_headline": "SUBWAY RUN",
            "thumb_subline": "SOMETHING SWIMS",
            "chapter_outline": [
                "00:00 Down the Escalator",
                "01:30 Black Water Rising",
                "03:15 Stalled Car #4",
                "05:00 Echoes Ahead",
                "06:50 Emergency Hatch",
                "07:45 Surface Siren",
            ],
        },
        {
            "ep_num": 7,
            "title": "Signal Zero: The Scientist Who Started the Outbreak (S2 Ep. 3)",
            "hook": "Inside the subterranean lab, every tape was deleted except one—recorded by a voice begging us not to cure it.",
            "arc": "Breaking into an underground research facility uncovers why the infected avoid radio towers and what wakes up when power returns.",
            "target_sec": 520,
            "thumb_headline": "SIGNAL ZERO",
            "thumb_subline": "DON'T CURE IT",
            "chapter_outline": [
                "00:00 Bio-Lock Door",
                "01:40 Empty Containment",
                "03:25 Audio Log #12",
                "05:15 Frequency Trigger",
                "07:00 Red Containment Alert",
                "08:15 The Glass Cracks",
            ],
        },
        {
            "ep_num": 8,
            "title": "Last Train to Sector 9 (Season 2 Finale)",
            "hook": "One diesel locomotive left. Three hundred infected blocking the switchyard. Four minutes of fuel.",
            "arc": "Final desperate sprint to manually throw the rail switch and hold off the swarm until the armored train clears the gate.",
            "target_sec": 560,
            "thumb_headline": "LAST TRAIN",
            "thumb_subline": "04:00 FUEL",
            "chapter_outline": [
                "00:00 Cold Engine",
                "01:45 The Switchyard Sprint",
                "03:35 Jammed Lever",
                "05:30 Swarm on the Tracks",
                "07:40 Gate Impact",
                "09:00 Next Stop: Floor 13?",
            ],
        },
    ],
    "trapped": [
        {
            "ep_num": 1,
            "title": "30 Days Trapped on Floor 13 — Days 1 to 7 (Stickman Survival Ep. 1)",
            "hook": "The stairwell door locked from the outside. Then every elevator display froze on 13.",
            "arc": "Inventorying supplies, rationing 4 bottles of water, hearing footsteps from the ceiling vent, and discovering scratched day marks.",
            "target_sec": 450,
            "thumb_headline": "DAYS 1–7",
            "thumb_subline": "STUCK ON 13",
            "chapter_outline": [
                "00:00 The Dead Elevator",
                "01:15 Rationing Protocol",
                "02:50 Footsteps Above the Tiles",
                "04:30 Previous Tenant's Tally",
                "06:10 First Blackout",
                "07:05 Something Slipped Under the Door",
            ],
        },
        {
            "ep_num": 2,
            "title": "30 Days Trapped on Floor 13 — Days 8 to 15 (Water Runs Out)",
            "hook": "By Day 10 the pipes stopped dripping. By Day 11 someone started knocking back.",
            "arc": "Rigging a rainwater trap on the sealed window crack, breaking into Room 1304, and finding a live baby monitor.",
            "target_sec": 480,
            "thumb_headline": "DAYS 8–15",
            "thumb_subline": "0% WATER",
            "chapter_outline": [
                "00:00 Dry Faucets",
                "01:35 Breaching Room 1304",
                "03:25 The Baby Monitor",
                "05:10 Who Is Breathing?",
                "06:50 The AC Shaft Plan",
                "07:40 Day 15 Warning Note",
            ],
        },
        {
            "ep_num": 3,
            "title": "30 Days Trapped on Floor 13 — Days 16 to 23 (Don't Trust the Voice)",
            "hook": "The monitor finally spoke in my own voice—warning me to open the fire door.",
            "arc": "Sleep deprivation and paranoia peak; climbing half-way up the elevator shaft and discovering Floor 14 doesn't exist.",
            "target_sec": 520,
            "thumb_headline": "DAYS 16–23",
            "thumb_subline": "MY OWN VOICE",
            "chapter_outline": [
                "00:00 Hallucination or Real?",
                "01:40 Climbing the Shaft",
                "03:30 The Missing Floor",
                "05:25 Mimic at the Door",
                "07:10 Locking the Vent",
                "08:15 Red Light on the Wall",
            ],
        },
        {
            "ep_num": 4,
            "title": "30 Days Trapped on Floor 13 — Days 24 to 30 (The Final Door)",
            "hook": "On Day 30 the timer above the lobby screen hit zero—and the lock clicked open.",
            "arc": "Starving and desperate, protagonist makes the final descent to the ground floor only to face a brutal twist about the building.",
            "target_sec": 570,
            "thumb_headline": "DAY 30",
            "thumb_subline": "LOCK OPENED",
            "chapter_outline": [
                "00:00 Last Crumb",
                "01:45 The Countdown Clock",
                "03:50 Every Door Unlocks",
                "05:45 Sprint Down 13 Flights",
                "07:50 The Lobby Truth",
                "09:10 Welcome to Building B",
            ],
        },
        {
            "ep_num": 5,
            "title": "Building B — 30 More Days With No Windows (S2 Ep. 1)",
            "hook": "The skywalk to Building B sealed behind me. Inside, every door had a number written in wet chalk.",
            "arc": "Forced into an identical windowless tower where fluorescent lights buzz only when someone steps off the carpet.",
            "target_sec": 460,
            "thumb_headline": "BUILDING B",
            "thumb_subline": "NO WINDOWS",
            "chapter_outline": [
                "00:00 The Sealed Skywalk",
                "01:25 Chalk Numbers",
                "03:00 Motion-Lit Hallway",
                "04:35 Room B-07",
                "06:10 Second Set of Footsteps",
                "07:10 Lights Stay On",
            ],
        },
        {
            "ep_num": 6,
            "title": "The Hidden Stairwell Between Floors 6 and 7 (S2 Ep. 2)",
            "hook": "I counted the steps going down from Floor 7. It took forty-two stairs instead of twenty.",
            "arc": "Discovering a hidden mezzanine storage floor filled with monitors streaming old footage of the protagonist sleeping.",
            "target_sec": 495,
            "thumb_headline": "FLOOR 6.5",
            "thumb_subline": "HIDDEN CAMERAS",
            "chapter_outline": [
                "00:00 Too Many Steps",
                "01:35 Gray Metal Door",
                "03:15 Wall of Monitors",
                "05:05 Yesterday's Timestamp",
                "06:55 Tape Starts Rewinding",
                "07:50 Power Kill Switch",
            ],
        },
        {
            "ep_num": 7,
            "title": "When the PA System Starts Calling My Real Name (S2 Ep. 3)",
            "hook": "Every night at midnight, the intercom offered a rule. Break one, and another door vanished.",
            "arc": "Rationing drops to zero while decoding which rooms are safe before the building locks down into total blackout.",
            "target_sec": 525,
            "thumb_headline": "MIDNIGHT PA",
            "thumb_subline": "DOORS VANISH",
            "chapter_outline": [
                "00:00 Rule Broadcast",
                "01:40 Missing Exit",
                "03:25 The Safe Room Myth",
                "05:20 Last Battery Bar",
                "07:05 Voice Behind the Grille",
                "08:20 Countdown Resets",
            ],
        },
        {
            "ep_num": 8,
            "title": "Breaking Out Through the Basement Cistern (Season 2 Finale)",
            "hook": "The blueprint showed no doors on Level 0—only a drainage pipe wide enough for one person.",
            "arc": "Flooded race through Building B's sub-basement cistern while locks slam behind one corridor at a time.",
            "target_sec": 570,
            "thumb_headline": "ESCAPE?",
            "thumb_subline": "LEVEL ZERO",
            "chapter_outline": [
                "00:00 Blueprint Secret",
                "01:50 Sub-Basement Descent",
                "03:45 Rising Cistern",
                "05:40 The Iron Grate",
                "07:45 Streetlight Through Mud",
                "09:10 Building C Ahead",
            ],
        },
    ],
    "haunted": [
        {
            "ep_num": 1,
            "title": "I Spent One Night in Blackwood Manor (Stickman Haunted House Ep. 1)",
            "hook": "Rule one of the house: if the grandfather clock stops, blow out your candle immediately.",
            "arc": "A storm traps the protagonist inside an inherited Victorian manor; discovering handwritten rules nailed inside the hallway closet.",
            "target_sec": 430,
            "thumb_headline": "RULE #1",
            "thumb_subline": "LIGHTS OUT",
            "chapter_outline": [
                "00:00 Locked Inside the Storm",
                "01:20 The Three Rules",
                "02:55 The Moving Portrait",
                "04:20 Clock Stops at 12:07",
                "05:50 Footsteps in the Attic",
                "06:50 The Whisper Behind the Wall",
            ],
        },
        {
            "ep_num": 2,
            "title": "Never Look Up in the Attic of Blackwood Manor (Ep. 2)",
            "hook": "The scratch marks weren't on the floor. They were dragged across the ceiling rafters.",
            "arc": "Searching for the basement key upstairs, protagonist uncovers a child's music box that plays backward whenever someone blinks.",
            "target_sec": 470,
            "thumb_headline": "THE ATTIC",
            "thumb_subline": "DON'T LOOK UP",
            "chapter_outline": [
                "00:00 The Fold-Down Ladder",
                "01:30 The Backward Music Box",
                "03:10 Dust Footprints Appear",
                "04:55 Mirror Reflection Lag",
                "06:30 Trapped Under the Hatch",
                "07:30 The Key in the Ashes",
            ],
        },
        {
            "ep_num": 3,
            "title": "What We Found Under Blackwood Manor's Basement (Ep. 3)",
            "hook": "Behind the brick wall was a second staircase going straight down into cold water.",
            "arc": "Descending beneath the foundation reveals old patient files, a flickering bulb hallway, and an entity mimicking family silhouettes.",
            "target_sec": 500,
            "thumb_headline": "SUB-LEVEL",
            "thumb_subline": "IT'S AWAKE",
            "chapter_outline": [
                "00:00 Behind the Bricks",
                "01:35 Cold Water Stairs",
                "03:15 The Ledger of Names",
                "05:00 The Flickering Corridor",
                "06:50 Extinguished Match",
                "08:00 My Name Was Next",
            ],
        },
        {
            "ep_num": 4,
            "title": "Surviving Until 6:00 AM in Blackwood Manor (Finale)",
            "hook": "Sunlight was twenty minutes away—but the house stopped allowing the clock to move.",
            "arc": "Final ritual to break the manor's loop using the last match and destroying the pendulum before 6 AM.",
            "target_sec": 540,
            "thumb_headline": "5:59 AM",
            "thumb_subline": "BURN IT",
            "chapter_outline": [
                "00:00 Stuck at 5:40",
                "01:30 All Doors Vanish",
                "03:10 Chasing the Clock",
                "05:15 Shattering the Pendulum",
                "07:20 Dawn Breaks",
                "08:40 The Reflection Didn't Leave",
            ],
        },
        {
            "ep_num": 5,
            "title": "The Twin House Across Blackwood Lake (S2 Ep. 1)",
            "hook": "The fog lifted at noon—and showed the exact same manor mirrored across the black water.",
            "arc": "Rowing across the freezing lake to break the reflection curse, only to find every room furnished identically—except backward.",
            "target_sec": 445,
            "thumb_headline": "TWIN MANOR",
            "thumb_subline": "MIRRORED HOUSE",
            "chapter_outline": [
                "00:00 Across the Fog",
                "01:20 Reversed Doorstep",
                "02:55 Wet Footprints Inside",
                "04:25 Mirror Without Glass",
                "05:55 Clock Running Backward",
                "07:05 Front Door Locks",
            ],
        },
        {
            "ep_num": 6,
            "title": "Never Answer the Knock From the Servants' Bell (S2 Ep. 2)",
            "hook": "The brass call bell in Room 4 rang violently—even though the wire had been cut fifty years ago.",
            "arc": "Tracing the rusted bell wires leads into a narrow service hallway where portraits blink one by one.",
            "target_sec": 485,
            "thumb_headline": "CUT WIRE",
            "thumb_subline": "IT STILL RINGS",
            "chapter_outline": [
                "00:00 Brass Bell at 2 AM",
                "01:35 Snapped Copper Lines",
                "03:15 The Narrow Hallway",
                "05:00 Blinking Frames",
                "06:40 Cold Breath Behind",
                "07:45 Locked in the Pantry",
            ],
        },
        {
            "ep_num": 7,
            "title": "The Sunken Chapel Under Blackwood Lake (S2 Ep. 3)",
            "hook": "At low mist, the church steeple poked straight out of the lake—and its candle was lit.",
            "arc": "Inside the damp stone chapel, every pew holds a wooden tag bearing the dates visitors never checked out.",
            "target_sec": 515,
            "thumb_headline": "SUNKEN CHAPEL",
            "thumb_subline": "STILL LIT",
            "chapter_outline": [
                "00:00 Steeple in the Mist",
                "01:40 Flooded Steps",
                "03:20 Tags on the Pews",
                "05:10 Whispering Organ",
                "06:55 The Black Altar",
                "08:10 Water Swells Up",
            ],
        },
        {
            "ep_num": 8,
            "title": "Burning the Mirror Before Sunrise (Season 2 Finale)",
            "hook": "If the twin house stays standing when the bell tolls six, I become its next portrait.",
            "arc": "Racing between burning halls with one lantern oil flask to smash the original lake mirror before dawn.",
            "target_sec": 550,
            "thumb_headline": "BURN IT",
            "thumb_subline": "FINAL CHIME",
            "chapter_outline": [
                "00:00 One Flask Left",
                "01:40 Smoke in the Attic",
                "03:30 The Chasing Shadow",
                "05:25 Cracking the Frame",
                "07:30 Collapsing Roof",
                "08:50 One Reflection Remains",
            ],
        },
    ],
    "island": [
        {
            "ep_num": 1,
            "title": "I Woke Up on an Island That Isn't on Any Map (Ep. 1)",
            "hook": "My compass spun backward. Then I found a rusted radio tower still blinking green.",
            "arc": "Plane crash survivor washes ashore with one flare; eerie fog hides massive steel hatches built directly into the jungle cliffs.",
            "target_sec": 440,
            "thumb_headline": "NO MAP",
            "thumb_subline": "BLINKING GREEN",
            "chapter_outline": [
                "00:00 Black Sand Shore",
                "01:25 The Spinning Compass",
                "02:55 Tracks That Stop Mid-Air",
                "04:30 Shelter Before Nightfall",
                "06:00 Red Signal Over the Trees",
                "07:00 Someone Else's Campfire",
            ],
        },
        {
            "ep_num": 2,
            "title": "Never Follow the Lights in the Jungle at Night (Ep. 2)",
            "hook": "The flare wasn't a rescue team. It was a lure.",
            "arc": "Tracking the glowing signal leads to abandoned research tents, a warning tape recorder, and glowing spores in the dark canopy.",
            "target_sec": 480,
            "thumb_headline": "NOT RESCUE",
            "thumb_subline": "RUN NOW",
            "chapter_outline": [
                "00:00 Chasing the Flare",
                "01:30 Abandoned Lab Tent",
                "03:15 Tape #09 Playback",
                "05:00 Something Tall Between Palms",
                "06:45 Cliffside Hideout",
                "07:40 The Tide Is Rising",
            ],
        },
        {
            "ep_num": 3,
            "title": "Inside the Island's Hidden Concrete Bunker (Ep. 3)",
            "hook": "The bunker hatch had four locks—all of them bolted from the outside.",
            "arc": "Entering the coastal bunker reveals a map of the island showing it moves coordinates every 12 hours and a working boat key.",
            "target_sec": 510,
            "thumb_headline": "THE HATCH",
            "thumb_subline": "BOLTED SHUT",
            "chapter_outline": [
                "00:00 Breaking the Seal",
                "01:35 Zero-Coordinates Map",
                "03:20 The Flooded Hallway",
                "05:10 Powering the Radio",
                "06:55 Siren Across the Island",
                "08:10 One Key, One Boat",
            ],
        },
        {
            "ep_num": 4,
            "title": "Escaping Zero Coordinates Before the Fog Closes (Finale)",
            "hook": "Every boat that left after sundown washed back up on the same beach empty.",
            "arc": "Launching the wooden skiff through towering waves as shadows close in along the reef—escaping right before sunrise vanishes.",
            "target_sec": 550,
            "thumb_headline": "LAST BOAT",
            "thumb_subline": "FOG CLOSING",
            "chapter_outline": [
                "00:00 Ten Minutes of Tide",
                "01:40 Sprint Through the Spores",
                "03:30 Launching the Skiff",
                "05:25 Something Under the Hull",
                "07:30 Compass Locks North",
                "08:50 Coast Guard? Wait...",
            ],
        },
        {
            "ep_num": 5,
            "title": "The Rescue Ship Had Nobody Aboard (S2 Ep. 1)",
            "hook": "Coffee still steamed in the bridge mug. The engines hummed. Every lifeboat was chained shut.",
            "arc": "Boarding a drifting freighter past the fog bank reveals coordinates locked permanently back toward Zero Coordinates.",
            "target_sec": 455,
            "thumb_headline": "GHOST SHIP",
            "thumb_subline": "ZERO CREW",
            "chapter_outline": [
                "00:00 Warm Engines",
                "01:25 Empty Bridge",
                "03:00 Chained Lifeboats",
                "04:30 Tape #10 on Deck",
                "06:05 Autopilot Locks",
                "07:10 Turning Back",
            ],
        },
        {
            "ep_num": 6,
            "title": "We Found the Second Lighthouse Underground (S2 Ep. 2)",
            "hook": "The freighter struck rock—and underneath the reef, a massive white beam swept upward.",
            "arc": "Forced ashore on a steeper basalt crag where a buried lighthouse guides things onto the island instead of away.",
            "target_sec": 490,
            "thumb_headline": "UNDERGROUND",
            "thumb_subline": "BEAM BELOW",
            "chapter_outline": [
                "00:00 Hull Breach",
                "01:35 Basalt Cave Entry",
                "03:20 Spiral Iron Stairs",
                "05:05 The Inverted Lens",
                "06:50 Voices in the Beam",
                "07:50 Lens Shuts Off",
            ],
        },
        {
            "ep_num": 7,
            "title": "The Logbook Written in Next Week's Dates (S2 Ep. 3)",
            "hook": "Every entry in the captain's book warned us about a storm scheduled for tomorrow night.",
            "arc": "Comparing tidal charts proves time skips forward whenever the fog bank crosses the beacon tower.",
            "target_sec": 520,
            "thumb_headline": "TOMORROW",
            "thumb_subline": "STOLEN TIME",
            "chapter_outline": [
                "00:00 Impossible Dates",
                "01:40 Broken Watch Hands",
                "03:25 Fog Crossing the Ridge",
                "05:15 The Second Camp",
                "07:00 Matching Footprints",
                "08:15 Storm Siren",
            ],
        },
        {
            "ep_num": 8,
            "title": "Shutting Down the Zero Coordinates Beacon (Season 2 Finale)",
            "hook": "Only one lever keeps the island invisible—and pulling it wakes everything below the cliff.",
            "arc": "Final climb through howling wind and spore clouds to kill the subterranean beacon before the sky closes completely.",
            "target_sec": 560,
            "thumb_headline": "KILL BEACON",
            "thumb_subline": "FINAL STORM",
            "chapter_outline": [
                "00:00 Storm Landfall",
                "01:45 Cliffside Ascent",
                "03:40 Spores at the Hatch",
                "05:35 Overriding the Core",
                "07:45 Signal Breaks Free",
                "09:00 First Real Sunrise",
            ],
        },
    ],
}

SHORTS_BANK: Dict[str, List[dict]] = {
    "zombie": [
        ("Never Open the Door on Day 1 of a Zombie Outbreak #Shorts", "At 2:14 AM, my neighbor begged for help. Then I saw his shadow.", 45, "DAY 1 RULE"),
        ("3 Sounds That Mean a Zombie Horde Is Closer Than You Think", "If the dogs go silent in the middle of the night, lock the windows.", 38, "3 SOUNDS"),
        ("I Found a Working Radio in the Dead Zone... Then It Said My Name", "Three days of dead static—until someone whispered my apartment number.", 48, "IT KNEW ME"),
        ("Worst Mistake People Make During a Zombie Apocalypse", "Everyone grabs weapons first. That's why 90% don't make it past Day 3.", 42, "BIG MISTAKE"),
        ("Would You Help This Survivor at the Hospital Gate?", "He's bleeding, holding insulin, and his left sleeve is torn.", 40, "OPEN OR RUN?"),
        ("When the Safe House Generator Dies at 3:00 AM", "Total blackout. Twenty-four scratches on the shutter. Four bullets left.", 50, "BLACKOUT"),
        ("The Smartest Zombie Trap You Can Build in 10 Seconds", "No guns, no noise—just one hanging glass bottle and fishing wire.", 36, "QUIET TRAP"),
        ("Why You Should NEVER Drive Into a Highway Traffic Jam", "A locked sedan buys you ten minutes. A dead engine buys you zero.", 44, "DON'T DRIVE"),
        ("The Bridge Countdown Hit 00:30... And He Dropped the Key", "Running across 400 meters of steel with shadows catching up.", 52, "30 SECONDS"),
        ("That Wasn't a Rescue Helicopter on the Radio", "The pilot didn't ask for survivors. He asked for coordinates.", 46, "FAKE RESCUE"),
        ("Season 2 Teaser: The City Wasn't the Only Zone Infected", "When the satellite map zoomed out, every continent blinked red.", 35, "SEASON 2"),
        ("Why the Quarantine Wall Has Scratches on the Outside", "If they built it to trap the horde, what tried climbing in?", 45, "WRONG SIDE"),
        ("Never Follow a Flare Inside a Flooded Subway Tunnel", "The water rippled before the emergency lights even turned on.", 47, "IN THE WATER"),
        ("Audio Log #12 Explained Why Zombies Hate Radio Towers", "It isn't the sound keeping them back. It's what they hear under static.", 49, "LOG #12"),
        ("Last Train Leaves in 60 Seconds — Would You Pull the Lever?", "Throw the switch to save the train, or keep running for the gate.", 41, "PULL OR RUN?"),
    ],
    "trapped": [
        ("30 Days Trapped on Floor 13 — Why Did the Elevator Skip 13?", "I pressed Lobby ten times. The buttons burned out one by one.", 42, "FLOOR 13"),
        ("I Counted My Water Bottles on Day 3. Something Was Wrong.", "I went to sleep with four full bottles. I woke up with three—and wet footprints.", 46, "MISSING WATER"),
        ("Never Sleep With Your Ear Against the Apartment Vent", "It wasn't wind. Something was crawling slowly toward my ceiling grate.", 48, "IN THE VENT"),
        ("The Previous Tenant Left 29 Tally Marks on the Wall", "And one sentence scratched inside the closet: 'Don't answer Day 14.'", 50, "29 MARKS"),
        ("What Would You Ration First If Trapped for 30 Days?", "Two cans of beans, half a jug of water, one flashlight battery.", 38, "SURVIVE 30D"),
        ("Day 15: The Pipes Stopped—Then Someone Knocked Back", "Three knocks from me. Three knocks back. From the sealed side.", 44, "KNOCK BACK"),
        ("I Turned On the Baby Monitor at 3 AM (Huge Mistake)", "No babies live on Floor 13. Just slow breathing right behind static.", 52, "DON'T LISTEN"),
        ("I Climbed the Elevator Shaft... Floor 14 Doesn't Exist", "Just a solid brick wall with a glowing red peephole.", 47, "NO FLOOR 14"),
        ("The Voice on the Speaker Sounded Exactly Like Me", "It told me the fire door was open. My doorknob started turning.", 49, "MY VOICE"),
        ("Day 30: The Lock Clicked Open—And I Wish It Stayed Shut", "There were stairs going down. They weren't leading to the street.", 55, "DAY 30"),
        ("Season 2 Teaser: Welcome to Building B", "From the roof, I saw twelve more towers with the same red lights.", 36, "BUILDING B"),
        ("Never Step Off the Carpet in Building B #Shorts", "The fluorescent tubes only flicker when you touch the bare concrete.", 44, "STAY ON PATH"),
        ("I Counted 42 Stairs Between Floors 6 and 7", "Standard floors only have twenty. Then I found a gray metal door.", 48, "FLOOR 6.5"),
        ("The Security Monitors Were Playing Yesterday's Sleep", "Except the timestamp on the corner said two hours from now.", 51, "LIVE TAPE"),
        ("When the Building PA Says Your Real Name at Midnight", "Rule #4 never appeared on the lobby wall. Until the lights died.", 46, "MIDNIGHT PA"),
    ],
    "haunted": [
        ("3 Rules to Survive Blackwood Manor After Midnight", "Rule #1: When the clock stops, kill every light immediately.", 44, "3 RULES"),
        ("Don't Blink in Front of the Attic Mirror #Shorts", "I blinked once. My reflection smiled half a second too late.", 40, "BLINK LAG"),
        ("I Found Footprints in the Attic Dust... On the Ceiling", "Brand new prints leading straight toward the hatch above my head.", 46, "LOOK UP"),
        ("The Grandfather Clock Stopped at 12:07 AM", "I checked my phone. It was 12:07 AM. Ten minutes later, still 12:07.", 48, "12:07 AM"),
        ("Why Did the Music Box Play Backward When I Turned Around?", "Nobody touched the wind-up key. The lid opened by itself.", 42, "MUSIC BOX"),
        ("There Was a Brick Wall in the Basement—Until Tonight", "Cold water was leaking through a brand new gap between the bricks.", 49, "BEHIND WALL"),
        ("I Read the Manor's Ledger. My Own Name Was Last.", "Written in fresh ink next to tonight's date.", 51, "MY NAME"),
        ("One Match Left in a Pitch-Black Hallway", "Every time the flame flickered, the silhouette stood two steps closer.", 45, "ONE MATCH"),
        ("5:59 AM Wouldn't Turn to 6:00 AM", "Sunrise was supposed to break the curse. The sky stayed pitch black.", 50, "STUCK 5:59"),
        ("I Shattered the Pendulum—and the Whispers Stopped", "Until I heard tapping from inside the hallway photograph.", 43, "IT'S STILL HERE"),
        ("Season 2 Teaser: The House Has a Twin Across the Lake", "The realtor never mentioned Blackwood Manor was built twice.", 34, "SEASON 2"),
        ("The Servants' Bell Rang After I Cut Every Wire", "Brass echoed down the hall while the snapped copper hung dead.", 45, "CUT WIRE"),
        ("Why Does the Twin Manor Have No Glass in Its Mirrors?", "I reached out to wipe the dust—and cold fingers stopped my wrist.", 49, "NO GLASS"),
        ("A Candle Was Burning Inside the Sunken Chapel", "Ten feet below the mist line, every pew had a fresh wooden date tag.", 47, "UNDERWATER"),
        ("Last Match Before the Bell Tolls Six AM", "One flicker left between breaking the mirror or becoming its portrait.", 43, "6:00 AM"),
    ],
    "island": [
        ("Never Follow a Green Blinking Light on an Uncharted Island", "My compass spun backward the moment I stepped off the wet sand.", 43, "NO COMPASS"),
        ("I Found My Own Footprints—From Tomorrow?", "They led out of the jungle, circled my tent, and vanished at the tide.", 47, "WHO WALKED?"),
        ("This Island Isn't Supposed to Have Concrete Bunkers", "Rusty steel doors carved straight into the cliff face with four locks.", 49, "FOUR LOCKS"),
        ("Rule #1 of the Island: Do NOT Chase the Red Flare", "The voice on the tape recorder warned us what uses light to hunt.", 45, "FAKE FLARE"),
        ("Glowing Spores in the Jungle? Hold Your Breath Immediately", "By the time you smell them, the trees start moving closer.", 41, "DON'T BREATHE"),
        ("I Played Tape #09 Inside the Abandoned Tent", "'If you're hearing this, check whether the sun moved today.'", 52, "TAPE #09"),
        ("Why Does the Island's Map Change Every 12 Hours?", "Two coastal pins literally drifted thirty miles east overnight.", 44, "IT MOVES"),
        ("I Found One Boat Key Inside the Flooded Bunker", "And a warning painted on the ceiling: 'LEAVE AT LOW TIDE.'", 46, "ONE KEY"),
        ("Something Scraped the Bottom of My Boat in Deep Water", "It wasn't a reef. The island doesn't have reefs.", 50, "UNDER HULL"),
        ("Every Boat Leaves at Night... And Washes Back Empty", "My flashlight caught twelve wooden hulls lined neatly along the shore.", 48, "EMPTY BOATS"),
        ("Season 2 Teaser: The Rescue Ship Had Zero Crew", "Its lights were bright, its engine warm, and the radio played Tape #10.", 37, "GHOST SHIP"),
        ("Why Every Lifeboat on the Ghost Ship Was Chained Shut", "Someone didn't want the crew leaving—or wanted us staying aboard.", 46, "CHAINED SHUT"),
        ("I Found a Lighthouse Pointing Straight Up From Underground", "A white beam cutting through the basalt reef from underneath the sea.", 50, "INVERTED BEAM"),
        ("The Captain's Logbook Listed Tomorrow's Storm Date", "Written in faded ink by someone who swore the compass froze north.", 48, "NEXT WEEK"),
        ("Pull the Beacon Lever and Wake Whatever Sleeps Below", "Stay invisible forever, or risk one chance at a real sunrise.", 42, "KILL BEACON"),
    ],
}


def _formats_for_day(day_idx: int, schedule_cfg: dict) -> List[str]:
    """Return ordered list of video formats scheduled for 0-based day_idx.

    Supports:
      - short_every_n_days / episode_every_n_days (with episode_start_day, 1-indexed)
      - Legacy fallback to weekly_cadence when interval keys are absent.
    """
    short_every = schedule_cfg.get("short_every_n_days")
    ep_every = schedule_cfg.get("episode_every_n_days")
    if short_every is not None or ep_every is not None:
        day_num = day_idx + 1
        ep_start = int(schedule_cfg.get("episode_start_day", 1))
        fmts: List[str] = []
        if ep_every and day_num >= ep_start and (day_num - ep_start) % int(ep_every) == 0:
            fmts.append("episode")
        if short_every and day_idx % int(short_every) == 0:
            fmts.append("short")
        return fmts
    return []


def build_schedule(config: dict) -> List[dict]:
    schedule_cfg = config["schedule"]
    start = dt.date.fromisoformat(schedule_cfg["start_date"])
    total_days = int(schedule_cfg["total_days"])
    cadence = schedule_cfg.get("weekly_cadence", {})
    series_order = ["zombie", "trapped", "haunted", "island"]
    series_meta = config["series"]

    ep_cursor = {s: 0 for s in series_order}
    sh_cursor = {s: 0 for s in series_order}
    ep_count = 0
    sh_count = 0
    items: List[dict] = []

    for day_idx in range(total_days):
        date_obj = start + dt.timedelta(days=day_idx)
        weekday = date_obj.strftime("%a")
        day_formats = _formats_for_day(day_idx, schedule_cfg)
        if not day_formats:
            day_formats = [cadence.get(weekday, "short")]

        for fmt in day_formats:
            # Rotate series cleanly for both episodes and shorts
            if fmt == "episode":
                series_key = series_order[ep_count % 4]
                idx = ep_cursor[series_key]
                if idx < len(EPISODE_SLOTS[series_key]):
                    ep = EPISODE_SLOTS[series_key][idx]
                    ep_cursor[series_key] += 1
                    ep_count += 1
                    slot_id = f"E{ep_count:02d}"
                    items.append(
                        {
                            "id": slot_id,
                            "day_number": day_idx + 1,
                            "week": (day_idx // 7) + 1,
                            "date": date_obj.isoformat(),
                            "weekday": weekday,
                            "upload_time": config["channel"]["default_episode_time"],
                            "format": "episode",
                            "series": series_key,
                            "series_name": series_meta[series_key]["name"],
                            "episode_number": ep["ep_num"],
                            "title": ep["title"],
                            "hook": ep["hook"],
                            "arc": ep["arc"],
                            "target_duration_sec": ep["target_sec"],
                            "target_duration_label": f"{ep['target_sec'] // 60}m {ep['target_sec'] % 60:02d}s",
                            "thumb_headline": ep["thumb_headline"],
                            "thumb_subline": ep["thumb_subline"],
                            "chapter_outline": ep["chapter_outline"],
                            "storyboard_path": f"storyboards/episodes/{slot_id}_{series_key}_ep{ep['ep_num']}.json",
                            "output_video": f"output/episodes/{slot_id}_{series_key}_ep{ep['ep_num']}.mp4",
                            "status": "planned",
                            "tags": [
                                "stickman horror",
                                "stickman survival",
                                series_meta[series_key]["short_label"].lower(),
                                "scary stories animated",
                                "horror animation",
                                "survival story",
                            ],
                        }
                    )
                    continue
                fmt = "short"

            series_key = series_order[sh_count % 4]
            idx = sh_cursor[series_key] % len(SHORTS_BANK[series_key])
            title, hook, target_sec, thumb_hl = SHORTS_BANK[series_key][idx]
            sh_cursor[series_key] += 1
            sh_count += 1
            slot_id = f"S{sh_count:02d}"
            items.append(
                {
                    "id": slot_id,
                    "day_number": day_idx + 1,
                    "week": (day_idx // 7) + 1,
                    "date": date_obj.isoformat(),
                    "weekday": weekday,
                    "upload_time": config["channel"]["default_short_time"],
                    "format": "short",
                    "series": series_key,
                    "series_name": series_meta[series_key]["name"],
                    "episode_number": (idx // 3) + 1,
                    "title": title,
                    "hook": hook,
                    "arc": f"High-retention vertical Short teasing {series_meta[series_key]['name']} Episode {(idx // 3) + 1}.",
                    "target_duration_sec": target_sec,
                    "target_duration_label": f"0m {target_sec:02d}s",
                    "thumb_headline": thumb_hl,
                    "thumb_subline": series_meta[series_key]["short_label"],
                    "chapter_outline": [],
                    "storyboard_path": f"storyboards/shorts/{slot_id}_{series_key}.json",
                    "output_video": f"output/shorts/{slot_id}_{series_key}.mp4",
                    "status": "planned",
                    "tags": [
                        "shorts",
                        "stickman horror",
                        "survival shorts",
                        series_meta[series_key]["short_label"].lower(),
                        "scary animation",
                        "horror twist",
                    ],
                }
            )

    return items


def write_outputs(items: List[dict], config: dict) -> None:
    sched_dir = ROOT / config["paths"]["schedule_dir"]
    sched_dir.mkdir(parents=True, exist_ok=True)

    json_path = sched_dir / "calendar_2months.json"
    summary = {
        "channel": config["channel"]["name"],
        "start_date": config["schedule"]["start_date"],
        "total_days": int(config["schedule"]["total_days"]),
        "total_videos": len(items),
        "total_shorts": sum(1 for x in items if x["format"] == "short"),
        "total_episodes": sum(1 for x in items if x["format"] == "episode"),
        "cadence": "1 Short daily + 1 Episode every alternate day"
        if config["schedule"].get("short_every_n_days") == 1
        and config["schedule"].get("episode_every_n_days") == 2
        else "custom",
        "series_counts": {
            k: sum(1 for x in items if x["series"] == k) for k in config["series"].keys()
        },
        "items": items,
    }
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    csv_path = sched_dir / "calendar_2months.csv"
    fieldnames = [
        "id",
        "day_number",
        "week",
        "date",
        "weekday",
        "upload_time",
        "format",
        "series",
        "series_name",
        "title",
        "target_duration_label",
        "thumb_headline",
        "hook",
        "storyboard_path",
        "output_video",
        "status",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in items:
            writer.writerow({k: row.get(k, "") for k in fieldnames})

    sc = summary["series_counts"]
    md_lines = [
        f"# 2-Month Content Schedule — {config['channel']['name']}",
        "",
        f"- **Start Date:** `{summary['start_date']}` ({summary['total_days']} days)",
        f"- **Cadence:** {summary['cadence']}",
        f"- **Total Videos:** **{len(items)}** (**{summary['total_shorts']} Shorts** 30–60s + **{summary['total_episodes']} Episodes** 5–10m)",
        f"- **Timezone:** `{config['channel']['default_upload_timezone']}` | Shorts: `{config['channel']['default_short_time']}` | Episodes: `{config['channel']['default_episode_time']}`",
        f"- **Series Mix:** Zombie (`{sc['zombie']}`) · 30 Days Trapped (`{sc['trapped']}`) · Haunted House (`{sc['haunted']}`) · Mysterious Island (`{sc['island']}`)",
        "",
    ]

    current_week = 0
    for idx, item in enumerate(items):
        if item["week"] != current_week:
            current_week = item["week"]
            md_lines.extend(
                [
                    f"## Week {current_week}",
                    "",
                    "| ID | Date | Day | Time | Format | Series | Title | Length | Status |",
                    "|---|---|---|---|---|---|---|---|---|",
                ]
            )
        badge = "EPISODE (16:9)" if item["format"] == "episode" else "Short (9:16)"
        md_lines.append(
            f"| `{item['id']}` | {item['date']} | {item['weekday']} | {item['upload_time']} | {badge} | {item['series']} | {item['title']} | {item['target_duration_label']} | `{item['status']}` |"
        )
        if idx == len(items) - 1 or items[idx + 1]["week"] != current_week:
            md_lines.append("")

    md_path = sched_dir / "calendar_2months.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    print(f"Generated {len(items)} scheduled items ({summary['total_shorts']} Shorts, {summary['total_episodes']} Episodes)")
    print(f"  JSON -> {json_path}")
    print(f"  CSV  -> {csv_path}")
    print(f"  MD   -> {md_path}")


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    items = build_schedule(config)
    write_outputs(items, config)


if __name__ == "__main__":
    main()
