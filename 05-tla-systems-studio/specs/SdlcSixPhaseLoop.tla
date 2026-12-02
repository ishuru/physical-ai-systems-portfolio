---- MODULE SdlcSixPhaseLoop ----
EXTENDS Integers

VARIABLES phase, plan_ready, verify_pass, prop_ok, review_verdict, builder_model, reviewer_model, privacy_clean

Init ==
  /\ phase = "discover"
  /\ plan_ready = FALSE
  /\ verify_pass = FALSE
  /\ prop_ok = FALSE
  /\ review_verdict = "none"
  /\ builder_model = "none"
  /\ reviewer_model = "none"
  /\ privacy_clean = FALSE

FinishDualPlan ==
  /\ phase = "discover"
  /\ phase' = "plan"
  /\ plan_ready' = TRUE
  /\ UNCHANGED <<verify_pass, prop_ok, review_verdict, builder_model, reviewer_model, privacy_clean>>

BlockIrreversible ==
  /\ phase = "discover"
  /\ phase' = "blocked"
  /\ plan_ready' = FALSE
  /\ UNCHANGED <<verify_pass, prop_ok, review_verdict, builder_model, reviewer_model, privacy_clean>>

ResolveBlocked ==
  /\ phase = "blocked"
  /\ phase' = "discover"
  /\ UNCHANGED <<plan_ready, verify_pass, prop_ok, review_verdict, builder_model, reviewer_model, privacy_clean>>

ImplementWorktree ==
  /\ phase = "plan"
  /\ plan_ready = TRUE
  /\ phase' = "implement"
  /\ builder_model' = "flash"
  /\ verify_pass' = FALSE
  /\ review_verdict' = "none"
  /\ UNCHANGED <<plan_ready, prop_ok, reviewer_model, privacy_clean>>

VerifyGreen ==
  /\ phase = "implement"
  /\ phase' = "verify"
  /\ verify_pass' = TRUE
  /\ prop_ok' = TRUE
  /\ UNCHANGED <<plan_ready, review_verdict, builder_model, reviewer_model, privacy_clean>>

VerifyFailLoop ==
  /\ phase = "verify"
  /\ phase' = "implement"
  /\ verify_pass' = FALSE
  /\ review_verdict' = "none"
  /\ UNCHANGED <<plan_ready, prop_ok, builder_model, reviewer_model, privacy_clean>>

ReviewApprove ==
  /\ phase = "verify"
  /\ verify_pass = TRUE
  /\ prop_ok = TRUE
  /\ phase' = "review"
  /\ review_verdict' = "approve"
  /\ reviewer_model' = "pro"
  /\ privacy_clean' = TRUE
  /\ UNCHANGED <<plan_ready, verify_pass, prop_ok, builder_model>>

ReviewChangesLoop ==
  /\ phase = "review"
  /\ phase' = "implement"
  /\ review_verdict' = "changes"
  /\ verify_pass' = FALSE
  /\ UNCHANGED <<plan_ready, prop_ok, builder_model, reviewer_model, privacy_clean>>

GateShip ==
  /\ phase = "review"
  /\ plan_ready = TRUE
  /\ verify_pass = TRUE
  /\ prop_ok = TRUE
  /\ review_verdict = "approve"
  /\ reviewer_model # builder_model
  /\ privacy_clean = TRUE
  /\ phase' = "ship"
  /\ UNCHANGED <<plan_ready, verify_pass, prop_ok, review_verdict, builder_model, reviewer_model, privacy_clean>>

StartNextCycle ==
  /\ phase = "ship"
  /\ phase' = "discover"
  /\ plan_ready' = FALSE
  /\ verify_pass' = FALSE
  /\ prop_ok' = FALSE
  /\ review_verdict' = "none"
  /\ builder_model' = "none"
  /\ reviewer_model' = "none"
  /\ privacy_clean' = FALSE

Next ==
  \/ FinishDualPlan
  \/ BlockIrreversible
  \/ ResolveBlocked
  \/ ImplementWorktree
  \/ VerifyGreen
  \/ VerifyFailLoop
  \/ ReviewApprove
  \/ ReviewChangesLoop
  \/ GateShip
  \/ StartNextCycle

Spec == Init /\ [][Next]_<<phase, plan_ready, verify_pass, prop_ok, review_verdict, builder_model, reviewer_model, privacy_clean>>

NoShipWithoutVerify ==
  (phase = "ship") => (verify_pass = TRUE /\ prop_ok = TRUE)

NoShipWithoutApprove ==
  (phase = "ship") => (review_verdict = "approve")

CrossModelReview ==
  (phase = "ship") => (reviewer_model # builder_model /\ reviewer_model # "none")

PrivacyCleanAtShip ==
  (phase = "ship") => (privacy_clean = TRUE)

====
