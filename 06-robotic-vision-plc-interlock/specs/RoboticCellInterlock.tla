---- MODULE RoboticCellInterlock ----
EXTENDS Integers

VARIABLES state, clamp_locked, fiducial_ok, glare_fault, heartbeat_ok

Init ==
  /\ state = "IDLE"
  /\ clamp_locked \in BOOLEAN
  /\ fiducial_ok \in BOOLEAN
  /\ glare_fault \in BOOLEAN
  /\ heartbeat_ok \in BOOLEAN

StartInspect ==
  /\ state = "IDLE"
  /\ state' = "INSPECT"
  /\ clamp_locked' \in BOOLEAN
  /\ fiducial_ok' \in BOOLEAN
  /\ glare_fault' \in BOOLEAN
  /\ heartbeat_ok' \in BOOLEAN

PassInterlock ==
  /\ state = "INSPECT"
  /\ clamp_locked = TRUE
  /\ fiducial_ok = TRUE
  /\ glare_fault = FALSE
  /\ heartbeat_ok = TRUE
  /\ state' = "VERIFIED"
  /\ UNCHANGED <<clamp_locked, fiducial_ok, glare_fault, heartbeat_ok>>

TriggerEStop ==
  /\ state \in {"INSPECT", "VERIFIED", "WELDING"}
  /\ (clamp_locked = FALSE \/ fiducial_ok = FALSE \/ glare_fault = TRUE \/ heartbeat_ok = FALSE)
  /\ state' = "E_STOP"
  /\ UNCHANGED <<clamp_locked, fiducial_ok, glare_fault, heartbeat_ok>>

BeginWeld ==
  /\ state = "VERIFIED"
  /\ clamp_locked = TRUE
  /\ fiducial_ok = TRUE
  /\ glare_fault = FALSE
  /\ heartbeat_ok = TRUE
  /\ state' = "WELDING"
  /\ UNCHANGED <<clamp_locked, fiducial_ok, glare_fault, heartbeat_ok>>

FinishWeld ==
  /\ state = "WELDING"
  /\ state' = "IDLE"
  /\ UNCHANGED <<clamp_locked, fiducial_ok, glare_fault, heartbeat_ok>>

ResetFault ==
  /\ state = "E_STOP"
  /\ state' = "IDLE"
  /\ clamp_locked' = FALSE
  /\ fiducial_ok' = FALSE
  /\ glare_fault' = FALSE
  /\ heartbeat_ok' = TRUE

Next ==
  \/ StartInspect
  \/ PassInterlock
  \/ TriggerEStop
  \/ BeginWeld
  \/ FinishWeld
  \/ ResetFault

Spec == Init /\ [][Next]_<<state, clamp_locked, fiducial_ok, glare_fault, heartbeat_ok>>

TypeOK ==
  /\ state \in {"IDLE", "INSPECT", "VERIFIED", "WELDING", "E_STOP"}
  /\ clamp_locked \in BOOLEAN
  /\ fiducial_ok \in BOOLEAN
  /\ glare_fault \in BOOLEAN
  /\ heartbeat_ok \in BOOLEAN

ZeroCollision ==
  (state = "WELDING") => (clamp_locked = TRUE /\ fiducial_ok = TRUE /\ glare_fault = FALSE /\ heartbeat_ok = TRUE)

====
