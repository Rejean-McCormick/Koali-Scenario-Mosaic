# KSM 0.4.1 — Native catalog candidate (13 Worlds)

This is an additive candidate, not an installed universe. The 2026-12-14 SmartDump supplies the actual ethiKos v3 and Orgo scenario v1 validators. All data is fictional, including institutional recognition, medical episodes, legal occupancy authorization and viral statistics. No production data, secrets, or real minors' accounts are included.

## Contents
- `Konnaxion_Worlds/universes/koali-scenario-mosaic`: nested universe and 13 world packs, 58 fictional personas, 70 discussion topics, 140 scripted contributions. These are **ethiKos seed discussions**, not live Konnaxion activity histories. The imported dialogue depicts all narrative stages; it is not synchronized with Orgo checkpoints. No fake EkoH scores or attestations are seeded.
- `Orgo_Worlds/world-packs/ksm-*`: 13 native world packs, 70 checkpoints, 153 planned CREATE_TASK actions via distinct signal/workflow types. Each checkpoint is a separate review case; chronological gating, automatic assignment, actual task success, cross-system events and reallocation are not implemented by these fixtures. No student assignment, medical order, police order, real reservation or real notification is sent. The Orgo worker has to be running for actual execution.
- `mosaic-site.patch`: unchanged 0.4.0 editorial patch from the previous pack; do not reapply if already installed. `editorial-design.json`: original design (not an import schema). `qualification.json`: test counts and limitations.

## Read-only qualification (first)
In PS7, run `./Validate-Native.ps1` from this pack. Python 3.10+ and Node are required. The script verifies hashes and invokes the two local native validators; it does not start Django, write databases, call APIs, or copy files to repositories. Override `-Konnaxion` and `-Orgo` if paths differ. The Orgo planner reports intended operations, not execution results.

## Native staging, later, after review
The native catalogue location declared by Konnaxion local settings is the sibling `Konnaxion_Worlds/universes`. Orgo's bridge discovers `Orgo_Worlds/world-packs`. The provided subtrees are ready for controlled additive copying; do not overwrite existing keys or run global autoload with `--apply-new`. Check catalog and database collisions, backup, use a dedicated dev database and dedicated isolated Orgo organization. The target organization is intentionally unset. No runtime activation script is included; this avoids applying to an unintended organization or deploying all pending universes.

The documented Konnaxion `backend/tools/universe_autoload.py` without `--apply-new` reads the catalog and reports keys; it requires the configured local Django environment. After catalog staging and runtime preflight, use the exact version `0.4.1` and universe `koali-scenario-mosaic` for an explicit targeted `worlds_apply_universe`, not an all-catalog import. Promotion and Orgo API injection are separate operations, not a distributed transaction. Do not execute them until authorized and qualified.

## Remaining admission work
Use actual host loaders and test imports in a disposable PostgreSQL instance, verify isolation, confirm persona and content renderings, bind each Orgo organization explicitly, run worker and verify task creation/idempotency, then qualify actual offers, refusals, role binding, transitions, EkoH attribution, and cross-system contracts. Native integrations with Kristal, Kor, Roblox, speech in innu-aimun and institutional partners are still candidates. Legal references in the Jérémie seed are candidates for official-source and jurisdiction verification; the ten-minute agreement is not a legal exception. For children, use synthetic adult-supervised review only, no live accounts. Medical and linguistic content requires domain qualification.

No Django/PostgreSQL or active Orgo API was available in the sandbox. PS7 was not executed here. The Python schema and Node validator/plan and Orgo Worlds bridge were tested with the uploaded code.
