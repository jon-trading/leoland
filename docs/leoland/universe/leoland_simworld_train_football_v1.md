# Leoland Rail Manager + Football Simworld v1

## Core Vision
You are the Network Manager for Leoland's flagship rail system: the Leoland Mainline (31 stations) plus LSI suburban corridors.

Primary gameplay: design realistic timetables, allocate limited rolling stock (Classes 100/101/102/103/500), manage depots and turnarounds, balance capacity across shared infrastructure, respond to dynamic demand.

Integrated second pillar: national football leagues and club tables. Matchdays create passenger spikes at stadium-linked stations. Reliable rail access boosts attendance, club performance, regional belonging and civic mood. Poor connections create frustration that feeds back into rail politics and funding.

This is a classic systems sim with real substance: timetables and league tables are first-class objects. Player actions have traceable, multi-layered consequences.

## Why neurodiverse-friendly by design
- **Table-centric core loop**: Timetable grids, league tables, roster lists, performance logs, stock allocations — all sortable, filterable, exportable.
- **Explicit rules**: Every mechanic has documented formulas, capacity limits, and cause-effect (e.g. "8-car Class 103 on Stopping service during matchday at Seven Ways: +12% local mood, +4 on-time performance if turnaround < 8 min").
- **Predictable, calm progression**: Plan phase (edit services/timetables), Execute phase (sim turn with visible events), Review phase (updated tables + detailed logs). No sudden timers or sensory overload.
- **Deep but scannable data**: Full station list, consists, frequencies, depot tiers, SDO rules, dispatch sequences — all surfaced. Hyperfocus supported on one route or one club's season.
- **Transparent simulation**: Deterministic base + clearly seeded events. No hidden dice for core rail ops or league outcomes.
- **Substance over flash**: Realistic ops details (varied stopping patterns, efficient turnarounds, dynamic platforming at Leoland Central, 250 km/h limit) are playable constraints and levers.
- **Leo-friendly**: Leverages detailed core knowledge (this Mainline doc + future league tables) directly as game data. Contribution paths remain open.

Supports Leo's loves (trains + timetables + football + league tables) while staying accessible and rewarding for others who enjoy management sims with depth.

## How it builds on existing Leoland foundation
- Reuses `data/universe/leoland_country_seed_v1.yaml` (now with infrastructure.mainline), regions, clubs.
- Current "transport" institution and "transport_reliability" issue become central gameplay metrics.
- Clubs (Northhaven Mariners etc.) gain home grounds + station proximity.
- Existing scenarios become rail events (e.g. "matchday surge at Tact East") or mood events tied to league tables.
- Terminal prototype (`play.ts`) and mobile shell (`app/`) can evolve: timetable editor view + league standings panel.
- Leo contribution lanes (inbox yaml + workshop) now feed rail services, stock rosters, club rivalries.
- Mainline Core Knowledge is now the authoritative source for network data.

Football moves from "soft companion later" to integrated civic + economic layer inside the same sim. Rail is no longer background — it is the game.

## Network Data (from LeolandMainline-CoreKnowledgePro)
- Route: 31 stations (Leoland Central → ... → Tact Central).
- Service hierarchy: Express (6 tph, Class 100/500, 8-16 cars), InterCity (8 tph, Class 101), Regional Express (14 tph, Class 102), Stopping (18 tph, Class 103), LSI.
- Rolling stock: 5 classes, manufacturers, unit lengths 2-5 cars, max 4 units coupled.
- Infrastructure: depots (major/large/medium/small), LSI corridors (N/S/E + West Line), 250 km/h operating / 300 design, SDO, dynamic platforms at terminals.
- Ops philosophy: shared infrastructure, varied stopping patterns, short dwells, efficient terminus turnarounds, realistic (non-repeating) timetables.

## Football League Layer
- National league(s) anchored to the same geography.
- Clubs tied to regions + specific mainline or LSI stations (home ground access).
- Season produces league table (points, GD, form) that drives:
  - Matchday rail demand (spikes at linked stations).
  - Regional mood/belonging (via club success or rivalry outcomes).
  - Economic/ prestige effects (cup runs, European qualification affecting national mood).
- Player can influence indirectly (better rail = better fan access = club performance edge) or directly in later layers (sponsorship, special services).

## High-level Gameplay Loop (neurodiverse friendly)
1. **Planning (timetable focus)**: Edit service patterns, assign specific consists from fleet, set dwell/turnaround targets, plan extra matchday extras. Validation against capacity, depot availability, stock rosters.
2. **Execution**: Run a "day" or "period". Visible events: delays, matchday surges, weather, incidents. On-time %, load factors, revenue, incidents logged in tables.
3. **Review & Adjust**: League tables update. Regional stats (trust, belonging, unrest) shift based on rail quality + football outcomes. Drill into any station's service history or club's season.
4. **Longer arc**: Seasonal upgrades (new stock, depot expansions, platform works), policy on frequencies vs reliability, response to external (energy costs, EU rules).

Metrics tracked: on-time performance, passenger satisfaction by service type, fleet utilisation, regional access equity, club attendance via rail, overall legacy (stewardship of the network + cultural contribution via football).

## Data Model Sketch (to be implemented in seeds)
- Stations (31 + LSI stops) with platform count, depot tier, region link, club proximity.
- Services (templates per hierarchy + variants).
- Fleet (individual units or classes with availability).
- Timetable (per period: service -> stops -> times -> consist).
- Fixtures (football matches linked to dates + stations).
- LeagueTable (dynamic from sim results).

All YAML first. Player edits via UI or workshop-style tools.

## Next Steps for Substance
- Implement rail_network and football_league seeds (this pass).
- Extend engine to simulate basic timetable execution + matchday effects.
- Evolve app shell to show timetable grid + league table side-by-side.
- Add neurodiverse affordances: column pinning, saved views, export CSV, rule reference pane, undoable plan steps.
- Keep terminal prototype runnable for quick timetable tests.

This keeps the clean world-seed philosophy while giving the game real, lovable, deep substance that matches Leo's interests and plays to neurodiverse strengths: systems mastery, pattern recognition, table navigation, long-horizon planning.

Leoland Mainline is no longer just lore — it is the playable heart.
