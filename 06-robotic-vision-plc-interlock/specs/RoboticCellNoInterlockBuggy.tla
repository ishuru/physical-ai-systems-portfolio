---- MODULE RoboticCellNoInterlockBuggy ----
EXTENDS Integers

VARIABLES state, clamp_locked, fiducial_ok, glare_fault, heartbeat_ok

Init ==
  /\ state = "IDLE"
  /\ clamp_locked = FALSE
  /\ fiducial_ok = TRUE
  /\ glare_fault = TRUE
  /\ heartbeat_ok = TRUE

NaiveInspect ==
  /\ state = "IDLE"
  /\ state' = "WELDING"
  /\ UNCHANGED <<clamp_locked, fiducial_ok, glare_fault, heartbeat_ok>>

Finish ==
  /\ state = "WELDING"
  /\ state' = "IDLE"
  /\ UNCHANGED <<clamp_locked, fiducial_ok, glare_fault, heartbeat_ok>>

Next == NaiveInspect \/ Finish

Spec == Init /\ [][Next]_<<state, clamp_locked, fiducial_ok, glare_fault, heartbeat_ok>>

TypeOK ==
  /\ state \in {"IDLE", "WELDING"}
  /\ clamp_locked \in BOOLEAN
  /\ fiducial_ok \in BOOLEAN
  /\ glare_fault \in BOOLEAN
  /\ heartbeat_ok \in BOOLEAN

ZeroCollision ==
  (state = "WELDING") => (clamp_locked = TRUE /\ glare_fault = FALSE)

====
