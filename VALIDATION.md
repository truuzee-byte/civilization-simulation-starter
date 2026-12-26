# Release smoke-test record

Date: December 26, 2026. Python 3.12, Pygame 2.6.1, Linux, dummy SDL video/audio drivers.

The exact original simulation source was copied into a runnable Python file; no simulation logic was changed. Syntax parsing passed. The source initialized its own Pygame display surface and generated the world. Each fixed seed advanced 120 updates and rendered at the initial state and at 30-tick intervals. A separate run captured the real seed-42 frame at tick 120.

| Seed | Start population | End population | Start animals | End animals | Start settlements | End settlements | Status |
|---:|---:|---:|---:|---:|---:|---:|---|
| 7 | 49 | 42 | 292 | 286 | 0 | 3 | PASS |
| 42 | 49 | 49 | 292 | 284 | 0 | 3 | PASS |
| 127 | 49 | 49 | 292 | 286 | 0 | 3 | PASS |

Reproduce with `python tests/smoke_test.py`. Recorded output: `tests/smoke_results.json`.

Scope: this establishes startup, short simulation progression, settlement formation and actual 2D rendering in the tested environment. Interactive input, long-running stability, all individual mechanics, performance and behavior on other operating systems are not qualified.
