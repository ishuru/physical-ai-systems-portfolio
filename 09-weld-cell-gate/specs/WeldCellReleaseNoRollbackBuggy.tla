---- MODULE WeldCellReleaseNoRollbackBuggy ----
\* Release lifecycle of a seam-tracking build on a weld cell, with the arc interlock and canary rollback.
EXTENDS Integers

CONSTANT K   \* severe misses in the canary window that force a rollback

VARIABLES rel, tuneGain, sealedGain, floorsOk, clamp, arc, misses

vars == <<rel, tuneGain, sealedGain, floorsOk, clamp, arc, misses>>
Qualified == {"CANARY", "LIVE"}

Init ==
  /\ rel = "CANDIDATE"
  /\ tuneGain \in BOOLEAN
  /\ sealedGain \in BOOLEAN
  /\ floorsOk \in BOOLEAN
  /\ clamp \in BOOLEAN
  /\ arc = FALSE
  /\ misses = 0

\* The gate: promote to canary only on a sealed-set gain with every floor met.
Evaluate ==
  /\ rel = "CANDIDATE"
  /\ rel' = IF sealedGain /\ floorsOk THEN "CANARY" ELSE "REJECTED"
  /\ UNCHANGED <<tuneGain, sealedGain, floorsOk, clamp, arc, misses>>

ClampOpen ==
  /\ clamp' = FALSE
  /\ arc' = FALSE                       \* the PLC interlock cuts the arc the moment the clamp opens
  /\ UNCHANGED <<rel, tuneGain, sealedGain, floorsOk, misses>>

ClampClose ==
  /\ clamp' = TRUE
  /\ UNCHANGED <<rel, tuneGain, sealedGain, floorsOk, arc, misses>>

StrikeArc ==
  /\ ~arc
  /\ rel \in Qualified
  /\ clamp
  \* BUG: no rollback-limit guard on StrikeArc
  /\ arc' = TRUE
  /\ UNCHANGED <<rel, tuneGain, sealedGain, floorsOk, clamp, misses>>

EndArc ==
  /\ arc
  /\ arc' = FALSE
  /\ IF rel = "CANARY" THEN misses' \in {misses, IF misses < K THEN misses + 1 ELSE K} ELSE misses' = misses
  /\ UNCHANGED <<rel, tuneGain, sealedGain, floorsOk, clamp>>

Rollback ==
  /\ rel = "CANARY"
  /\ misses >= K
  /\ ~arc
  /\ rel' = "ROLLED_BACK"
  /\ UNCHANGED <<tuneGain, sealedGain, floorsOk, clamp, arc, misses>>

GoLive ==
  /\ rel = "CANARY"
  /\ misses < K
  /\ ~arc
  /\ rel' = "LIVE"
  /\ UNCHANGED <<tuneGain, sealedGain, floorsOk, clamp, arc, misses>>

Next == Evaluate \/ ClampOpen \/ ClampClose \/ StrikeArc \/ EndArc \/ Rollback \/ GoLive

Spec == Init /\ [][Next]_vars

TypeOK ==
  /\ rel \in {"CANDIDATE", "REJECTED", "CANARY", "LIVE", "ROLLED_BACK"}
  /\ tuneGain \in BOOLEAN /\ sealedGain \in BOOLEAN /\ floorsOk \in BOOLEAN
  /\ clamp \in BOOLEAN /\ arc \in BOOLEAN
  /\ misses \in 0..K

NoArcWithOpenClamp == arc => clamp
ArcOnlyOnQualifiedBuild == arc => rel \in Qualified
OnlyQualifiedRunsLive == rel \in Qualified => (sealedGain /\ floorsOk)
NoWeldPastRollbackLimit == (arc /\ rel = "CANARY") => misses < K
====
