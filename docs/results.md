# Comparison index

Each project name links to the raw readings. Each paired cell shows the
reference → trial median. An em dash means the corresponding measurement is
unavailable. Observed upstream editions can have different roots. Checked
controls do not supply a release package. The [protocol](measurements.md)
explains the design, thresholds, failed attempts and limitations.

The first comparison of the three held-out projects is the primary result.
Rechecks, validation, extra tools and exploratory files have separate rows.
Each timed phase runs in its own process, except that kernel replay is
measured inside the Lean process. Timing components overlap.

## Coverage and decisions

### GRH

| Project | Run and method | Readings per side¹ | Changed bodies in trial | Outcome |
| --- | --- | ---: | ---: | --- |
| [GRH GaloisDefs](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 3 | — | Observed |
| [GRH LineBundles](../results/geometry/grh-ext.json) | Fields · Automatic | 3 | 2 | Withheld. Nanoda wall time regressed in every pair. Passed the original median test only |
| [GRH LineBundles](../results/geometry/grh-lift.json) | Fields and quotients · Automatic | 5 | 4 | Accepted |
| [GRH LineBundles](../results/geometry/grh-pullbacks.json) | Pullbacks · Supplied terms | 3 | 4 | Accepted |
| [GRH Main](../results/grh/grh-full.json) · [compact](../results/grh/grh-compact-full.json) | Readable → compact | 1 | — | Observed |
| [GRH ProjectiveSpace](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 3 | — | Observed |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-combined.json) | Combined · Supplied terms | 5 | 6 | Accepted |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-ext.json) | Fields · Automatic | 3 | 1 | Original retained. Kernel replay failed the 5% gain threshold |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-geometry.json) | Coordinates · Supplied terms | 3 | 1 | Withheld. Nanoda wall time regressed in every pair. Passed the original median test only |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-lift.json) | Fields and quotients · Automatic | 5 | 5 | Accepted |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-pullbacks.json) | Pullbacks · Supplied terms | 3 | 5 | Accepted |
| [GRH project · readable](../results/downstream/48956984652.json) · [compact](../results/downstream/48960677717.json) | Readable → compact | 1 | — | Partial. Missing comparable Lean4Lean measurement |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48956989280.json) | Readable · pullbacks · Complete builds | 1 | 13 | Partial. Missing comparable Lean4Lean measurement |
| [GRH project · pairs](../results/downstream/48965143185.json) · [interfaces](../results/downstream/48955910290.json) | Readable · pullbacks · Paired Nanoda | 3 | 13 | Observed |
| [GRH project · pairs](../results/downstream/48963073286.json) · [interfaces](../results/downstream/48955910290.json) | Readable · pullbacks · Paired graph replay | 4 | 13 | Observed |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48959947648.json) | Readable · lift · Complete builds | 1 | 13 | Partial. Missing comparable Lean4Lean measurement |
| [GRH project · pairs](../results/downstream/49012683659.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired Lean4Lean (802 of 803 modules) | 3 | 13 | Flagged. Lean4Lean did not complete all pairs for Lib.PadicComparison.Primitive.PeriodCoefficients |
| [GRH project · pairs](../results/downstream/48965066330.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired Nanoda | 3 | 13 | Observed |
| [GRH project · pairs](../results/downstream/48963086268.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired graph replay | 4 | 13 | Observed |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960674614.json) | Compact · lift · Complete builds | 1 | 15 | Observed |
| [GRH project · pairs](../results/downstream/48980039588.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired Lean4Lean | 3 | 15 | Observed |
| [GRH project · pairs](../results/downstream/48965066836.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired Nanoda | 3 | 15 | Observed |
| [GRH project · pairs](../results/downstream/48963905323.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired graph replay | 4 | 15 | Observed |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960681275.json) | Compact · combined · Complete builds | 1 | 16 | Observed |
| [GRH project · pairs](../results/downstream/48965143144.json) · [interfaces](../results/downstream/48960550145.json) | Compact · combined · Paired Nanoda | 3 | 16 | Observed |
| [GRH project · pairs](../results/downstream/48963482312.json) · [interfaces](../results/downstream/48960550145.json) | Compact · combined · Paired graph replay | 4 | 16 | Observed |

### Held out

| Project | Run and method | Readings per side¹ | Changed bodies in trial | Outcome |
| --- | --- | ---: | ---: | --- |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · ProofSpeed | — | — | Original retained. No applicable proof-body rewrite |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Layout only | 5 | 0 | Checked. Kernel replay failed the 5% gain threshold. Kernel allocations did not decrease |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Same-model refactor | — | — | Rejected. A declaration gained an axiom |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · tryAtEachStep | 5 | 1 | Checked |
| [Cantor](../results/validation/proofspeed-cantor.json) | Validation · ProofSpeed | 5 / 0 | — | Original retained. No applicable proof-body rewrite |
| [Cantor](../results/golf/proofspeed-cantor.json) | Source compaction · GRH layout tools | 5 | 0 | Checked. Kernel replay failed the 5% gain threshold. Kernel allocations did not decrease |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · ProofSpeed | — | — | Original retained. No applicable proof-body rewrite |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Layout only | 5 | 0 | Checked. Kernel replay failed the 5% gain threshold. Kernel allocations did not decrease |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Same-model refactor | 5 | 2 | Checked. Kernel replay failed the 5% gain threshold |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · tryAtEachStep | — | — | Rejected. Declaration set changed (1 removed, 0 added) |
| [Landauer](../results/validation/proofspeed-landauer.json) | Validation · ProofSpeed | 5 / 0 | — | Original retained. No applicable proof-body rewrite |
| [Landauer](../results/golf/proofspeed-landauer.json) | Source compaction · GRH layout tools | — | — | Rejected. Declaration mismatch with unchanged names |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · ProofSpeed | 5 | 3 | Original retained. Kernel replay failed the 5% gain threshold |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Layout only | 5 | 0 | Checked. Kernel replay failed the 5% gain threshold. Kernel allocations did not decrease |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Same-model refactor | — | — | Rejected. Unsolved goals on line 126 |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · tryAtEachStep | — | — | Rejected. Declaration set changed (26 removed, 5 added) |
| [Stepping Stones](../results/validation/proofspeed-stones.json) | Validation · ProofSpeed | 5 | 3 | Original retained. Kernel replay failed the 5% gain threshold |
| [Stepping Stones](../results/golf/proofspeed-stones.json) | Source compaction · GRH layout tools | — | — | Rejected. Declaration mismatch with unchanged names |

### Large-file follow-up

| Project | Run and method | Readings per side¹ | Changed bodies in trial | Outcome |
| --- | --- | ---: | ---: | --- |
| [Haridis arrangements](../results/large/proofspeed-arrangements.json) | Seven passes · ProofSpeed | 5 / 0 | — | Original retained. Contract rejected the candidate |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Layout only | 5 | 0 | Checked. Kernel replay failed the 5% gain threshold. Kernel allocations did not decrease |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Same-model refactor | 5 | 2 | Checked. Kernel replay failed the 5% gain threshold |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · tryAtEachStep | — | — | Rejected. Tactic tool reached its 40-minute time limit |
| [Haridis arrangements](../results/large-retry/proofspeed-arrangements.json) | Longer tool budget · tryAtEachStep | — | — | Rejected. Tactic tool reached its 160-minute time limit |
| [Haridis arrangements](../results/golf/proofspeed-arrangements.json) | Source compaction · GRH layout tools | — | — | Not applicable. Upstream parser rejected the input before compaction |

### Transfer study

| Project | Run and method | Readings per side¹ | Changed bodies in trial | Outcome |
| --- | --- | ---: | ---: | --- |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · ProofSpeed | 5 / 0 | — | Original retained. No applicable proof-body rewrite |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Layout only | 5 | 1 | Checked. Kernel replay failed the 5% gain threshold. Kernel allocations did not decrease |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Same-model refactor | — | — | Rejected. Declaration set changed (1 removed, 0 added) |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · tryAtEachStep | — | — | Rejected. Declaration set changed (6 removed, 0 added) |
| [At-most-one encodings](../results/transfer-layout/proofspeed-amo.json) | Source compaction · GRH layout tools | — | — | Rejected. Declaration mismatch with unchanged names |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · ProofSpeed | 5 / 0 | — | Original retained. No applicable proof-body rewrite |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Layout only | 5 | 0 | Checked. Kernel replay failed the 5% gain threshold. Kernel allocations did not decrease |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Same-model refactor | 5 | 1 | Checked. Kernel replay failed the 5% gain threshold |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · tryAtEachStep | 5 | 1 | Checked. Kernel replay failed the 5% gain threshold |
| [Binomial identities](../results/transfer-layout/proofspeed-binomial.json) | Source compaction · GRH layout tools | — | — | Rejected. Declaration mismatch with unchanged names |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · ProofSpeed | 5 / 0 | — | Original retained. No applicable proof-body rewrite |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Layout only | 5 | 0 | Checked. Kernel replay failed the 5% gain threshold. Kernel allocations did not decrease |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Same-model refactor | — | — | Rejected. Declaration set changed (1 removed, 0 added) |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · tryAtEachStep | 5 | 3 | Checked. Kernel replay failed the 5% gain threshold. Kernel allocations did not decrease |
| [Resolution](../results/transfer-layout/proofspeed-resolution.json) | Source compaction · GRH layout tools | 5 | 4 | Checked. Kernel replay failed the 5% gain threshold. Kernel allocations did not decrease |

### Development

| Project | Run and method | Readings per side¹ | Changed bodies in trial | Outcome |
| --- | --- | ---: | ---: | --- |
| [Batteries Fin](../results/first-run/proofspeed-fin.json) | First run · ProofSpeed | 5 | 2 | Package failed. Kernel replay failed the 5% gain threshold. Package check missing |
| [Batteries Fin](../results/recheck/proofspeed-fin.json) | Recheck · ProofSpeed | 5 | 2 | Original retained. Kernel replay failed the 5% gain threshold |
| [Batteries Fin](../results/validation/proofspeed-fin.json) | Validation · ProofSpeed | 5 | 2 | Original retained. Kernel replay failed the 5% gain threshold |
| [Counts](../results/first-run/proofspeed-counts.json) | First run · ProofSpeed | 5 | 3 | Accepted |
| [Counts](../results/recheck/proofspeed-counts.json) | Recheck · ProofSpeed | 5 | 3 | Accepted |
| [Counts](../results/validation/proofspeed-counts.json) | Validation · ProofSpeed | 5 | 3 | Accepted |
| [Counts](../results/macos/counts-3.json) | macOS · 3 rounds · ProofSpeed | 3 | 2 | Package failed. Export wall time regressed. Packaging failed |
| [Counts](../results/macos/counts-5.json) | macOS · 5 rounds · ProofSpeed | 5 | 2 | Original retained. Export peak RSS regressed |
| [Raft](../results/first-run/proofspeed-raft.json) | First run · ProofSpeed | 5 | 3 | Accepted |
| [Raft](../results/recheck/proofspeed-raft.json) | Recheck · ProofSpeed | 5 | 3 | Accepted |
| [Raft](../results/validation/proofspeed-raft.json) | Validation · ProofSpeed | 5 | 3 | Accepted |
| [Raft](../results/macos/raft-3.json) | macOS · 3 rounds · ProofSpeed | 3 | 3 | Original retained. Lean wall time regressed |

### Exploratory

| Project | Run and method | Readings per side¹ | Changed bodies in trial | Outcome |
| --- | --- | ---: | ---: | --- |
| [OEIS A000224](../results/exploratory/proofspeed-a000224.json) | First run · ProofSpeed | — | — | Original retained. No applicable proof-body rewrite |
| [OEIS A000224](../results/validation/proofspeed-a000224.json) | Validation · ProofSpeed | 5 / 0 | — | Original retained. No applicable proof-body rewrite |
| [OEIS A008578](../results/exploratory/proofspeed-a008578.json) | First run · ProofSpeed | — | — | Original retained. Contract rejected the candidate |
| [OEIS A008578](../results/validation/proofspeed-a008578.json) | Validation · ProofSpeed | 5 / 0 | — | Original retained. Contract rejected the candidate |
| [OEIS A071685](../results/exploratory/proofspeed-a071685.json) | First run · ProofSpeed | — | — | Original retained. Tactic search failed |
| [OEIS A071685](../results/validation/proofspeed-a071685.json) | Validation · ProofSpeed | 5 / 0 | — | Original retained. Tactic search failed |
| [OEIS A071685](../results/search-retry/proofspeed-a071685.json) | Batched search · ProofSpeed | 5 / 0 | — | Original retained. Contract rejected the candidate |
| [OEIS A077866](../results/exploratory/proofspeed-a077866.json) | First run · ProofSpeed | — | — | Original retained. Tactic search failed |
| [OEIS A077866](../results/validation/proofspeed-a077866.json) | Validation · ProofSpeed | 5 / 0 | — | Original retained. Tactic search failed |
| [OEIS A077866](../results/search-retry/proofspeed-a077866.json) | Batched search · ProofSpeed | 5 / 0 | — | Original retained. Partial search, completed 21 sites. Contract rejected the candidate |

¹ Lean kernel samples, Nanoda processes or Lean4Lean rounds for the paired rows. A slash separates unequal counts.
A failed candidate can have no time even when source compilation was attempted.

## Source locations in the original trials

For each original module, the table links to the source of the theorem
or generated helper with the highest diagnostic allocation count. The
JSON gives the top five and the byte ranges of all proposed edits.
The rechecks ran outside the timing loop. Counts measure work, and the
most frequently unfolded constant need not be the most expensive one.

| Project | Theorems profiled | Proposals | Original location | Allocations | Unfolds | Most common reduction |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| [Cantor](../results/source-costs/cantor.json) | 5 | 0 | [`diagonal_differs`, line 23](https://github.com/keithadler/cantor-diagonal/blob/6657a93956b8a0acee1154bf5bd23728fc111c70/Cantor/Diagonal.lean#L23) | 1,295 | 33 | `Bool.rec` × 7 |
| [Landauer](../results/source-costs/landauer.json) | 19 | 0 | [`popcountPrefix_mono` helper, line 57](https://github.com/mischa-thisness/physproof-system/blob/5d8c7ba274bd4877c326615eb013c3ac647444c2/silicon/PhysProofSoC/LandauerTile.lean#L57) | 25,451 | 863 | `Int.casesOn` × 58 |
| [Stepping Stones](../results/source-costs/stones.json) | 314 | 4 | [`geometry` helper, line 427](https://github.com/idyllic47/stepping-stones-upper-bound-lean4/blob/565a19388949c3a22f3e039f1e433101ce2cecef/SteppingStones/Core.lean#L427) | 66,667,907 | 3,164,927 | `Int.casesOn` × 297,262 |
| [Haridis arrangements](../results/source-costs/arrangements.json) | 669 | 6 | [`five_six_lift_add_one`, line 5923](https://github.com/sntntHb/form-20619-haridis-arrangements/blob/d2d76ee28405a79016d5dd455bcf5eeba27a6409/FORM20619Arrangements.lean#L5923) | 444,510 | 673 | `Not` × 176 |
| [At-most-one encodings](../results/source-costs/amo.json) | 151 | 0 | [`seqCounter_len` helper, line 179](https://github.com/jascal/thr2-monotone-lower-bound/blob/4c3ea3478b1b79bea3e31b34aa489d9246fa5bad/Bound/Amo.lean#L179) | 208,636 | 7,208 | `List.rec` × 504 |
| [Binomial identities](../results/source-costs/binomial.json) | 21 | 0 | [`Tautology.Nat.binom_symm_of_le._proof_1_6`, no recorded line](https://github.com/siqiliu-tsinghua/tautology/blob/261012c7540673d59a4015371b7618b7573d43da/Tautology/Nat/Binomial.lean) | 94,693 | 3,081 | `List.rec` × 252 |
| [Resolution](../results/source-costs/resolution.json) | 43 | 0 | [`Resolution.checkGo.eq_def`, no recorded line](https://github.com/yelin-li/schur-s4/blob/9377de19bb794d96d2b0f6f5f8745b0a8c226665/Resolution.lean) | 14,486 | 104 | `List.rec` × 36 |

[Interpret the original profiles](measurements.md#where-the-originals-spent-work).

## Replay and export in milliseconds

| Project | Comparison | Kernel | Lean process | Export |
| --- | --- | ---: | ---: | ---: |
| [GRH GaloisDefs](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 105.04 → 135.41 | 1,970.84 → 3,269.48 | 6,219.90 → 8,936.09 |
| [GRH LineBundles](../results/geometry/grh-ext.json) | Fields · Automatic | 4,571.96 → 3,032.50 | 6,463.34 → 4,943.06 | 18,270.91 → 18,066.82 |
| [GRH LineBundles](../results/geometry/grh-lift.json) | Fields and quotients · Automatic | 4,015.54 → 1,408.36 | 5,727.27 → 3,129.58 | 17,079.98 → 17,091.26 |
| [GRH LineBundles](../results/geometry/grh-pullbacks.json) | Pullbacks · Supplied terms | 5,237.66 → 2,165.15 | 8,185.48 → 5,117.33 | 22,975.27 → 23,184.92 |
| [GRH Main](../results/grh/grh-full.json) · [compact](../results/grh/grh-compact-full.json) | Readable → compact | 0.59 → 0.50 | 3,182.10 → 2,027.71 | 273,001.84 → 235,654.29 |
| [GRH ProjectiveSpace](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 2,226.27 → 12,587.22 | 4,165.32 → 15,820.14 | 25,740.44 → 27,264.59 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-combined.json) | Combined · Supplied terms | 7,838.18 → 2,550.54 | 10,558.51 → 5,213.00 | 17,602.13 → 17,514.31 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-ext.json) | Fields · Automatic | 8,764.63 → 8,625.50 | 10,504.54 → 10,535.03 | 19,498.74 → 19,990.81 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-geometry.json) | Coordinates · Supplied terms | 8,850.85 → 5,941.94 | 10,701.80 → 7,843.50 | 19,514.78 → 19,722.31 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-lift.json) | Fields and quotients · Automatic | 9,560.15 → 5,980.36 | 11,520.77 → 7,829.86 | 19,925.04 → 20,120.68 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-pullbacks.json) | Pullbacks · Supplied terms | 7,806.74 → 5,248.85 | 9,486.24 → 6,925.74 | 18,436.57 → 18,451.93 |
| [GRH project · readable](../results/downstream/48956984652.json) · [compact](../results/downstream/48960677717.json) | Readable → compact | 1,123,759.42 → 1,243,529.42 | 1,268,667.03 → 1,416,959.12 | 227,801.61 → 294,720.91 |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48956989280.json) | Readable · pullbacks · Complete builds | 1,123,759.42 → 1,072,463.12 | 1,268,667.03 → 1,181,560.14 | 227,801.61 → 227,588.61 |
| [GRH project · pairs](../results/downstream/48965143185.json) · [interfaces](../results/downstream/48955910290.json) | Readable · pullbacks · Paired Nanoda | — | — | 220,504.95 → 214,455.33 |
| [GRH project · pairs](../results/downstream/48963073286.json) · [interfaces](../results/downstream/48955910290.json) | Readable · pullbacks · Paired graph replay | 956,300.87 → 929,601.00 | 1,049,377.39 → 1,019,017.98 | — |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48959947648.json) | Readable · lift · Complete builds | 1,123,759.42 → 948,297.11 | 1,268,667.03 → 1,052,158.84 | 227,801.61 → 225,843.75 |
| [GRH project · pairs](../results/downstream/48965066330.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired Nanoda | — | — | 277,574.46 → 276,533.79 |
| [GRH project · pairs](../results/downstream/48963086268.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired graph replay | 1,364,858.33 → 1,315,489.95 | 1,495,129.68 → 1,431,011.89 | — |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960674614.json) | Compact · lift · Complete builds | 1,243,529.42 → 1,511,841.75 | 1,416,959.12 → 1,739,283.33 | 294,720.91 → 323,395.77 |
| [GRH project · pairs](../results/downstream/48965066836.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired Nanoda | — | — | 316,026.57 → 315,306.87 |
| [GRH project · pairs](../results/downstream/48963905323.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired graph replay | 1,293,139.90 → 1,295,946.30 | 1,466,323.24 → 1,471,034.08 | — |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960681275.json) | Compact · combined · Complete builds | 1,243,529.42 → 1,182,286.75 | 1,416,959.12 → 1,353,625.09 | 294,720.91 → 356,712.49 |
| [GRH project · pairs](../results/downstream/48965143144.json) · [interfaces](../results/downstream/48960550145.json) | Compact · combined · Paired Nanoda | — | — | 306,328.27 → 309,052.11 |
| [GRH project · pairs](../results/downstream/48963482312.json) · [interfaces](../results/downstream/48960550145.json) | Compact · combined · Paired graph replay | 1,199,830.50 → 1,163,321.85 | 1,360,909.45 → 1,323,440.35 | — |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Layout only | 1.01 → 1.02 | 132.88 → 132.77 | 335.06 → 333.94 |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · tryAtEachStep | 1.02 → 0.87 | 137.37 → 134.07 | 336.98 → 337.94 |
| [Cantor](../results/validation/proofspeed-cantor.json) | Validation · ProofSpeed | 1.06 → — | 181.46 → — | 380.53 → — |
| [Cantor](../results/golf/proofspeed-cantor.json) | Source compaction · GRH layout tools | 1.26 → 1.24 | 201.61 → 198.20 | 437.27 → 433.43 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Layout only | 10.89 → 10.83 | 150.16 → 151.38 | 575.19 → 575.44 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Same-model refactor | 10.84 → 10.77 | 150.34 → 149.97 | 579.76 → 572.63 |
| [Landauer](../results/validation/proofspeed-landauer.json) | Validation · ProofSpeed | 10.33 → — | 173.87 → — | 605.79 → — |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · ProofSpeed | 13,401.00 → 13,324.15 | 13,611.90 → 13,530.13 | 1,109.92 → 1,102.16 |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Layout only | 13,175.57 → 13,166.37 | 13,378.07 → 13,368.66 | 1,095.39 → 1,096.19 |
| [Stepping Stones](../results/validation/proofspeed-stones.json) | Validation · ProofSpeed | 12,718.62 → 12,666.01 | 12,970.34 → 12,912.66 | 1,175.12 → 1,173.03 |
| [Haridis arrangements](../results/large/proofspeed-arrangements.json) | Seven passes · ProofSpeed | 2,683.52 → — | 2,882.91 → — | 1,584.67 → — |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Layout only | 2,698.17 → 2,680.83 | 2,882.72 → 2,855.56 | 1,503.48 → 1,508.33 |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Same-model refactor | 2,706.28 → 2,705.44 | 2,887.51 → 2,877.62 | 1,528.64 → 1,518.71 |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · ProofSpeed | 467.81 → — | 675.96 → — | 804.30 → — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Layout only | 470.91 → 467.56 | 675.69 → 676.07 | 816.24 → 804.98 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · ProofSpeed | 52.78 → — | 196.56 → — | 501.61 → — |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Layout only | 52.44 → 52.37 | 193.40 → 193.37 | 508.87 → 502.83 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Same-model refactor | 52.13 → 52.14 | 191.69 → 190.23 | 497.94 → 495.04 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · tryAtEachStep | 52.42 → 52.02 | 193.68 → 191.95 | 502.93 → 500.78 |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · ProofSpeed | 16.63 → — | 214.65 → — | 518.58 → — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Layout only | 16.71 → 16.72 | 221.53 → 212.45 | 510.77 → 514.76 |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · tryAtEachStep | 16.78 → 16.85 | 220.48 → 219.94 | 520.87 → 517.93 |
| [Resolution](../results/transfer-layout/proofspeed-resolution.json) | Source compaction · GRH layout tools | 16.51 → 16.49 | 211.20 → 207.19 | 509.16 → 504.03 |
| [Batteries Fin](../results/first-run/proofspeed-fin.json) | First run · ProofSpeed | 93.65 → 93.38 | 230.18 → 230.77 | 779.10 → 777.82 |
| [Batteries Fin](../results/recheck/proofspeed-fin.json) | Recheck · ProofSpeed | 115.71 → 115.99 | 278.12 → 277.19 | 937.51 → 941.82 |
| [Batteries Fin](../results/validation/proofspeed-fin.json) | Validation · ProofSpeed | 121.69 → 122.02 | 293.16 → 296.55 | 996.76 → 994.19 |
| [Counts](../results/first-run/proofspeed-counts.json) | First run · ProofSpeed | 48.11 → 24.74 | 242.34 → 227.04 | 476.84 → 480.03 |
| [Counts](../results/recheck/proofspeed-counts.json) | Recheck · ProofSpeed | 36.87 → 18.88 | 210.92 → 188.43 | 367.48 → 367.25 |
| [Counts](../results/validation/proofspeed-counts.json) | Validation · ProofSpeed | 34.90 → 18.65 | 172.34 → 157.83 | 347.61 → 344.16 |
| [Counts](../results/macos/counts-3.json) | macOS · 3 rounds · ProofSpeed | 2,916.14 → 1,663.33 | 7,970.26 → 6,460.66 | 10,352.24 → 11,388.44 |
| [Counts](../results/macos/counts-5.json) | macOS · 5 rounds · ProofSpeed | 2,955.68 → 1,448.30 | 8,527.13 → 7,517.54 | 14,486.37 → 11,984.09 |
| [Raft](../results/first-run/proofspeed-raft.json) | First run · ProofSpeed | 12.91 → 7.01 | 185.61 → 181.34 | 613.03 → 510.71 |
| [Raft](../results/recheck/proofspeed-raft.json) | Recheck · ProofSpeed | 10.42 → 5.72 | 144.23 → 138.72 | 489.14 → 402.56 |
| [Raft](../results/validation/proofspeed-raft.json) | Validation · ProofSpeed | 10.01 → 5.62 | 176.57 → 170.43 | 532.02 → 440.10 |
| [Raft](../results/macos/raft-3.json) | macOS · 3 rounds · ProofSpeed | 354.35 → 12.66 | 4,079.06 → 5,088.08 | 11,235.99 → 11,294.91 |
| [OEIS A000224](../results/validation/proofspeed-a000224.json) | Validation · ProofSpeed | 6,379.61 → — | 6,550.65 → — | 1,196.58 → — |
| [OEIS A008578](../results/validation/proofspeed-a008578.json) | Validation · ProofSpeed | 432.58 → — | 569.77 → — | 576.31 → — |
| [OEIS A071685](../results/validation/proofspeed-a071685.json) | Validation · ProofSpeed | 1,817.53 → — | 1,955.32 → — | 603.09 → — |
| [OEIS A071685](../results/search-retry/proofspeed-a071685.json) | Batched search · ProofSpeed | 1,857.15 → — | 1,995.53 → — | 628.21 → — |
| [OEIS A077866](../results/validation/proofspeed-a077866.json) | Validation · ProofSpeed | 748.83 → — | 933.60 → — | 794.95 → — |
| [OEIS A077866](../results/search-retry/proofspeed-a077866.json) | Batched search · ProofSpeed | 733.15 → — | 904.47 → — | 754.09 → — |

## Additional checkers in milliseconds

| Project | Comparison | Lean4Lean | Nanoda | Lean from export |
| --- | --- | ---: | ---: | ---: |
| [GRH GaloisDefs](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 3,882.44 → 8,936.63 | 6,699.85 → 9,373.79 | 13,715.11 → 18,081.14 |
| [GRH LineBundles](../results/geometry/grh-ext.json) | Fields · Automatic | 4,977.34 → 4,827.79 | 57,521.71 → 60,606.22 | 111,499.66 → 112,533.23 |
| [GRH LineBundles](../results/geometry/grh-lift.json) | Fields and quotients · Automatic | 4,716.76 → 4,356.97 | 45,826.70 → 44,795.83 | 104,886.42 → 101,108.47 |
| [GRH LineBundles](../results/geometry/grh-pullbacks.json) | Pullbacks · Supplied terms | 10,119.37 → 9,769.47 | 62,893.59 → 61,215.60 | 131,819.52 → 127,116.28 |
| [GRH Main](../results/grh/grh-full.json) · [compact](../results/grh/grh-compact-full.json) | Readable → compact | 9,267.38 → 4,004.72 | 1,859,063.78 → 1,744,922.46 | — |
| [GRH ProjectiveSpace](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 4,447.35 → 12,832.06 | 102,811.12 → 93,999.60 | 201,774.05 → 194,641.35 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-combined.json) | Combined · Supplied terms | 9,609.34 → 9,536.67 | 64,008.43 → 57,315.51 | 154,727.26 → 142,734.78 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-ext.json) | Fields · Automatic | 6,354.28 → 6,296.56 | 63,782.28 → 65,482.21 | 146,256.27 → 141,934.86 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-geometry.json) | Coordinates · Supplied terms | 6,509.73 → 6,442.84 | 63,407.97 → 65,708.08 | 145,104.09 → 139,700.87 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-lift.json) | Fields and quotients · Automatic | 6,438.55 → 6,209.75 | 66,294.21 → 65,485.89 | 145,094.03 → 143,924.50 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-pullbacks.json) | Pullbacks · Supplied terms | 6,067.19 → 5,718.74 | 51,732.68 → 51,096.19 | 133,454.88 → 129,432.98 |
| [GRH project · readable](../results/downstream/48956984652.json) · [compact](../results/downstream/48960677717.json) | Readable → compact | — | 1,598,020.17 → 1,886,779.31 | — |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48956989280.json) | Readable · pullbacks · Complete builds | — | 1,598,020.17 → 1,509,072.41 | — |
| [GRH project · pairs](../results/downstream/48965143185.json) · [interfaces](../results/downstream/48955910290.json) | Readable · pullbacks · Paired Nanoda | — | 1,517,607.03 → 1,506,288.29 | — |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48959947648.json) | Readable · lift · Complete builds | — | 1,598,020.17 → 1,431,247.71 | — |
| [GRH project · pairs](../results/downstream/48965066330.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired Nanoda | — | 1,792,684.92 → 1,777,336.60 | — |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960674614.json) | Compact · lift · Complete builds | — | 1,886,779.31 → 2,003,353.38 | — |
| [GRH project · pairs](../results/downstream/48965066836.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired Nanoda | — | 2,040,343.85 → 2,037,960.32 | — |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960681275.json) | Compact · combined · Complete builds | — | 1,886,779.31 → 2,117,957.98 | — |
| [GRH project · pairs](../results/downstream/48965143144.json) · [interfaces](../results/downstream/48960550145.json) | Compact · combined · Paired Nanoda | — | 2,009,773.31 → 2,016,549.07 | — |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Layout only | 314.89 → 313.80 | 3.13 → 3.15 | 38.12 → 38.52 |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · tryAtEachStep | 315.91 → 316.56 | 3.15 → 4.20 | 38.65 → 40.82 |
| [Cantor](../results/validation/proofspeed-cantor.json) | Validation · ProofSpeed | 510.25 → — | 3.60 → — | 41.57 → — |
| [Cantor](../results/golf/proofspeed-cantor.json) | Source compaction · GRH layout tools | 702.52 → 693.48 | 4.38 → 4.34 | 54.23 → 51.34 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Layout only | 340.91 → 339.94 | 272.44 → 272.15 | 585.34 → 587.36 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Same-model refactor | 340.29 → 344.80 | 271.40 → 273.34 | 589.19 → 589.75 |
| [Landauer](../results/validation/proofspeed-landauer.json) | Validation · ProofSpeed | 504.79 → — | 282.75 → — | 590.01 → — |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · ProofSpeed | 18,110.13 → 17,918.27 | 10,859.99 → 10,641.62 | 14,871.78 → 14,724.69 |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Layout only | 17,870.85 → 17,766.53 | 10,322.64 → 10,475.31 | 14,506.68 → 14,576.96 |
| [Stepping Stones](../results/validation/proofspeed-stones.json) | Validation · ProofSpeed | 18,731.58 → 18,756.82 | 11,190.81 → 11,214.03 | 14,219.47 → 14,249.63 |
| [Haridis arrangements](../results/large/proofspeed-arrangements.json) | Seven passes · ProofSpeed | 4,671.86 → — | 2,304.06 → — | 4,250.35 → — |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Layout only | 4,431.86 → 4,425.45 | 2,155.07 → 2,166.65 | 4,036.53 → 4,012.00 |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Same-model refactor | 4,456.73 → 4,449.22 | 2,198.04 → 2,197.71 | 4,018.11 → 4,044.06 |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · ProofSpeed | 1,422.11 → — | 674.21 → — | 1,226.63 → — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Layout only | 1,519.49 → 1,511.83 | 677.98 → 674.98 | 1,224.05 → 1,243.30 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · ProofSpeed | 374.64 → — | 178.79 → — | 393.31 → — |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Layout only | 408.75 → 403.69 | 177.18 → 177.48 | 393.59 → 393.25 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Same-model refactor | 402.27 → 398.64 | 174.98 → 175.56 | 387.34 → 387.76 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · tryAtEachStep | 404.15 → 402.16 | 177.93 → 177.50 | 392.32 → 391.21 |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · ProofSpeed | 361.64 → — | 76.77 → — | 211.65 → — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Layout only | 400.38 → 391.80 | 76.51 → 76.90 | 212.70 → 209.67 |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · tryAtEachStep | 398.33 → 399.27 | 77.43 → 77.91 | 212.03 → 213.13 |
| [Resolution](../results/transfer-layout/proofspeed-resolution.json) | Source compaction · GRH layout tools | 403.25 → 405.55 | 75.43 → 75.76 | 206.76 → 206.56 |
| [Batteries Fin](../results/first-run/proofspeed-fin.json) | First run · ProofSpeed | 440.73 → 442.87 | 521.05 → 524.17 | 1,139.42 → 1,138.47 |
| [Batteries Fin](../results/recheck/proofspeed-fin.json) | Recheck · ProofSpeed | 546.97 → 538.43 | 620.17 → 630.36 | 1,361.73 → 1,364.81 |
| [Batteries Fin](../results/validation/proofspeed-fin.json) | Validation · ProofSpeed | 572.70 → 574.78 | 678.02 → 678.13 | 1,460.06 → 1,453.13 |
| [Counts](../results/first-run/proofspeed-counts.json) | First run · ProofSpeed | 525.53 → 483.99 | 43.24 → 22.44 | 101.29 → 78.64 |
| [Counts](../results/recheck/proofspeed-counts.json) | Recheck · ProofSpeed | 675.62 → 649.33 | 39.51 → 20.82 | 76.00 → 56.51 |
| [Counts](../results/validation/proofspeed-counts.json) | Validation · ProofSpeed | 384.38 → 363.91 | 31.58 → 17.15 | 75.15 → 54.29 |
| [Counts](../results/macos/counts-3.json) | macOS · 3 rounds · ProofSpeed | — | 1,646.47 → 653.94 | 4,248.93 → 2,635.76 |
| [Counts](../results/macos/counts-5.json) | macOS · 5 rounds · ProofSpeed | 59,570.86 → 52,373.22 | 1,580.92 → 878.38 | 4,245.10 → 3,071.52 |
| [Raft](../results/first-run/proofspeed-raft.json) | First run · ProofSpeed | 419.59 → 411.54 | 205.72 → 82.52 | 472.53 → 221.66 |
| [Raft](../results/recheck/proofspeed-raft.json) | Recheck · ProofSpeed | 329.38 → 328.44 | 153.56 → 62.47 | 369.54 → 173.32 |
| [Raft](../results/validation/proofspeed-raft.json) | Validation · ProofSpeed | 620.04 → 608.72 | 164.48 → 66.96 | 374.11 → 174.61 |
| [Raft](../results/macos/raft-3.json) | macOS · 3 rounds · ProofSpeed | 44,978.26 → 44,126.83 | 5,235.57 → 1,788.03 | 13,573.18 → 5,974.23 |
| [OEIS A000224](../results/validation/proofspeed-a000224.json) | Validation · ProofSpeed | 11,929.46 → — | 5,219.66 → — | 7,493.72 → — |
| [OEIS A008578](../results/validation/proofspeed-a008578.json) | Validation · ProofSpeed | 980.09 → — | 487.89 → — | 883.54 → — |
| [OEIS A071685](../results/validation/proofspeed-a071685.json) | Validation · ProofSpeed | 3,497.86 → — | 1,518.66 → — | 2,263.12 → — |
| [OEIS A071685](../results/search-retry/proofspeed-a071685.json) | Batched search · ProofSpeed | 3,588.73 → — | 1,611.10 → — | 2,329.41 → — |
| [OEIS A077866](../results/validation/proofspeed-a077866.json) | Validation · ProofSpeed | 1,680.25 → — | 791.88 → — | 1,404.24 → — |
| [OEIS A077866](../results/search-retry/proofspeed-a077866.json) | Batched search · ProofSpeed | 1,642.64 → — | 814.55 → — | 1,372.69 → — |

## Lean4Lean process sums in seconds

| Project | Comparison | Reported modules | Changed modules |
| --- | --- | ---: | ---: |
| [GRH project · readable](../results/downstream/48956984652.json) · [compact](../results/downstream/48960677717.json) | Readable → compact | — → 4,357.66 | — |
| [GRH project · pairs](../results/downstream/49012683659.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired Lean4Lean (802 of 803 modules) | 7,189.03 → 7,146.15 | 107.92 → 94.08 |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960674614.json) | Compact · lift · Complete builds | 4,357.66 → 5,878.20 | — |
| [GRH project · pairs](../results/downstream/48980039588.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired Lean4Lean | 6,423.47 → 6,383.69 | 65.55 → 59.87 |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960681275.json) | Compact · combined · Complete builds | 4,357.66 → 4,898.79 | — |

## Peak resident memory in MiB

| Project | Comparison | Lean | Lean4Lean | Lean4Lean module maximum | Nanoda | Lean from export | Export |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [GRH GaloisDefs](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 6,722.91 → 6,724.56 | 6,343.46 → 6,349.47 | — | 139.24 → 139.16 | 304.75 → 304.59 | 7,081.58 → 7,084.08 |
| [GRH LineBundles](../results/geometry/grh-ext.json) | Fields · Automatic | 6,832.00 → 6,823.64 | 6,357.50 → 6,357.26 | — | 547.14 → 547.23 | 780.72 → 780.72 | 7,304.13 → 7,304.00 |
| [GRH LineBundles](../results/geometry/grh-lift.json) | Fields and quotients · Automatic | 6,833.06 → 6,823.50 | 6,357.71 → 6,352.25 | — | 547.17 → 547.26 | 780.83 → 780.71 | 7,304.06 → 7,299.16 |
| [GRH LineBundles](../results/geometry/grh-pullbacks.json) | Pullbacks · Supplied terms | 6,830.29 → 6,816.92 | 6,357.50 → 6,355.32 | — | 546.98 → 547.09 | 780.81 → 780.75 | 7,304.20 → 7,304.14 |
| [GRH Main](../results/grh/grh-full.json) · [compact](../results/grh/grh-compact-full.json) | Readable → compact | 8,050.36 → 7,764.89 | 7,651.44 → 7,345.89 | — | 5,731.86 → 7,036.54 | — | 12,963.78 → 13,727.04 |
| [GRH ProjectiveSpace](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 6,820.97 → 7,058.46 | 6,353.06 → 6,371.01 | — | 694.33 → 586.32 | 1,015.96 → 836.77 | 7,444.99 → 7,353.05 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-combined.json) | Combined · Supplied terms | 7,061.68 → 6,838.65 | 6,368.54 → 6,369.23 | — | 586.29 → 581.30 | 836.75 → 836.59 | 7,352.81 → 7,354.65 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-ext.json) | Fields · Automatic | 7,023.90 → 7,045.14 | 6,363.21 → 6,367.12 | — | 586.55 → 586.34 | 836.81 → 836.74 | 7,342.61 → 7,351.26 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-geometry.json) | Coordinates · Supplied terms | 7,060.74 → 6,841.87 | 6,372.88 → 6,372.34 | — | 586.49 → 581.38 | 836.73 → 836.78 | 7,354.34 → 7,354.32 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-lift.json) | Fields and quotients · Automatic | 7,038.48 → 7,038.54 | 6,352.66 → 6,353.11 | — | 586.38 → 586.46 | 836.77 → 836.79 | 7,335.46 → 7,337.59 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-pullbacks.json) | Pullbacks · Supplied terms | 7,060.70 → 7,050.75 | 6,364.29 → 6,365.26 | — | 586.43 → 586.41 | 836.75 → 836.77 | 7,345.39 → 7,347.93 |
| [GRH project · readable](../results/downstream/48956984652.json) · [compact](../results/downstream/48960677717.json) | Readable → compact | 9,734.14 → 9,976.18 | — | — → 7,623.45 | 5,731.68 → 7,036.58 | — | 12,376.43 → 13,073.00 |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48956989280.json) | Readable · pullbacks · Complete builds | 9,734.14 → 9,096.36 | — | — | 5,731.68 → 5,731.84 | — | 12,376.43 → 12,381.67 |
| [GRH project · pairs](../results/downstream/48965143185.json) · [interfaces](../results/downstream/48955910290.json) | Readable · pullbacks · Paired Nanoda | — | — | — | 5,731.81 → 5,731.87 | — | 12,237.40 → 12,182.16 |
| [GRH project · pairs](../results/downstream/48963073286.json) · [interfaces](../results/downstream/48955910290.json) | Readable · pullbacks · Paired graph replay | 9,964.38 → 9,135.93 | — | — | — | — | — |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48959947648.json) | Readable · lift · Complete builds | 9,734.14 → 9,087.64 | — | — | 5,731.68 → 5,731.92 | — | 12,376.43 → 12,374.57 |
| [GRH project · pairs](../results/downstream/49012683659.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired Lean4Lean (802 of 803 modules) | — | — | 7,231.66 → 7,248.71 | — | — | — |
| [GRH project · pairs](../results/downstream/48965066330.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired Nanoda | — | — | — | 5,731.78 → 5,731.89 | — | 12,304.18 → 12,303.52 |
| [GRH project · pairs](../results/downstream/48963086268.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired graph replay | 9,879.17 → 9,096.81 | — | — | — | — | — |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960674614.json) | Compact · lift · Complete builds | 9,976.18 → 9,923.00 | — | 7,623.45 → 7,627.73 | 7,036.58 → 7,045.57 | — | 13,073.00 → 12,970.76 |
| [GRH project · pairs](../results/downstream/48980039588.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired Lean4Lean | — | — | 7,493.60 → 7,506.11 | — | — | — |
| [GRH project · pairs](../results/downstream/48965066836.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired Nanoda | — | — | — | 7,036.56 → 7,045.66 | — | 13,069.30 → 13,044.86 |
| [GRH project · pairs](../results/downstream/48963905323.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired graph replay | 10,025.13 → 10,036.90 | — | — | — | — | — |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960681275.json) | Compact · combined · Complete builds | 9,976.18 → 9,983.59 | — | 7,623.45 → 7,627.16 | 7,036.58 → 7,036.60 | — | 13,073.00 → 12,980.38 |
| [GRH project · pairs](../results/downstream/48965143144.json) · [interfaces](../results/downstream/48960550145.json) | Compact · combined · Paired Nanoda | — | — | — | 7,036.50 → 7,036.59 | — | 13,081.86 → 13,031.19 |
| [GRH project · pairs](../results/downstream/48963482312.json) · [interfaces](../results/downstream/48960550145.json) | Compact · combined · Paired graph replay | 10,085.05 → 10,099.56 | — | — | — | — | — |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Layout only | 434.72 → 434.69 | 420.79 → 421.05 | — | 22.34 → 22.34 | 110.41 → 110.46 | 726.02 → 726.02 |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · tryAtEachStep | 434.82 → 435.13 | 420.91 → 420.73 | — | 22.34 → 22.34 | 110.41 → 110.33 | 726.00 → 726.03 |
| [Cantor](../results/validation/proofspeed-cantor.json) | Validation · ProofSpeed | 435.17 → — | 421.04 → — | — | 22.93 → — | 110.35 → — | 725.98 → — |
| [Cantor](../results/golf/proofspeed-cantor.json) | Source compaction · GRH layout tools | 435.08 → 434.47 | 420.83 → 421.17 | — | 22.79 → 22.79 | 110.32 → 110.29 | 726.00 → 725.97 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Layout only | 436.45 → 436.17 | 420.36 → 420.17 | — | 24.79 → 24.79 | 124.54 → 124.60 | 732.53 → 732.51 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Same-model refactor | 437.27 → 435.88 | 420.42 → 420.99 | — | 24.86 → 24.86 | 124.54 → 124.54 | 732.43 → 732.54 |
| [Landauer](../results/validation/proofspeed-landauer.json) | Validation · ProofSpeed | 436.31 → — | 421.67 → — | — | 24.99 → — | 124.61 → — | 732.43 → — |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · ProofSpeed | 2,189.29 → 2,189.80 | 2,154.09 → 2,153.79 | — | 824.15 → 824.15 | 1,630.27 → 1,630.33 | 993.54 → 993.48 |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Layout only | 2,190.13 → 2,189.72 | 2,153.83 → 2,153.84 | — | 824.18 → 824.16 | 1,630.32 → 1,630.27 | 993.54 → 993.52 |
| [Stepping Stones](../results/validation/proofspeed-stones.json) | Validation · ProofSpeed | 2,189.28 → 2,189.07 | 2,153.57 → 2,153.81 | — | 824.15 → 824.14 | 1,630.35 → 1,630.32 | 993.54 → 992.83 |
| [Haridis arrangements](../results/large/proofspeed-arrangements.json) | Seven passes · ProofSpeed | 471.50 → — | 456.78 → — | — | 48.69 → — | 162.47 → — | 763.35 → — |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Layout only | 472.17 → 473.30 | 458.65 → 459.06 | — | 48.83 → 48.89 | 162.46 → 162.48 | 763.38 → 763.36 |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Same-model refactor | 471.93 → 471.25 | 458.89 → 458.89 | — | 48.88 → 48.82 | 162.52 → 162.47 | 763.47 → 763.48 |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · ProofSpeed | 440.54 → — | 428.16 → — | — | 25.74 → — | 126.45 → — | 733.71 → — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Layout only | 439.42 → 439.41 | 427.61 → 426.96 | — | 27.32 → 27.32 | 126.44 → 126.41 | 733.66 → 733.84 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · ProofSpeed | 436.05 → — | 422.80 → — | — | 24.32 → — | 122.59 → — | 730.38 → — |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Layout only | 437.29 → 436.00 | 422.35 → 423.07 | — | 24.72 → 24.72 | 122.53 → 122.58 | 730.33 → 730.41 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Same-model refactor | 436.74 → 436.17 | 421.94 → 422.21 | — | 24.87 → 24.87 | 122.54 → 122.59 | 730.36 → 730.41 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · tryAtEachStep | 436.50 → 436.61 | 423.07 → 421.55 | — | 24.87 → 24.87 | 122.60 → 122.60 | 730.46 → 730.43 |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · ProofSpeed | 685.01 → — | 648.77 → — | — | 23.97 → — | 116.55 → — | 974.10 → — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Layout only | 684.91 → 684.86 | 648.91 → 649.01 | — | 24.82 → 24.82 | 116.56 → 116.52 | 974.09 → 974.03 |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · tryAtEachStep | 685.35 → 685.12 | 648.75 → 649.27 | — | 25.03 → 25.03 | 116.58 → 116.59 | 974.09 → 974.13 |
| [Resolution](../results/transfer-layout/proofspeed-resolution.json) | Source compaction · GRH layout tools | 683.98 → 684.29 | 647.64 → 648.41 | — | 24.58 → 24.58 | 116.66 → 116.54 | 974.06 → 974.04 |
| [Batteries Fin](../results/first-run/proofspeed-fin.json) | First run · ProofSpeed | 440.14 → 440.38 | 425.38 → 424.79 | — | 28.23 → 28.23 | 136.43 → 136.45 | 738.27 → 738.27 |
| [Batteries Fin](../results/recheck/proofspeed-fin.json) | Recheck · ProofSpeed | 441.05 → 441.25 | 426.61 → 426.41 | — | 28.37 → 28.37 | 136.48 → 136.43 | 738.24 → 738.21 |
| [Batteries Fin](../results/validation/proofspeed-fin.json) | Validation · ProofSpeed | 440.07 → 441.70 | 426.70 → 426.49 | — | 28.45 → 28.45 | 136.44 → 136.44 | 738.22 → 738.20 |
| [Counts](../results/first-run/proofspeed-counts.json) | First run · ProofSpeed | 440.12 → 440.36 | 426.70 → 427.19 | — | 22.43 → 22.43 | 118.70 → 116.70 | 726.03 → 726.00 |
| [Counts](../results/recheck/proofspeed-counts.json) | Recheck · ProofSpeed | 441.17 → 441.10 | 426.38 → 426.50 | — | 22.02 → 22.02 | 118.66 → 116.70 | 726.04 → 726.11 |
| [Counts](../results/validation/proofspeed-counts.json) | Validation · ProofSpeed | 440.74 → 440.68 | 426.92 → 427.55 | — | 21.93 → 21.93 | 118.72 → 116.66 | 726.04 → 726.09 |
| [Counts](../results/macos/counts-3.json) | macOS · 3 rounds · ProofSpeed | 351.16 → 351.25 | — | — | 9.27 → 9.36 | 59.03 → 58.83 | 890.73 → 894.55 |
| [Counts](../results/macos/counts-5.json) | macOS · 5 rounds · ProofSpeed | 348.66 → 348.64 | 324.03 → 323.86 | — | 9.69 → 9.06 | 58.88 → 58.81 | 732.17 → 884.83 |
| [Raft](../results/first-run/proofspeed-raft.json) | First run · ProofSpeed | 436.90 → 435.63 | 421.41 → 420.34 | — | 24.48 → 24.48 | 122.60 → 116.56 | 730.34 → 728.13 |
| [Raft](../results/recheck/proofspeed-raft.json) | Recheck · ProofSpeed | 436.75 → 434.88 | 420.66 → 420.22 | — | 24.18 → 24.18 | 122.59 → 116.54 | 730.33 → 728.13 |
| [Raft](../results/validation/proofspeed-raft.json) | Validation · ProofSpeed | 436.75 → 435.11 | 420.41 → 420.61 | — | 24.52 → 24.52 | 122.58 → 116.56 | 730.29 → 728.20 |
| [Raft](../results/macos/raft-3.json) | macOS · 3 rounds · ProofSpeed | 348.22 → 347.92 | 320.95 → 320.80 | — | 10.81 → 8.02 | 62.78 → 58.73 | 892.86 → 895.31 |
| [OEIS A000224](../results/validation/proofspeed-a000224.json) | Validation · ProofSpeed | 534.57 → — | 521.15 → — | — | 122.41 → — | 212.44 → — | 749.26 → — |
| [OEIS A008578](../results/validation/proofspeed-a008578.json) | Validation · ProofSpeed | 443.00 → — | 428.56 → — | — | 25.59 → — | 126.59 → — | 733.68 → — |
| [OEIS A071685](../results/validation/proofspeed-a071685.json) | Validation · ProofSpeed | 478.79 → — | 463.49 → — | — | 56.38 → — | 170.03 → — | 736.74 → — |
| [OEIS A071685](../results/search-retry/proofspeed-a071685.json) | Batched search · ProofSpeed | 478.54 → — | 462.83 → — | — | 56.38 → — | 169.62 → — | 736.79 → — |
| [OEIS A077866](../results/validation/proofspeed-a077866.json) | Validation · ProofSpeed | 444.57 → — | 434.94 → — | — | 25.77 → — | 126.47 → — | 734.21 → — |
| [OEIS A077866](../results/search-retry/proofspeed-a077866.json) | Batched search · ProofSpeed | 443.43 → — | 434.44 → — | — | 25.59 → — | 126.50 → — | 734.31 → — |

## Source and theorem size

| Project | Comparison | Lines | Source bytes | Theorem nodes | All value nodes |
| --- | --- | ---: | ---: | ---: | ---: |
| [GRH GaloisDefs](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 256 → 137 | 12,473 → 6,322 | — | 18,419 → 20,076 |
| [GRH LineBundles](../results/geometry/grh-ext.json) | Fields · Automatic | 1,001 → 1,001 | 54,530 → 54,696 | 96,784 → 97,635 | 103,286 → 104,137 |
| [GRH LineBundles](../results/geometry/grh-lift.json) | Fields and quotients · Automatic | 1,001 → 1,007 | 54,530 → 55,163 | 96,784 → 98,169 | 103,286 → 104,671 |
| [GRH LineBundles](../results/geometry/grh-pullbacks.json) | Pullbacks · Supplied terms | 1,001 → 1,015 | 54,530 → 55,480 | 96,784 → 97,541 | 103,286 → 104,043 |
| [GRH Main](../results/grh/grh-full.json) · [compact](../results/grh/grh-compact-full.json) | Readable → compact | 22 → 13 | 1,141 → 519 | — | 49 → 49 |
| [GRH ProjectiveSpace](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 866 → 299 | 54,183 → 18,093 | — | 62,867 → 296,878 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-combined.json) | Combined · Supplied terms | 299 → 337 | 18,093 → 20,373 | 293,889 → 293,882 | 296,878 → 296,871 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-ext.json) | Fields · Automatic | 299 → 299 | 18,093 → 18,172 | 293,889 → 294,213 | 296,878 → 297,202 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-geometry.json) | Coordinates · Supplied terms | 299 → 319 | 18,093 → 19,395 | 293,889 → 292,983 | 296,878 → 295,972 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-lift.json) | Fields and quotients · Automatic | 299 → 309 | 18,093 → 18,714 | 293,889 → 295,416 | 296,878 → 298,405 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-pullbacks.json) | Pullbacks · Supplied terms | 299 → 317 | 18,093 → 19,071 | 293,889 → 294,788 | 296,878 → 297,777 |
| [GRH project · readable](../results/downstream/48956984652.json) · [compact](../results/downstream/48960677717.json) | Readable → compact | 477,124 → 112,827 | 30,050,271 → 7,420,187 | 88,749,503 → 89,870,075 | 93,474,569 → 96,856,964 |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48956989280.json) | Readable · pullbacks · Complete builds | 477,124 → 477,138 | 30,050,271 → 30,051,221 | 88,749,503 → 88,751,709 | 93,474,569 → 93,476,775 |
| [GRH project · pairs](../results/downstream/48963073286.json) · [interfaces](../results/downstream/48955910290.json) | Readable · pullbacks · Paired graph replay | 477,124 → 477,138 | 30,050,271 → 30,051,221 | 88,749,503 → 88,751,709 | 93,474,569 → 93,476,775 |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48959947648.json) | Readable · lift · Complete builds | 477,124 → 477,130 | 30,050,271 → 30,050,904 | 88,749,503 → 88,752,337 | 93,474,569 → 93,477,403 |
| [GRH project · pairs](../results/downstream/48963086268.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired graph replay | 477,124 → 477,130 | 30,050,271 → 30,050,904 | 88,749,503 → 88,752,337 | 93,474,569 → 93,477,403 |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960674614.json) | Compact · lift · Complete builds | 112,827 → 112,837 | 7,420,187 → 7,420,808 | 89,870,075 → 89,872,854 | 96,856,964 → 96,859,743 |
| [GRH project · pairs](../results/downstream/48963905323.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired graph replay | 112,827 → 112,837 | 7,420,187 → 7,420,808 | 89,870,075 → 89,872,854 | 96,856,964 → 96,859,743 |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960681275.json) | Compact · combined · Complete builds | 112,827 → 112,865 | 7,420,187 → 7,422,467 | 89,870,075 → 89,871,320 | 96,856,964 → 96,858,209 |
| [GRH project · pairs](../results/downstream/48963482312.json) · [interfaces](../results/downstream/48960550145.json) | Compact · combined · Paired graph replay | 112,827 → 112,865 | 7,420,187 → 7,422,467 | 89,870,075 → 89,871,320 | 96,856,964 → 96,858,209 |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · ProofSpeed | 75 → — | 3,366 → — | 325 → — | 635 → — |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Layout only | 75 → 55 | 3,366 → 3,346 | 325 → 325 | 635 → 635 |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Same-model refactor | 75 → — | 3,366 → — | 325 → — | 635 → — |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · tryAtEachStep | 75 → 74 | 3,366 → 3,350 | 325 → 243 | 635 → 553 |
| [Cantor](../results/validation/proofspeed-cantor.json) | Validation · ProofSpeed | 75 → — | 3,366 → — | 325 → — | 635 → — |
| [Cantor](../results/golf/proofspeed-cantor.json) | Source compaction · GRH layout tools | 75 → 3 | 3,366 → 1,477 | 325 → 325 | 635 → 635 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · ProofSpeed | 122 → — | 4,675 → — | 3,449 → — | 3,792 → — |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Layout only | 122 → 101 | 4,675 → 4,654 | 3,449 → 3,449 | 3,792 → 3,792 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Same-model refactor | 122 → 120 | 4,675 → 4,629 | 3,449 → 3,412 | 3,792 → 3,755 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · tryAtEachStep | 122 → — | 4,675 → — | 3,449 → — | 3,792 → — |
| [Landauer](../results/validation/proofspeed-landauer.json) | Validation · ProofSpeed | 122 → — | 4,675 → — | 3,449 → — | 3,792 → — |
| [Landauer](../results/golf/proofspeed-landauer.json) | Source compaction · GRH layout tools | 122 → 1 | 4,675 → 2,505 | 3,449 → — | 3,792 → — |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · ProofSpeed | 722 → 723 | 34,458 → 34,633 | 292,460 → 291,955 | 296,956 → 296,451 |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Layout only | 722 → 636 | 34,458 → 34,372 | 292,460 → 292,460 | 296,956 → 296,956 |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Same-model refactor | 722 → — | 34,458 → — | 292,460 → — | 296,956 → — |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · tryAtEachStep | 722 → — | 34,458 → — | 292,460 → — | 296,956 → — |
| [Stepping Stones](../results/validation/proofspeed-stones.json) | Validation · ProofSpeed | 722 → 723 | 34,458 → 34,633 | 292,460 → 291,955 | 296,956 → 296,451 |
| [Stepping Stones](../results/golf/proofspeed-stones.json) | Source compaction · GRH layout tools | 722 → 20 | 34,458 → 28,350 | 292,460 → — | 296,956 → — |
| [Haridis arrangements](../results/large/proofspeed-arrangements.json) | Seven passes · ProofSpeed | 7,909 → — | 417,991 → — | 566,843 → — | 597,957 → — |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Layout only | 7,909 → 7,455 | 417,991 → 417,271 | 566,843 → 566,843 | 597,957 → 597,957 |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Same-model refactor | 7,909 → 7,906 | 417,991 → 418,008 | 566,843 → 566,774 | 597,957 → 597,888 |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · tryAtEachStep | 7,909 → — | 417,991 → — | 566,843 → — | 597,957 → — |
| [Haridis arrangements](../results/large-retry/proofspeed-arrangements.json) | Longer tool budget · tryAtEachStep | 7,909 → — | 417,991 → — | 566,843 → — | 597,957 → — |
| [Haridis arrangements](../results/golf/proofspeed-arrangements.json) | Source compaction · GRH layout tools | 7,909 → — | 417,991 → — | 566,843 → — | 597,957 → — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · ProofSpeed | 440 → — | 17,310 → — | 57,012 → — | 59,534 → — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Layout only | 440 → 374 | 17,310 → 16,961 | 57,012 → 57,012 | 59,534 → 59,534 |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Same-model refactor | 440 → — | 17,310 → — | 57,012 → — | 59,534 → — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · tryAtEachStep | 440 → — | 17,310 → — | 57,012 → — | 59,534 → — |
| [At-most-one encodings](../results/transfer-layout/proofspeed-amo.json) | Source compaction · GRH layout tools | 440 → 91 | 17,310 → 13,564 | 57,012 → — | 59,534 → — |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · ProofSpeed | 192 → — | 6,703 → — | 7,891 → — | 10,530 → — |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Layout only | 192 → 170 | 6,703 → 6,681 | 7,891 → 7,891 | 10,530 → 10,530 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Same-model refactor | 192 → 189 | 6,703 → 6,719 | 7,891 → 7,835 | 10,530 → 10,474 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · tryAtEachStep | 192 → 192 | 6,703 → 6,721 | 7,891 → 7,889 | 10,530 → 10,528 |
| [Binomial identities](../results/transfer-layout/proofspeed-binomial.json) | Source compaction · GRH layout tools | 192 → 51 | 6,703 → 3,224 | 7,891 → — | 10,530 → — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · ProofSpeed | 234 → — | 8,735 → — | 7,433 → — | 9,912 → — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Layout only | 234 → 198 | 8,735 → 8,699 | 7,433 → 7,433 | 9,912 → 9,912 |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Same-model refactor | 234 → — | 8,735 → — | 7,433 → — | 9,912 → — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · tryAtEachStep | 234 → 234 | 8,735 → 8,809 | 7,433 → 7,422 | 9,912 → 9,901 |
| [Resolution](../results/transfer-layout/proofspeed-resolution.json) | Source compaction · GRH layout tools | 234 → 13 | 8,735 → 5,417 | 7,433 → 7,433 | 9,912 → 9,912 |
| [Batteries Fin](../results/first-run/proofspeed-fin.json) | First run · ProofSpeed | 419 → 419 | 17,169 → 17,110 | 41,360 → 40,998 | 41,726 → 41,364 |
| [Batteries Fin](../results/recheck/proofspeed-fin.json) | Recheck · ProofSpeed | 419 → 419 | 17,169 → 17,110 | 41,360 → 40,998 | 41,726 → 41,364 |
| [Batteries Fin](../results/validation/proofspeed-fin.json) | Validation · ProofSpeed | 419 → 419 | 17,169 → 17,110 | 41,360 → 40,998 | 41,726 → 41,364 |
| [Counts](../results/first-run/proofspeed-counts.json) | First run · ProofSpeed | 19 → 19 | 532 → 558 | 140 → 57 | 298 → 215 |
| [Counts](../results/recheck/proofspeed-counts.json) | Recheck · ProofSpeed | 19 → 19 | 532 → 558 | 140 → 57 | 298 → 215 |
| [Counts](../results/validation/proofspeed-counts.json) | Validation · ProofSpeed | 19 → 19 | 532 → 558 | 140 → 57 | 298 → 215 |
| [Counts](../results/macos/counts-3.json) | macOS · 3 rounds · ProofSpeed | 19 → 19 | 532 → 561 | 140 → 83 | 298 → 241 |
| [Counts](../results/macos/counts-5.json) | macOS · 5 rounds · ProofSpeed | 19 → 19 | 532 → 561 | 140 → 83 | 298 → 241 |
| [Raft](../results/first-run/proofspeed-raft.json) | First run · ProofSpeed | 115 → 117 | 4,896 → 5,064 | 2,388 → 1,732 | 2,766 → 2,110 |
| [Raft](../results/recheck/proofspeed-raft.json) | Recheck · ProofSpeed | 115 → 117 | 4,896 → 5,064 | 2,388 → 1,732 | 2,766 → 2,110 |
| [Raft](../results/validation/proofspeed-raft.json) | Validation · ProofSpeed | 115 → 117 | 4,896 → 5,064 | 2,388 → 1,732 | 2,766 → 2,110 |
| [Raft](../results/macos/raft-3.json) | macOS · 3 rounds · ProofSpeed | 115 → 117 | 4,896 → 5,064 | 2,388 → 1,732 | 2,766 → 2,110 |
| [OEIS A000224](../results/exploratory/proofspeed-a000224.json) | First run · ProofSpeed | 1,901 → — | 96,865 → — | 437,750 → — | 442,356 → — |
| [OEIS A000224](../results/validation/proofspeed-a000224.json) | Validation · ProofSpeed | 1,901 → — | 96,865 → — | 437,750 → — | 442,356 → — |
| [OEIS A008578](../results/exploratory/proofspeed-a008578.json) | First run · ProofSpeed | 736 → — | 30,684 → — | 67,579 → — | 71,957 → — |
| [OEIS A008578](../results/validation/proofspeed-a008578.json) | Validation · ProofSpeed | 736 → — | 30,684 → — | 67,579 → — | 71,957 → — |
| [OEIS A071685](../results/exploratory/proofspeed-a071685.json) | First run · ProofSpeed | 805 → — | 35,820 → — | 140,591 → — | 146,560 → — |
| [OEIS A071685](../results/validation/proofspeed-a071685.json) | Validation · ProofSpeed | 805 → — | 35,820 → — | 140,591 → — | 146,560 → — |
| [OEIS A071685](../results/search-retry/proofspeed-a071685.json) | Batched search · ProofSpeed | 805 → — | 35,820 → — | 140,591 → — | 146,560 → — |
| [OEIS A077866](../results/exploratory/proofspeed-a077866.json) | First run · ProofSpeed | 589 → — | 23,144 → — | 83,101 → — | 87,318 → — |
| [OEIS A077866](../results/validation/proofspeed-a077866.json) | Validation · ProofSpeed | 589 → — | 23,144 → — | 83,101 → — | 87,318 → — |
| [OEIS A077866](../results/search-retry/proofspeed-a077866.json) | Batched search · ProofSpeed | 589 → — | 23,144 → — | 83,101 → — | 87,318 → — |

