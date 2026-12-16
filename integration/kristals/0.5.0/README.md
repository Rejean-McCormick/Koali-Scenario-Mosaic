# KSM Kristals 0.5.0 — private candidate
One ARK-02 federation, 13 separately identified v9 Kristals, 14 native states and 14 logical artifacts authored using the supplied Authoring Kit 4.0.0-draft.4. Arketype 1.6.0 labels are descriptive. The two KSM logical contracts are local domain candidates, not normative Framework/Arketype changes. No v11 migration. Each child owns a synthetic scenario blueprint, not external knowledge, user identities, clinical/legal decisions or runtime work.

## Read path
Read the federation state + artifact, check its state commitment and exact child references, read each native child state+artifact, validate its domain contract and compare authoring source to built payload, verify external hosted surface bytes against exact state and surface commitments using the existing pinned Kristal Framework CLI. A private candidate integrity check is not signature, fact verification, authorization or publication. Hosted sources stay in their independent repository. No copy/merge of knowledge graphs is performed. 12 distinct verified source surfaces contribute 17 contextual links; EkoH's specific independent dossier, actual Math Atlas proof, medical clinical source, and Innu language resources are not substituted.

Native inputs are immutable candidate sources. Each checkpoint contains topic, attributed synthetic contributions, reference material and review tasks. Konnaxion's adapter projects actors, identity-only persona profiles, topics, arguments and contextual references to ethiKos v3 and private World/Universe packs. Orgo's adapter creates its own workflow/Signal review plan using existing validate and plan commands. Site view is the bilingual editorial part of each state, identical in meaning to 5.1.0. One change to editorial content requires a reviewed new revision and re-derived projections, never editing generated JSON as source. Operational Case/Task, live discussions and scores remain owned by their native systems. No runtime dynamic sync or assignment.

## Local use after installation
From this directory, with the checked-out owner repos:

    python .\project_all.py --framework C:\mycode\Kristal\Kristal-Framework --knowledge-root C:\mycode\Kristal\kristal-public --konnaxion C:\mycode\Konnaxion\Konnaxion --orgo C:\mycode\Orgo\Orgo --output .\generated-replay
    python .\Test-Projection.py --framework C:\mycode\Kristal\Kristal-Framework --knowledge-root C:\mycode\Kristal\kristal-public

Output must be a new directory. Changed Framework source or public surfaces fail closed; review and re-author a version rather than editing pins. Installer builds generated/ and validates it before copying source/adapters. check_site.py supports regular Mosaic build without requiring other repositories; it checks shipped pin bytes and site projection, NOT host/runtime qualification. Old native 0.4.1 candidate and historical corpora remain untouched.

## Stage (only if approved; still no DB writes)

    python .\Stage-WorldPacks.py --konnaxion-worlds C:\mycode\Konnaxion\Konnaxion_Worlds --orgo-worlds C:\mycode\Orgo\Orgo_Worlds

Refuses any existing target World pack or Universe directory, including earlier Mosaic version. Review and archive existing candidate source separately; never delete active releases. No DB registration, build, promotion, injection or account creation. Future Konnaxion WorldRelease build requires actual configured host and approval; Orgo actual run requires a dedicated test organization, correct API and worker. Not included in local qualification.

## Reproduction (new output)

    python .\author.py --baseline ..\..\native\0.4.1 --kit C:\mycode\Kristal\Kristal-Authoring-Kit --arketype C:\mycode\Kristal\Arketype\arketype --public C:\mycode\Kristal\kristal-public --framework C:\mycode\Kristal\Kristal-Framework --output .\reproduction

The authoring tool verifies the baseline manifest and hosted references, calls the Kit's init/classify/register-artifact/add-reference/build-v9/check; no publication or activation. Exact distribution built with supplied snapshot is local candidate.
