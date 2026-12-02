---- MODULE HilWatchdogBuggy ----
EXTENDS Integers

VARIABLES state, canFresh, crcOk, tempTrip, overCurrentLatch

Init ==
  /\ state = "STANDBY"
  /\ canFresh \in BOOLEAN
  /\ crcOk \in BOOLEAN
  /\ tempTrip \in BOOLEAN
  /\ overCurrentLatch \in BOOLEAN

(* Planted bug: omits canFresh from EnableTorque guard so stale CAN frames allow torque *)
EnableTorque ==
  /\ state = "STANDBY"
  /\ crcOk = TRUE
  /\ tempTrip = FALSE
  /\ overCurrentLatch = FALSE
  /\ state' = "TORQUE_ENABLED"
  /\ UNCHANGED <<canFresh, crcOk, tempTrip, overCurrentLatch>>

FaultStop ==
  /\ state = "TORQUE_ENABLED"
  /\ (crcOk = FALSE \/ tempTrip = TRUE \/ overCurrentLatch = TRUE)
  /\ state' = "SAFE_TORQUE_OFF"
  /\ UNCHANGED <<canFresh, crcOk, tempTrip, overCurrentLatch>>

Next ==
  \/ EnableTorque
  \/ FaultStop

Spec == Init /\ [][Next]_<<state, canFresh, crcOk, tempTrip, overCurrentLatch>>

TypeOK ==
  /\ state \in {"STANDBY", "TORQUE_ENABLED", "SAFE_TORQUE_OFF"}
  /\ canFresh \in BOOLEAN
  /\ crcOk \in BOOLEAN
  /\ tempTrip \in BOOLEAN
  /\ overCurrentLatch \in BOOLEAN

SafeTorqueOffOnFault ==
  (state = "TORQUE_ENABLED") =>
    (canFresh = TRUE /\ crcOk = TRUE /\ tempTrip = FALSE /\ overCurrentLatch = FALSE)

====
