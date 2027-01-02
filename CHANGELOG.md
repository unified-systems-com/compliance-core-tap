# Changelog

## [0.10.2](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.10.1...v0.10.2) (2027-01-02)


### Bug Fixes

* require tap 0.10.0 ([c46b60c](https://github.com/unified-systems-com/compliance-core-tap/commit/c46b60cf35f696295694a0c5ac00b1c0c999b10e))
* require tap 0.10.0 ([35032fd](https://github.com/unified-systems-com/compliance-core-tap/commit/35032fd73bf1586e6e95d58577d3ca64e401511a))

## [0.10.1](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.10.0...v0.10.1) (2027-01-01)


### Features

* a cwes_source field says where a vulnerability's CWE list came from ([ed056ea](https://github.com/unified-systems-com/compliance-core-tap/commit/ed056ea6836308d623aab7a1411d97962a828cf9))
* a cwes_source field says where a vulnerability's CWE list came from ([bac69ec](https://github.com/unified-systems-com/compliance-core-tap/commit/bac69ec79834e39a9b16ae892383d9be1f47a15e))

## [0.10.0](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.12...v0.10.0) (2026-12-31)


### ⚠ BREAKING CHANGES

* requires tap 0.10; tap 0.9 and earlier are no longer supported.

### Features

* declare at_most_one_live_per_source on every edge type ([791bea3](https://github.com/unified-systems-com/compliance-core-tap/commit/791bea334d912e2b7ab605cc195021b5c15e3e15))
* index every history table by subject and history key ([d132401](https://github.com/unified-systems-com/compliance-core-tap/commit/d1324019848aa4926cc9a91d1e05e62cee99c1b9))


### Bug Fixes

* **boot:** state install.offline in the CI record ([a13e999](https://github.com/unified-systems-com/compliance-core-tap/commit/a13e99984d70a165ef199cbe3c3efbcd3450bd80))
* run on tap 0.10 ([28a805f](https://github.com/unified-systems-com/compliance-core-tap/commit/28a805f73f5e166e951afa79cc49f80ee4e90e19))

## [0.9.12](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.11...v0.9.12) (2026-12-28)


### Features

* recommendations, recommendation sets, and pages to view them ([#158](https://github.com/unified-systems-com/compliance-core-tap/issues/158)) ([8077212](https://github.com/unified-systems-com/compliance-core-tap/commit/807721250406f3346df9f6dc1817cca46cc36d07))

## [0.9.11](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.10...v0.9.11) (2026-12-28)


### Features

* a rating may be scoped to the product it rates (SCOPED_TO_COMPLIANCE_RATED_PRODUCT) ([#155](https://github.com/unified-systems-com/compliance-core-tap/issues/155)) ([46c4922](https://github.com/unified-systems-com/compliance-core-tap/commit/46c492283f22ad03db710469630581fdcded1e55))

## [0.9.10](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.9...v0.9.10) (2026-12-18)


### Features

* an exception register and an exception profile page ([#150](https://github.com/unified-systems-com/compliance-core-tap/issues/150)) ([1c63057](https://github.com/unified-systems-com/compliance-core-tap/commit/1c6305750417d47b3486553da27648f5605d96da))

## [0.9.9](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.8...v0.9.9) (2026-12-17)


### Features

* a VEX statement can carry the binary package names its source lists (binary_packages) ([b6f49db](https://github.com/unified-systems-com/compliance-core-tap/commit/b6f49dba0030b9ab32eca3995bfa025861ae6c43))
* a VEX statement can carry the binary package names its source lists (binary_packages) ([c176686](https://github.com/unified-systems-com/compliance-core-tap/commit/c176686e063950c7b787e98fec8a5ef156a9b269))

## [0.9.8](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.7...v0.9.8) (2026-12-16)


### Bug Fixes

* raise the tap floor to v0.8.0 (tap[#1760](https://github.com/unified-systems-com/compliance-core-tap/issues/1760)) ([94fcc10](https://github.com/unified-systems-com/compliance-core-tap/commit/94fcc10897976f07d18bafe3a5b871de0d7158a7))
* raise the tap floor to v0.8.0 (tap[#1760](https://github.com/unified-systems-com/compliance-core-tap/issues/1760)) ([bbdf65a](https://github.com/unified-systems-com/compliance-core-tap/commit/bbdf65a24a8cc980cdc7d5c405ed3ae6fb60cd02))

## [0.9.7](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.6...v0.9.7) (2026-12-13)


### Features

* a withdrawn finding says when it was withdrawn (withdrawn_at) ([17094b0](https://github.com/unified-systems-com/compliance-core-tap/commit/17094b0d3144a9d536fd9de67f348a91c36e51d2))
* a withdrawn finding says when it was withdrawn (withdrawn_at) ([98e0c57](https://github.com/unified-systems-com/compliance-core-tap/commit/98e0c57c8bbafc0076f6262a5b899317d546749a))

## [0.9.6](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.5...v0.9.6) (2026-12-11)


### Features

* finding status "withdrawn" and its withdrawal_reason ([1600cec](https://github.com/unified-systems-com/compliance-core-tap/commit/1600cec82f9847ec478cfde26b50f9f05c258156))
* finding status "withdrawn" and its withdrawal_reason ([271d43c](https://github.com/unified-systems-com/compliance-core-tap/commit/271d43c77f9bc9d0c2b9c056468a8f566e3f51db))

## [0.9.5](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.4...v0.9.5) (2026-12-11)


### Features

* an issuer's own vulnerability rating, one node per issuer ([f261b32](https://github.com/unified-systems-com/compliance-core-tap/commit/f261b32eaac4af1d8522048782d69bd8a49c8f6b))
* an issuer's own vulnerability rating, one node per issuer ([65b8186](https://github.com/unified-systems-com/compliance-core-tap/commit/65b818677f26183e78aff8b23071ce9855bb94af))


### Bug Fixes

* store the issuer's rating values unbounded ([48a1823](https://github.com/unified-systems-com/compliance-core-tap/commit/48a1823a8dc4cd1a386bd14364c91f89b55fc131))


### Documentation

* **vex:** a source with no statement id keys on the claim ([e48942d](https://github.com/unified-systems-com/compliance-core-tap/commit/e48942dbdae575bbc23c413f6e21c43f43e8be2f))
* **vex:** a source with no statement id keys on the claim ([71cb7f0](https://github.com/unified-systems-com/compliance-core-tap/commit/71cb7f063aca54cd98ff818a2863ffda700e25eb))

## [0.9.4](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.3...v0.9.4) (2026-12-10)


### Features

* declare FOUND_ON_COMPLIANCE_TARGET, finding -&gt; where it was found (SAV-1) ([bf73c74](https://github.com/unified-systems-com/compliance-core-tap/commit/bf73c7419f82695a7398c39e9237eede014418df))
* declare FOUND_ON_COMPLIANCE_TARGET, finding -&gt; where it was found (SAV-1) ([7f90dd6](https://github.com/unified-systems-com/compliance-core-tap/commit/7f90dd6d585bb02be4e1ff59a50a0b85a060058b))
* specify and test FOUND_ON_COMPLIANCE_TARGET (SAV-1) ([36f46fc](https://github.com/unified-systems-com/compliance-core-tap/commit/36f46fc1f3c18cd3e74fddd49210bf8e6209439a))


### Bug Fixes

* refuse properties on FOUND_ON_COMPLIANCE_TARGET with a closed empty schema ([5ec08b0](https://github.com/unified-systems-com/compliance-core-tap/commit/5ec08b0680936466d0c9fbaaef072ebcdad34c64))

## [0.9.3](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.2...v0.9.3) (2026-12-07)


### Bug Fixes

* raise the tap floor to v0.7.1 with the boot-record identity block (tap[#1760](https://github.com/unified-systems-com/compliance-core-tap/issues/1760)) ([681489f](https://github.com/unified-systems-com/compliance-core-tap/commit/681489f0efa953adfcf1361831d8cc8bd3ef51ec))
* raise the tap floor to v0.7.1 with the boot-record identity block (tap[#1760](https://github.com/unified-systems-com/compliance-core-tap/issues/1760)) ([a16d0db](https://github.com/unified-systems-com/compliance-core-tap/commit/a16d0db67a915c086311c46311d4d9032461f57f))

## [0.9.2](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.1...v0.9.2) (2026-12-05)


### Features

* neutral VEX statement type (compliance_vex_statement) ([#121](https://github.com/unified-systems-com/compliance-core-tap/issues/121)) ([4797c53](https://github.com/unified-systems-com/compliance-core-tap/commit/4797c5348f2fe8e0dd9a8711c3271790d85cfaa7))

## [0.9.1](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.9.0...v0.9.1) (2026-12-03)


### Features

* cut over the search snapshot collector to the run report (tap[#1447](https://github.com/unified-systems-com/compliance-core-tap/issues/1447)) ([f329ba7](https://github.com/unified-systems-com/compliance-core-tap/commit/f329ba7974afedd4f2144a8331f8f43e7d6da999))
* cut over to the run report (tap[#1447](https://github.com/unified-systems-com/compliance-core-tap/issues/1447)) ([5be5380](https://github.com/unified-systems-com/compliance-core-tap/commit/5be5380d4a9ed1e58926210a5046372848a7140e))
* require core v0.6.4, the run report's release ([cc7b9fb](https://github.com/unified-systems-com/compliance-core-tap/commit/cc7b9fb42de1607cb520d2c4ad422f562826e1e7))


### Documentation

* **ci:** the plugin-ci pin comment names v0.6.4 ([af28284](https://github.com/unified-systems-com/compliance-core-tap/commit/af282840953ee3eecc0f124c6e336537340f5f15))

## [0.9.0](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.16...v0.9.0) (2026-11-29)


### ⚠ BREAKING CHANGES

* needs TAP >= 0.6.0; a database holding the pre-reset chain must be reloaded. A subclass of SearchSnapshotCollector needs its plugin to seed its run configuration, and a Schedule for it must target that configuration.

### Features

* reset to one 0001_baseline at the TAP 0.6.0 floor ([8bd134b](https://github.com/unified-systems-com/compliance-core-tap/commit/8bd134b1a539606d65401d20462c61d9c67b21c9))


### Bug Fixes

* exclude generated migrations from Sonar duplication detection ([ee02e25](https://github.com/unified-systems-com/compliance-core-tap/commit/ee02e25a96118a9633c9804d8c851a412e029e78))

## [0.8.16](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.15...v0.8.16) (2026-11-25)


### Bug Fixes

* ship the history event-time migration on the tap v0.5.0 floor ([dc62402](https://github.com/unified-systems-com/compliance-core-tap/commit/dc624020c782103fd7008fcee5715a41e8af73d8))
* ship the history event-time migration on the tap v0.5.0 floor ([37a93ae](https://github.com/unified-systems-com/compliance-core-tap/commit/37a93ae5e06b1a805e6bf920d09b07f36ab0ca40))

## [0.8.15](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.14...v0.8.15) (2026-11-25)


### Bug Fixes

* **grift:** write the format "1" header from core's build_header in the search snapshot collector ([614a26f](https://github.com/unified-systems-com/compliance-core-tap/commit/614a26f4a7f9c2466f1c403e15429314025b39d5))
* **grift:** write the format "1" header from core's build_header in the search snapshot collector ([a00fa7f](https://github.com/unified-systems-com/compliance-core-tap/commit/a00fa7f4b95047edcde1656d6d226b78fbf30484))

## [0.8.14](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.13...v0.8.14) (2026-11-24)


### Features

* declare event time for compliance_core models (tap v0.4.7) ([38e5949](https://github.com/unified-systems-com/compliance-core-tap/commit/38e59493e2d99985969cb38f4df190f2f125b7c9))
* declare event time for compliance_core models (tap v0.4.7) ([a868603](https://github.com/unified-systems-com/compliance-core-tap/commit/a8686036e5a37966187f4743f74dbc99c24ba6f0))
* one CVSS slot on compliance_vulnerability, filled when any field is set (Q157) ([16d9ed2](https://github.com/unified-systems-com/compliance-core-tap/commit/16d9ed207e8736ab86235486d95a254c628b33c6))
* one CVSS slot on compliance_vulnerability, filled when any field is set (Q157) ([1d3201c](https://github.com/unified-systems-com/compliance-core-tap/commit/1d3201c17cf1a66128ac80f43e8d902146c0f3f3))
* tap v0.4.9 — spine copies migration, format "1" documents ([801ed43](https://github.com/unified-systems-com/compliance-core-tap/commit/801ed433ab774710cee04d1db6fb543f17c50948))
* tap v0.4.9 — spine copies migration, format "1" documents ([3dce65c](https://github.com/unified-systems-com/compliance-core-tap/commit/3dce65c650e20166c1540b67abc5186b190b7731))


### Bug Fixes

* compliance_scan_run declares no event time (owner ruling Q48c) ([9ac84f6](https://github.com/unified-systems-com/compliance-core-tap/commit/9ac84f66c34e08838372c599022ef847b7b6be13))
* drop committed bytecode and ignore it ([95632c4](https://github.com/unified-systems-com/compliance-core-tap/commit/95632c40c4e3d0c1b61b2513ef0ccd398f09a4be))

## [0.8.13](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.12...v0.8.13) (2026-11-18)


### Bug Fixes

* **edges:** CARRIES_COMPLIANCE_FINDING written twice is one edge ([37ad5d0](https://github.com/unified-systems-com/compliance-core-tap/commit/37ad5d08407757d63c4a858736aaf285f6daaca2))
* **edges:** CARRIES_COMPLIANCE_FINDING written twice is one edge ([332145f](https://github.com/unified-systems-com/compliance-core-tap/commit/332145f16385aefeb98e31438645ae4e27b47ccb)), refs [#91](https://github.com/unified-systems-com/compliance-core-tap/issues/91)

## [0.8.12](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.11...v0.8.12) (2026-11-16)


### Features

* declare Dimension nodes for this plugin's dimension keys ([#87](https://github.com/unified-systems-com/compliance-core-tap/issues/87)) ([420ebb9](https://github.com/unified-systems-com/compliance-core-tap/commit/420ebb9ccd15b00438bf708bf18687ddc7a3054e))


### Bug Fixes

* **searches:** read stored dimensions by name on either storage shape ([93a0fa7](https://github.com/unified-systems-com/compliance-core-tap/commit/93a0fa723ef175547c8b46baffb2762ee768ddf9))
* **searches:** read stored dimensions by name on either storage shape ([0c1b5a7](https://github.com/unified-systems-com/compliance-core-tap/commit/0c1b5a79308d2836d12e305d3dfbf883d052b07d))

## [0.8.11](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.10...v0.8.11) (2026-10-29)


### Features

* **search:** dimension-mapping-totals-set, several summaries' totals in one row ([#81](https://github.com/unified-systems-com/compliance-core-tap/issues/81)) ([dba77a8](https://github.com/unified-systems-com/compliance-core-tap/commit/dba77a872cc17a78a7c13bb89769807ca1ccf834))


### Bug Fixes

* **report:** the report panel follows the dark theme ([#80](https://github.com/unified-systems-com/compliance-core-tap/issues/80)) ([d4c514f](https://github.com/unified-systems-com/compliance-core-tap/commit/d4c514f1de107d7a2f9ecded8a2c10dd33d6d233))

## [0.8.10](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.9...v0.8.10) (2026-10-22)


### Features

* **compliance_core:** the report panel type ([521b834](https://github.com/unified-systems-com/compliance-core-tap/commit/521b834a511d26570d8d11c5d7648a617b029470))
* **compliance_core:** the report panel type ([55b80b9](https://github.com/unified-systems-com/compliance-core-tap/commit/55b80b95fddcb2741ea087dd11b7017dd97051b3))


### Bug Fixes

* **compliance_core:** a failed trend Search reads Not observed, not No data yet ([3ee510c](https://github.com/unified-systems-com/compliance-core-tap/commit/3ee510cd480684364335d630b4c91b20665b5015))
* **compliance_core:** report panel review fixes ([530be4e](https://github.com/unified-systems-com/compliance-core-tap/commit/530be4e8648b4a588e8cb8f363d8929511d22767))


### Documentation

* **spec:** the report panel type ([b3985f2](https://github.com/unified-systems-com/compliance-core-tap/commit/b3985f236720c838e6703082711dee3a477c864c))
* **spec:** the report panel, a plain print-ready report drawn from Searches ([89f0d5a](https://github.com/unified-systems-com/compliance-core-tap/commit/89f0d5aa9388e9f34f1f323b1caac4162827a76a))

## [0.8.9](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.8...v0.8.9) (2026-10-21)


### Features

* **compliance_core:** dimension-mapping-totals and the shared coverage calculation ([00abe64](https://github.com/unified-systems-com/compliance-core-tap/commit/00abe64cebfacd87c5c3cef2c2c4707091612069))
* **compliance_core:** dimension-mapping-totals and the shared coverage calculation ([3e34238](https://github.com/unified-systems-com/compliance-core-tap/commit/3e3423891699d8e632b8dad67105be3f9eb1f365))


### Bug Fixes

* **compliance_core:** keep the except tuple parenthesized in the totals runner ([5c8a8dd](https://github.com/unified-systems-com/compliance-core-tap/commit/5c8a8dd69b32a57610ed37245ac021913d06209f))
* **compliance_core:** pass layer to the summary; check coverage.py's imports statically ([39fd736](https://github.com/unified-systems-com/compliance-core-tap/commit/39fd73627d3003523cd11caa9780c4c6160c1819))


### Documentation

* **spec:** dimension-mapping-totals, the live coverage totals a card reads ([aa13c61](https://github.com/unified-systems-com/compliance-core-tap/commit/aa13c6127fc88d6269868e2937ad98992e341967))

## [0.8.8](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.7...v0.8.8) (2026-10-21)


### Features

* **compliance_core:** grouped dimension mapping and the search-snapshot-series runner ([301af3d](https://github.com/unified-systems-com/compliance-core-tap/commit/301af3d7a4ea348e125ba0e56a95471130cbc1b9))
* **compliance_core:** grouped dimension mapping and the search-snapshot-series runner ([bf5ebd4](https://github.com/unified-systems-com/compliance-core-tap/commit/bf5ebd44009e3b7a700dc5078cd30128688a1e7b))
* **compliance_core:** retire COVERS_COMPLIANCE_FINDING rows whose source is an exception ([accb2f6](https://github.com/unified-systems-com/compliance-core-tap/commit/accb2f665660e80c386b73b3bd5b72c1b6ac4be3))
* **compliance_core:** retire COVERS_COMPLIANCE_FINDING rows whose source is an exception ([1cde87c](https://github.com/unified-systems-com/compliance-core-tap/commit/1cde87c2693f7ff97f656a8d13fc9ced6910115f))
* fix_state on CONCERNS_COMPLIANCE_VULNERABILITY ([758a5f1](https://github.com/unified-systems-com/compliance-core-tap/commit/758a5f1bd4cb9d6e781bf08171cac1102b4d0e71))
* fix_state on CONCERNS_COMPLIANCE_VULNERABILITY [via grype-tap] ([3505790](https://github.com/unified-systems-com/compliance-core-tap/commit/3505790f22445f32d12dfd60c18a73664fada0ef))


### Bug Fixes

* **compliance_core:** group by an exact JSON key; the entities runner warns of types with no rule ([8b2c2d9](https://github.com/unified-systems-com/compliance-core-tap/commit/8b2c2d98e79236af26193a03927976b9a1169fc6))
* **compliance_core:** tighten grouped mapping and the snapshot series reader ([fef384a](https://github.com/unified-systems-com/compliance-core-tap/commit/fef384a32e47b9fe7c6357e4c94708d45bc0a504))


### Documentation

* **spec:** fix_state on CONCERNS_COMPLIANCE_VULNERABILITY ([a441c61](https://github.com/unified-systems-com/compliance-core-tap/commit/a441c61981fa62295ffcf2be6b6123a75867cc28))
* **spec:** grouped dimension mapping and the snapshot series reader ([fe772b5](https://github.com/unified-systems-com/compliance-core-tap/commit/fe772b52bb496abd79fed6ca2bd23abc4fcfb3ce))
* **spec:** grouped dimension mapping and the snapshot series reader ([f7444d0](https://github.com/unified-systems-com/compliance-core-tap/commit/f7444d03e8737100b29e39378f54c8c083f3624d))

## [0.8.7](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.6...v0.8.7) (2026-10-20)


### Features

* **compliance_core:** compliance_search_snapshot, CAPTURES_SEARCH and the SearchSnapshotCollector base ([562a9ec](https://github.com/unified-systems-com/compliance-core-tap/commit/562a9ecace96bb3b471079fe5cd22a424c196aa2))
* **compliance_core:** compliance_search_snapshot, CAPTURES_SEARCH and the SearchSnapshotCollector base ([a9c447d](https://github.com/unified-systems-com/compliance-core-tap/commit/a9c447d79bc9734d2c061b4507ff2da2f55f7b00))
* **compliance_core:** dimension-mapping-summary and dimension-mapping-entities Search runners ([1064d09](https://github.com/unified-systems-com/compliance-core-tap/commit/1064d0918d3b1afc16cdf2f797db0a3183c63b58))
* **compliance_core:** dimension-mapping-summary and dimension-mapping-entities Search runners ([b9be7fb](https://github.com/unified-systems-com/compliance-core-tap/commit/b9be7fb8041e87214478af79e6b68cba8e927f39))


### Bug Fixes

* **compliance_core:** bound the mapping entities runner's memory by max_entities ([54124b7](https://github.com/unified-systems-com/compliance-core-tap/commit/54124b7ec03bf41ca5c6cb66c70999766506574b))
* **compliance_core:** bound the mapping's string lengths; build allowed_text once per row ([5b05c1b](https://github.com/unified-systems-com/compliance-core-tap/commit/5b05c1b55aa5c1cacf52f7da4992015ddc09ca66))
* **compliance_core:** refuse a Search named twice; keep a snapshot's display name within 255 ([2b52c14](https://github.com/unified-systems-com/compliance-core-tap/commit/2b52c148513e09258471a3e6d97091919ca8c9da))


### Documentation

* **spec:** compliance_search_snapshot and the SearchSnapshotCollector base class ([9d9d533](https://github.com/unified-systems-com/compliance-core-tap/commit/9d9d5333241614518e0ea81e93c9985011b2daf1))

## [0.8.6](https://github.com/unified-systems-com/compliance-core-tap/compare/v0.8.5...v0.8.6) (2026-10-20)


### Features

* **compliance_core:** finding-exception-coverage and exceptions-due-review Search runners (PR B) ([db57d45](https://github.com/unified-systems-com/compliance-core-tap/commit/db57d45dc3cfd913b174db79c887f39183a5810a))
* **compliance_core:** finding-exception-coverage and exceptions-due-review Search runners (PR B) ([a277799](https://github.com/unified-systems-com/compliance-core-tap/commit/a2777990c8307a0da32a84808273055fe1610353))


### Bug Fixes

* **compliance_core:** build the test cases in a loop, not as a bare tuple expression ([123d060](https://github.com/unified-systems-com/compliance-core-tap/commit/123d0606dd2a60a0747d88610f988f79aaf66046))
* **compliance_core:** coverage needs at least one anchor whatever anchor_count says; drop assert ([ac5c086](https://github.com/unified-systems-com/compliance-core-tap/commit/ac5c086469974ad3c33f93d2553452046356cb1a))
* **release:** set the release-please manifest to the released version, 0.8.5 ([ad9072f](https://github.com/unified-systems-com/compliance-core-tap/commit/ad9072fcad61cb29f3a2962915dd0b9ed275c0f4))
* **release:** set the release-please manifest to the released version, 0.8.5 ([43cdae8](https://github.com/unified-systems-com/compliance-core-tap/commit/43cdae83041a535b0f136fb229cdcdf1e29f4908))
