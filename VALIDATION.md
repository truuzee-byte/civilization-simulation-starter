# v0.5 validation — living ecosystem and development

## Executed qualification

45/45 controlled regression tests passed (Python + Pygame headless observer). Reproduce with `python -m unittest discover -s tests -v`. The new tests exercise independent aspirations, local vision, physical construction choice, reported progress, voluntary expansion without starter resources, elapsed crop growth, gestation and deterministic checkpoint replay. Controlled cases do not establish natural emergence.

One natural seed (127), continuously 96,000 ticks, 480 ticks per simulation day. Both 100- and 200-day milestones completed. Initial 49 people, 292 animals. Every daily audit verified passable living-entity positions, finite aquifer conservation, excavation mass conservation, nonnegative tested depot/inventory balances, and bounded inherited traits. Both population identities reconciled exactly.

Wall time to day 200: 329.25 seconds, excluding final event compression.

| Observable | Day 100 | Day 200 |
|---|---:|---:|
| Residents alive | 14 | 4 |
| Cumulative human deaths | 35 | 45 |
| Human births | 0 | 0 |
| Animals alive | 61 | 60 |
| Cumulative animal deaths | 232 | 234 |
| Animal births | 1 | 2 |
| Animal conceptions | 9 | 16 |
| Living pregnant animals | 2 | 8 |
| Completed strategic objectives | 13 | 13 |
| Materials discovered (events) | 24 | 24 |
| Groundwater access sites | 41 | 52 |
| Groundwater draw transactions | 4283 | 7280 |
| Prototype objects made | 87 | 101 |
| Aspiration formations | 749 | 1028 |
| Aspiration reviews | 712 | 991 |
| Community visions | 49 | 63 |
| Vision reviews | 46 | 60 |
| Completed physical structures | 19 | 19 |
| Matured crops | 6 | 9 |
| Failed crops | 0 | 2 |
| Harvest events | 6 | 6 |
| Teaching events | 97 | 97 |
| Dependent care transfers | 133 | 158 |
| Accepted responsibilities | 211 | 242 |
| Research receipts | 306 | 324 |
| Expansion offers | 0 | 0 |
| Expansion acceptances | 0 | 0 |
| Human conceptions | 0 | 0 |
| Mean health (living residents) | 90.891 | 73.65 |
| Mean energy (living residents) | 94.362 | 24.954 |
| Mean hunger | 36.539 | 12.034 |
| Mean thirst | 39.926 | 29.74 |
| Living children | 1 | 1 |
| Children with lesson records | 1 | 1 |
| Active depot food | 2.042 | 0.0 |
| Active depot water | 0.06 | 0.0 |

## Natural wildlife

| Species | Initial | Day 100 | Day 200 |
|---|---:|---:|---:|
| deer | 70 | 21 | 20 |
| rabbit | 95 | 24 | 24 |
| goat | 36 | 4 | 4 |
| cow | 24 | 8 | 8 |
| horse | 34 | 4 | 4 |
| wolf | 24 | 0 | 0 |
| bear | 9 | 0 | 0 |

Day 200 human mortality: {'starvation/exposure': 17, 'dehydration': 25, 'killed by wolf': 3}. Animal mortality: {'predation': 78, 'human hunting': 7, 'starvation': 71, 'human defense': 3, 'dehydration': 73, 'exposure': 2}. Predators went extinct; wildlife reproduction and ecological stability are not demonstrated. No surviving domesticated animals or observed selective breeding.

## What developed

Communities produced 63 vision records and 1028 aspiration records, not that many unique residents or goals. By day 100, two communities prioritized food security and one knowledge; by day 200 two active communities had housing visions. The 19 structures included eight shelters, six farms, two storage structures and three campfires; 13 strategic objectives completed through physical evidence. Natural voluntary expansion did **not** occur. No human conception or birth occurred. The 270-day pregnancy model also cannot demonstrate conception-to-birth over a 200-day window. One child reached day 200 with lesson records, not proof of independent learned mastery.

Actual crop maturity elapsed days: 46.5, 42.3, 40.2, 78.1, 34.4, 34.4, 74.9, 86.0, 88.5. The 30 effective growth days are a threshold in fictional model conditions; time to maturity varied. Two failures occurred. Only six harvest events were verified despite nine maturity events. Weather values for each settlement at milestones appear in the JSON reports, and are modeled, not measurements of Earth.

Actual discovered materials: clay, coal, ore_copper, sand, soil. Copper ore discovery does not prove metallurgy. Groundwater draws are transactions, not wells or distinct people.

## Comparison and limitations

Earlier seed-127 variants: the first collapsed by day 17; the corrected pre-ambition variant ended at day 200 with 3 residents, 55 animals, 0 human births. The current run ended with 4 residents and 60 animals; multiple changes were made (including agriculture and reproduction), so this is not a controlled attribution of improvement to ambition. The current run ended with zero active food and water reserves, low average energy, no births and continuing death. No sustainable civilization claim. The 270-day calendar, model weather, biological parameters, physical geography, limited goal catalog and child behavior are abstractions. The next task is diagnose winter mortality, access to surplus and biological reproduction, then run more seeds and generations. No Unreal packaging is claimed.

## Evidence and reproduction

The private downloadable evidence package contains the actual compressed runtime checkpoints, full event ledger, per-ten-day summaries, test output and rendered observer frames. The public repository contains source, qualification scripts, root-level qualification-*.json summaries, the controlled-test transcript and representative screenshots; regenerate the full evidence with `python tests/run_long_ecosystem.py --seed 127 --days 100 200` then `python tests/capture_long_run.py`. The previous baseline reports are retained in the evidence package.

- Day 100, tick 48000, checkpoint SHA-256: `c7845af86d326a691871071e4f9f7ad1ca8e58a03a3a563342ee7f3959a14b7d`.
- Day 200, tick 96000, checkpoint SHA-256: `0d36fb661be9ebf77a72ff40cb50fd53c2ffc904e5452425e506d7d4deb8b853`.
- Event ledger contains 476,582 records (gzip SHA-256: `b796700b92b1d4982352a68a6ff3b15b0c783089a2ace696928c3b2bb233bf31`).
