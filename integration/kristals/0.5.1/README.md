# KSM 0.5.1 — terminology revision (private candidate)

Klinik and Pathos replace the former application label in the health continuity
world and the systems list in the hospital operations world. The native state
identities, domain contracts, knowledge references, actors, topics, review
steps, and task references are preserved. The collection and child revision
fields are advanced together because the existing reader requires a common
revision. New content commitments were produced by the Authoring Kit.

Do not overwrite a 0.5.0 release, registered seed, campaign, native organization
or execution receipt. The new candidate is not an operational migration.

## Read-only verification

    python check_site.py

    python project_all.py --framework <Kristal-Framework> --knowledge-root <kristal-public> --konnaxion <Konnaxion> --orgo <Orgo> --output <new-directory>

The second command re-verifies the exact hosted reference bytes before
generating the two native projections via their own adapters. It must fail
if a source is missing or has changed. Do not stage the preview accompanying
the delivery; use only this command's newly verified output after review.

## Reproduction

    python author.py --previous ../0.5.0 --kit <Kristal-Authoring-Kit> --output <new-directory>

The previous revision's 71 source pins must match. The original versioned
source remains unchanged. Compilation and structural validation are not
clinical qualification or runtime authorization.