## Replay work

| Project | Comparison | Kernel allocations | Diagnostic unfolds | Local declarations |
| --- | --- | ---: | ---: | ---: |
| [GRH GaloisDefs](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 1,214,424 → 1,197,122 | 12,907 → 11,494 | 123 → 121 |
| [GRH LineBundles](../results/geometry/grh-ext.json) | Fields · Automatic | 48,536,185 → 32,697,951 | 1,141,976 → 753,665 | 191 → 191 |
| [GRH LineBundles](../results/geometry/grh-lift.json) | Fields and quotients · Automatic | 48,536,185 → 16,831,054 | 1,141,976 → 364,883 | 191 → 191 |
| [GRH LineBundles](../results/geometry/grh-pullbacks.json) | Pullbacks · Supplied terms | 48,536,185 → 19,923,352 | 1,141,976 → 441,187 | 191 → 191 |
| [GRH Main](../results/grh/grh-full.json) · [compact](../results/grh/grh-compact-full.json) | Readable → compact | 2,833 → 2,831 | 80 → 80 | 5 → 5 |
| [GRH ProjectiveSpace](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 24,787,348 → 95,404,175 | 504,402 → 2,163,932 | 104 → 145 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-combined.json) | Combined · Supplied terms | 95,404,175 → 31,648,588 | 2,163,932 → 703,600 | 145 → 145 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-ext.json) | Fields · Automatic | 95,404,175 → 87,494,022 | 2,163,932 → 1,971,539 | 145 → 145 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-geometry.json) | Coordinates · Supplied terms | 95,404,175 → 63,548,210 | 2,163,932 → 1,484,295 | 145 → 145 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-lift.json) | Fields and quotients · Automatic | 95,404,175 → 60,412,300 | 2,163,932 → 1,306,933 | 145 → 145 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-pullbacks.json) | Pullbacks · Supplied terms | 95,404,175 → 63,504,553 | 2,163,932 → 1,383,237 | 145 → 145 |
| [GRH project · readable](../results/downstream/48956984652.json) · [compact](../results/downstream/48960677717.json) | Readable → compact | 10,920,176,004 → 12,145,030,972 | — | 64,741 → 52,272 |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48956989280.json) | Readable · pullbacks · Complete builds | 10,920,176,004 → 10,603,790,561 | — | 64,741 → 64,741 |
| [GRH project · pairs](../results/downstream/48963073286.json) · [interfaces](../results/downstream/48955910290.json) | Readable · pullbacks · Paired graph replay | 10,920,176,004 → 10,603,790,561 | — | 64,741 → 64,741 |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48959947648.json) | Readable · lift · Complete builds | 10,920,176,004 → 10,600,698,263 | — | 64,741 → 64,741 |
| [GRH project · pairs](../results/downstream/48963086268.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired graph replay | 10,920,176,004 → 10,600,698,263 | — | 64,741 → 64,741 |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960674614.json) | Compact · lift · Complete builds | 12,145,030,972 → 11,991,523,647 | — | 52,272 → 52,272 |
| [GRH project · pairs](../results/downstream/48963905323.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired graph replay | 12,145,030,972 → 11,991,523,647 | — | 52,272 → 52,272 |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960681275.json) | Compact · combined · Complete builds | 12,145,030,972 → 11,962,759,935 | — | 52,272 → 52,272 |
| [GRH project · pairs](../results/downstream/48963482312.json) · [interfaces](../results/downstream/48960550145.json) | Compact · combined · Paired graph replay | 12,145,030,972 → 11,962,759,935 | — | 52,272 → 52,272 |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · ProofSpeed | — | 47 → — | 10 → — |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Layout only | 8,519 → 8,519 | 47 → 47 | 10 → 10 |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Same-model refactor | — | 47 → — | 10 → — |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · tryAtEachStep | 8,519 → 7,354 | 47 → 16 | 10 → 10 |
| [Cantor](../results/validation/proofspeed-cantor.json) | Validation · ProofSpeed | 8,519 → — | 47 → — | 10 → — |
| [Cantor](../results/golf/proofspeed-cantor.json) | Source compaction · GRH layout tools | 8,519 → 8,519 | 47 → 47 | 10 → 10 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · ProofSpeed | — | 2,109 → — | 28 → — |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Layout only | 99,306 → 99,306 | 2,109 → 2,109 | 28 → 28 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Same-model refactor | 99,306 → 99,084 | 2,109 → 2,114 | 28 → 28 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · tryAtEachStep | — | 2,109 → — | 28 → — |
| [Landauer](../results/validation/proofspeed-landauer.json) | Validation · ProofSpeed | 99,306 → — | 2,109 → — | 28 → — |
| [Landauer](../results/golf/proofspeed-landauer.json) | Source compaction · GRH layout tools | — | 2,109 → — | 28 → — |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · ProofSpeed | 100,112,848 → 100,073,718 | 4,684,132 → 4,682,664 | 389 → 389 |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Layout only | 100,112,848 → 100,112,848 | 4,684,132 → 4,684,132 | 389 → 389 |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Same-model refactor | — | 4,684,132 → — | 389 → — |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · tryAtEachStep | — | 4,684,132 → — | 389 → — |
| [Stepping Stones](../results/validation/proofspeed-stones.json) | Validation · ProofSpeed | 100,112,848 → 100,073,718 | 4,684,132 → 4,682,664 | 389 → 389 |
| [Stepping Stones](../results/golf/proofspeed-stones.json) | Source compaction · GRH layout tools | — | 4,684,132 → — | 389 → — |
| [Haridis arrangements](../results/large/proofspeed-arrangements.json) | Seven passes · ProofSpeed | 22,628,213 → — | 551,240 → — | 925 → — |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Layout only | 22,628,213 → 22,628,213 | 551,240 → 551,240 | 925 → 925 |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Same-model refactor | 22,628,213 → 22,627,654 | 551,240 → 551,240 | 925 → 925 |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · tryAtEachStep | — | 551,240 → — | 925 → — |
| [Haridis arrangements](../results/large-retry/proofspeed-arrangements.json) | Longer tool budget · tryAtEachStep | — | 551,240 → — | 925 → — |
| [Haridis arrangements](../results/golf/proofspeed-arrangements.json) | Source compaction · GRH layout tools | — | 551,240 → — | 925 → — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · ProofSpeed | 3,802,638 → — | 117,136 → — | 204 → — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Layout only | 3,802,638 → 3,802,638 | 117,136 → 117,136 | 204 → 204 |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Same-model refactor | — | 117,136 → — | 204 → — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · tryAtEachStep | — | 117,136 → — | 204 → — |
| [At-most-one encodings](../results/transfer-layout/proofspeed-amo.json) | Source compaction · GRH layout tools | — | 117,136 → — | 204 → — |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · ProofSpeed | 539,706 → — | 16,150 → — | 34 → — |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Layout only | 539,706 → 539,706 | 16,150 → 16,150 | 34 → 34 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Same-model refactor | 539,706 → 539,286 | 16,150 → 16,155 | 34 → 34 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · tryAtEachStep | 539,706 → 539,335 | 16,150 → 16,135 | 34 → 34 |
| [Binomial identities](../results/transfer-layout/proofspeed-binomial.json) | Source compaction · GRH layout tools | — | 16,150 → — | 34 → — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · ProofSpeed | 161,823 → — | 569 → — | 104 → — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Layout only | 161,823 → 161,823 | 569 → 569 | 104 → 104 |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Same-model refactor | — | 569 → — | 104 → — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · tryAtEachStep | 161,823 → 162,080 | 569 → 572 | 104 → 104 |
| [Resolution](../results/transfer-layout/proofspeed-resolution.json) | Source compaction · GRH layout tools | 161,823 → 161,823 | 569 → 569 | 104 → 104 |
| [Batteries Fin](../results/first-run/proofspeed-fin.json) | First run · ProofSpeed | 930,680 → 924,820 | 10,977 → 10,989 | 175 → 175 |
| [Batteries Fin](../results/recheck/proofspeed-fin.json) | Recheck · ProofSpeed | 930,680 → 924,820 | 10,977 → 10,989 | 175 → 175 |
| [Batteries Fin](../results/validation/proofspeed-fin.json) | Validation · ProofSpeed | 930,680 → 924,820 | 10,977 → 10,989 | 175 → 175 |
| [Counts](../results/first-run/proofspeed-counts.json) | First run · ProofSpeed | 475,218 → 238,789 | 21,587 → 10,791 | 9 → 9 |
| [Counts](../results/recheck/proofspeed-counts.json) | Recheck · ProofSpeed | 475,218 → 238,789 | 21,587 → 10,791 | 9 → 9 |
| [Counts](../results/validation/proofspeed-counts.json) | Validation · ProofSpeed | 475,218 → 238,789 | 21,587 → 10,791 | 9 → 9 |
| [Counts](../results/macos/counts-3.json) | macOS · 3 rounds · ProofSpeed | 475,218 → 239,000 | 21,587 → 10,795 | 9 → 9 |
| [Counts](../results/macos/counts-5.json) | macOS · 5 rounds · ProofSpeed | 475,218 → 239,000 | 21,587 → 10,795 | 9 → 9 |
| [Raft](../results/first-run/proofspeed-raft.json) | First run · ProofSpeed | 94,811 → 54,359 | 1,794 → 423 | 18 → 18 |
| [Raft](../results/recheck/proofspeed-raft.json) | Recheck · ProofSpeed | 94,811 → 54,359 | 1,794 → 423 | 18 → 18 |
| [Raft](../results/validation/proofspeed-raft.json) | Validation · ProofSpeed | 94,811 → 54,359 | 1,794 → 423 | 18 → 18 |
| [Raft](../results/macos/raft-3.json) | macOS · 3 rounds · ProofSpeed | 94,811 → 54,359 | 1,794 → 423 | 18 → 18 |
| [OEIS A000224](../results/exploratory/proofspeed-a000224.json) | First run · ProofSpeed | — | 1,766,687 → — | 439 → — |
| [OEIS A000224](../results/validation/proofspeed-a000224.json) | Validation · ProofSpeed | 58,792,299 → — | 1,766,687 → — | 439 → — |
| [OEIS A008578](../results/exploratory/proofspeed-a008578.json) | First run · ProofSpeed | — | 146,385 → — | 213 → — |
| [OEIS A008578](../results/validation/proofspeed-a008578.json) | Validation · ProofSpeed | 4,632,348 → — | 146,385 → — | 213 → — |
| [OEIS A071685](../results/exploratory/proofspeed-a071685.json) | First run · ProofSpeed | — | 660,307 → — | 188 → — |
| [OEIS A071685](../results/validation/proofspeed-a071685.json) | Validation · ProofSpeed | 21,677,795 → — | 660,307 → — | 188 → — |
| [OEIS A071685](../results/search-retry/proofspeed-a071685.json) | Batched search · ProofSpeed | 21,677,795 → — | 660,307 → — | 188 → — |
| [OEIS A077866](../results/exploratory/proofspeed-a077866.json) | First run · ProofSpeed | — | 193,363 → — | 197 → — |
| [OEIS A077866](../results/validation/proofspeed-a077866.json) | Validation · ProofSpeed | 6,564,108 → — | 193,363 → — | 197 → — |
| [OEIS A077866](../results/search-retry/proofspeed-a077866.json) | Batched search · ProofSpeed | 6,564,108 → — | 193,363 → — | 197 → — |

## Loading and command processing in milliseconds

| Project | Comparison | Frontend imports¹ | Commands¹ | Object read | Replay imports |
| --- | --- | ---: | ---: | ---: | ---: |
| [GRH GaloisDefs](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 2,579.61 → 4,092.38 | 1,992.69 → 4,302.49 | 0.10 → 0.13 | 1,399.09 → 2,557.62 |
| [GRH LineBundles](../results/geometry/grh-ext.json) | Fields · Automatic | 2,667.03 → 2,613.16 | 21,034.41 → 18,941.75 | 0.12 → 0.16 | 1,398.92 → 1,420.06 |
| [GRH LineBundles](../results/geometry/grh-lift.json) | Fields and quotients · Automatic | 2,419.76 → 2,398.01 | 19,362.39 → 16,539.78 | 0.11 → 0.11 | 1,306.57 → 1,315.25 |
| [GRH LineBundles](../results/geometry/grh-pullbacks.json) | Pullbacks · Supplied terms | 3,744.89 → 3,812.17 | 29,903.93 → 26,934.06 | 0.13 → 0.18 | 2,452.78 → 2,425.37 |
| [GRH Main](../results/grh/grh-full.json) · [compact](../results/grh/grh-compact-full.json) | Readable → compact | 4,224.64 → 2,785.54 | 199.97 → 177.95 | 0.06 → 0.05 | 2,787.78 → 1,522.96 |
| [GRH ProjectiveSpace](../results/grh/grh-sample.json) · [compact](../results/grh/grh-compact-sample.json) | Readable → compact | 2,632.77 → 4,076.48 | 9,387.28 → 89,139.80 | 0.11 → 0.19 | 1,406.13 → 2,629.36 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-combined.json) | Combined · Supplied terms | 3,072.37 → 3,029.55 | 44,592.37 → 39,003.94 | 0.18 → 0.17 | 2,057.92 → 2,047.14 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-ext.json) | Fields · Automatic | 2,531.96 → 2,539.46 | 54,329.14 → 54,437.14 | 0.15 → 0.16 | 1,350.56 → 1,395.14 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-geometry.json) | Coordinates · Supplied terms | 2,442.69 → 2,385.76 | 55,567.45 → 51,358.00 | 0.14 → 0.18 | 1,381.65 → 1,389.09 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-lift.json) | Fields and quotients · Automatic | 2,525.88 → 2,513.22 | 55,047.48 → 52,237.71 | 0.15 → 0.15 | 1,429.38 → 1,441.89 |
| [GRH ProjectiveSpace](../results/geometry/grh-compact-pullbacks.json) | Pullbacks · Supplied terms | 2,383.38 → 2,366.62 | 53,140.45 → 50,059.54 | 0.14 → 0.14 | 1,300.83 → 1,300.48 |
| [GRH project · readable](../results/downstream/48956984652.json) · [compact](../results/downstream/48960677717.json) | Readable → compact | — | — | 145.69 → 77.91 | 29,775.93 → 12,913.39 |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48956989280.json) | Readable · pullbacks · Complete builds | — | — | 145.69 → 92.94 | 29,775.93 → 11,880.28 |
| [GRH project · pairs](../results/downstream/48963073286.json) · [interfaces](../results/downstream/48955910290.json) | Readable · pullbacks · Paired graph replay | — | — | 95.94 → 336.39 | 1,333.20 → 1,366.73 |
| [GRH project · original](../results/downstream/48956984652.json) · [rewrite](../results/downstream/48959947648.json) | Readable · lift · Complete builds | — | — | 145.69 → 94.26 | 29,775.93 → 12,245.02 |
| [GRH project · pairs](../results/downstream/48963086268.json) · [interfaces](../results/downstream/48959959358.json) | Readable · lift · Paired graph replay | — | — | 104.40 → 95.93 | 1,775.44 → 1,808.63 |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960674614.json) | Compact · lift · Complete builds | — | — | 77.91 → 153.09 | 12,913.39 → 28,406.77 |
| [GRH project · pairs](../results/downstream/48963905323.json) · [interfaces](../results/downstream/48960552874.json) | Compact · lift · Paired graph replay | — | — | 87.59 → 130.66 | 1,674.09 → 1,612.16 |
| [GRH project · original](../results/downstream/48960677717.json) · [rewrite](../results/downstream/48960681275.json) | Compact · combined · Complete builds | — | — | 77.91 → 78.59 | 12,913.39 → 12,618.93 |
| [GRH project · pairs](../results/downstream/48963482312.json) · [interfaces](../results/downstream/48960550145.json) | Compact · combined · Paired graph replay | — | — | 85.82 → 75.76 | 1,483.28 → 1,450.71 |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · ProofSpeed | 81.82 → — | 66.41 → — | — | — |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Layout only | 81.05 → 81.34 | 66.98 → 67.39 | 0.05 → 0.06 | 53.16 → 53.01 |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · Same-model refactor | 81.05 → — | 66.98 → — | — | — |
| [Cantor](../results/first-run/proofspeed-cantor.json) | First run · tryAtEachStep | 81.05 → 79.86 | 66.98 → 65.18 | 0.06 → 0.06 | 53.66 → 53.69 |
| [Cantor](../results/validation/proofspeed-cantor.json) | Validation · ProofSpeed | 110.90 → — | 77.59 → — | 0.06 → — | 82.17 → — |
| [Cantor](../results/golf/proofspeed-cantor.json) | Source compaction · GRH layout tools | 115.38 → 116.97 | 86.54 → 85.65 | 0.06 → 0.06 | 85.92 → 86.10 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · ProofSpeed | 98.68 → — | 116.81 → — | — | — |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Layout only | 85.43 → 85.01 | 117.58 → 114.63 | 0.08 → 0.08 | 56.95 → 56.45 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · Same-model refactor | 85.43 → 89.09 | 117.58 → 117.17 | 0.08 → 0.07 | 56.66 → 55.77 |
| [Landauer](../results/first-run/proofspeed-landauer.json) | First run · tryAtEachStep | 85.43 → — | 117.58 → — | — | — |
| [Landauer](../results/validation/proofspeed-landauer.json) | Validation · ProofSpeed | 103.98 → — | 116.45 → — | 0.07 → — | 75.36 → — |
| [Landauer](../results/golf/proofspeed-landauer.json) | Source compaction · GRH layout tools | 122.56 → — | 150.05 → — | — | — |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · ProofSpeed | 151.96 → 139.78 | 35,203.66 → 34,164.76 | 0.21 → 0.21 | 100.97 → 101.27 |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Layout only | 150.86 → 148.47 | 35,517.39 → 35,192.18 | 0.17 → 0.20 | 97.19 → 98.68 |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · Same-model refactor | 150.86 → — | 35,517.39 → — | — | — |
| [Stepping Stones](../results/first-run/proofspeed-stones.json) | First run · tryAtEachStep | 150.86 → — | 35,517.39 → — | — | — |
| [Stepping Stones](../results/validation/proofspeed-stones.json) | Validation · ProofSpeed | 177.15 → 179.43 | 36,828.68 → 37,013.27 | 0.22 → 0.22 | 136.83 → 137.89 |
| [Stepping Stones](../results/golf/proofspeed-stones.json) | Source compaction · GRH layout tools | 216.05 → — | 52,937.93 → — | — | — |
| [Haridis arrangements](../results/large/proofspeed-arrangements.json) | Seven passes · ProofSpeed | 111.82 → — | 42,363.03 → — | 0.51 → — | 84.23 → — |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Layout only | 95.25 → 97.97 | 39,270.00 → 39,297.48 | 0.43 → 0.40 | 64.80 → 65.56 |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · Same-model refactor | 95.25 → 98.69 | 39,270.00 → 39,456.44 | 0.41 → 0.41 | 67.12 → 66.10 |
| [Haridis arrangements](../results/large-controls/proofspeed-arrangements.json) | Controls · tryAtEachStep | 95.25 → — | 39,270.00 → — | — | — |
| [Haridis arrangements](../results/large-retry/proofspeed-arrangements.json) | Longer tool budget · tryAtEachStep | 81.22 → — | 30,446.17 → — | — | — |
| [Haridis arrangements](../results/golf/proofspeed-arrangements.json) | Source compaction · GRH layout tools | 82.67 → — | 30,442.01 → — | — | — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · ProofSpeed | 120.37 → — | 1,795.12 → — | 0.14 → — | 89.80 → — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Layout only | 123.93 → 129.86 | 1,817.84 → 1,827.55 | 0.15 → 0.17 | 92.37 → 92.57 |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · Same-model refactor | 123.93 → — | 1,817.84 → — | — | — |
| [At-most-one encodings](../results/transfer/proofspeed-amo.json) | Transfer · tryAtEachStep | 123.93 → — | 1,817.84 → — | — | — |
| [At-most-one encodings](../results/transfer-layout/proofspeed-amo.json) | Source compaction · GRH layout tools | 102.45 → — | 1,586.92 → — | — | — |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · ProofSpeed | 82.96 → — | 207.43 → — | 0.08 → — | 56.44 → — |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Layout only | 86.24 → 84.07 | 213.99 → 215.06 | 0.06 → 0.08 | 56.48 → 56.01 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · Same-model refactor | 86.24 → 82.88 | 213.99 → 206.95 | 0.08 → 0.07 | 54.86 → 55.31 |
| [Binomial identities](../results/transfer/proofspeed-binomial.json) | Transfer · tryAtEachStep | 86.24 → 86.26 | 213.99 → 215.15 | 0.07 → 0.09 | 56.42 → 56.79 |
| [Binomial identities](../results/transfer-layout/proofspeed-binomial.json) | Source compaction · GRH layout tools | 98.04 → — | 262.37 → — | — | — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · ProofSpeed | 142.43 → — | 304.86 → — | 0.08 → — | 99.03 → — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Layout only | 143.74 → 144.42 | 306.09 → 307.10 | 0.09 → 0.08 | 98.33 → 98.49 |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · Same-model refactor | 143.74 → — | 306.09 → — | — | — |
| [Resolution](../results/transfer/proofspeed-resolution.json) | Transfer · tryAtEachStep | 143.74 → 144.88 | 306.09 → 309.91 | 0.08 → 0.07 | 101.46 → 101.15 |
| [Resolution](../results/transfer-layout/proofspeed-resolution.json) | Source compaction · GRH layout tools | 134.76 → 129.87 | 287.01 → 287.36 | 0.08 → 0.07 | 96.25 → 95.14 |
| [Batteries Fin](../results/first-run/proofspeed-fin.json) | First run · ProofSpeed | 71.08 → 74.14 | 1,199.35 → 1,208.24 | 0.11 → 0.12 | 52.44 → 53.07 |
| [Batteries Fin](../results/recheck/proofspeed-fin.json) | Recheck · ProofSpeed | 85.66 → 83.13 | 1,527.53 → 1,459.78 | 0.12 → 0.12 | 61.67 → 62.71 |
| [Batteries Fin](../results/validation/proofspeed-fin.json) | Validation · ProofSpeed | 91.46 → 89.88 | 1,623.09 → 1,608.29 | 0.14 → 0.14 | 65.70 → 66.28 |
| [Counts](../results/first-run/proofspeed-counts.json) | First run · ProofSpeed | 111.62 → 115.59 | 216.69 → 157.42 | 0.07 → 0.07 | 77.77 → 73.95 |
| [Counts](../results/recheck/proofspeed-counts.json) | Recheck · ProofSpeed | 112.28 → 107.13 | 168.62 → 125.08 | 0.07 → 0.06 | 79.40 → 78.65 |
| [Counts](../results/validation/proofspeed-counts.json) | Validation · ProofSpeed | 80.62 → 81.14 | 154.45 → 114.64 | 0.06 → 0.06 | 54.91 → 54.34 |
| [Counts](../results/macos/counts-3.json) | macOS · 3 rounds · ProofSpeed | 1,336.88 → 2,926.89 | 4,052.07 → 4,463.62 | 0.98 → 1.16 | 1,623.26 → 1,922.68 |
| [Counts](../results/macos/counts-5.json) | macOS · 5 rounds · ProofSpeed | 2,715.38 → 3,282.24 | 7,980.57 → 6,012.94 | 0.82 → 1.35 | 2,576.97 → 2,731.92 |
| [Raft](../results/first-run/proofspeed-raft.json) | First run · ProofSpeed | 101.47 → 97.95 | 110.20 → 101.29 | 0.08 → 0.08 | 67.50 → 67.48 |
| [Raft](../results/recheck/proofspeed-raft.json) | Recheck · ProofSpeed | 77.12 → 78.72 | 77.42 → 74.47 | 0.06 → 0.06 | 52.47 → 53.60 |
| [Raft](../results/validation/proofspeed-raft.json) | Validation · ProofSpeed | 104.32 → 105.64 | 82.41 → 77.37 | 0.07 → 0.07 | 76.94 → 77.72 |
| [Raft](../results/macos/raft-3.json) | macOS · 3 rounds · ProofSpeed | 7,967.40 → 8,511.39 | 9,056.98 → 3,317.01 | 1.60 → 2.24 | 1,820.88 → 2,241.06 |
| [OEIS A000224](../results/exploratory/proofspeed-a000224.json) | First run · ProofSpeed | 76.20 → — | 13,132.77 → — | — | — |
| [OEIS A000224](../results/validation/proofspeed-a000224.json) | Validation · ProofSpeed | 93.37 → — | 17,523.26 → — | 0.25 → — | 65.76 → — |
| [OEIS A008578](../results/exploratory/proofspeed-a008578.json) | First run · ProofSpeed | 93.51 → — | 1,290.25 → — | — | — |
| [OEIS A008578](../results/validation/proofspeed-a008578.json) | Validation · ProofSpeed | 79.58 → — | 1,471.85 → — | 0.12 → — | 53.05 → — |
| [OEIS A071685](../results/exploratory/proofspeed-a071685.json) | First run · ProofSpeed | 82.14 → — | 11,235.90 → — | — | — |
| [OEIS A071685](../results/validation/proofspeed-a071685.json) | Validation · ProofSpeed | 75.77 → — | 10,756.72 → — | 0.11 → — | 52.36 → — |
| [OEIS A071685](../results/search-retry/proofspeed-a071685.json) | Batched search · ProofSpeed | 84.38 → — | 11,247.92 → — | 0.12 → — | 54.77 → — |
| [OEIS A077866](../results/exploratory/proofspeed-a077866.json) | First run · ProofSpeed | 79.60 → — | 1,937.16 → — | — | — |
| [OEIS A077866](../results/validation/proofspeed-a077866.json) | Validation · ProofSpeed | 98.32 → — | 2,553.64 → — | 0.14 → — | 67.31 → — |
| [OEIS A077866](../results/search-retry/proofspeed-a077866.json) | Batched search · ProofSpeed | 97.62 → — | 2,535.92 → — | 0.11 → — | 62.89 → — |

¹ The frontend was profiled once per file, separately from fresh checker rounds.
