---- MODULE HilWatchdogSafety ----
EXTENDS Integers

VARIABLES state, canFresh, crcOk, tempTrip, overCurrentLatch

Init ==
  /\ state = "STANDBY"
  /\ canFresh \in BOOLEAN
  /\ crcOk \in BOOLEAN
  /\ tempTrip \in BOOLEAN
  /\ overCurrentLatch \in BOOLEAN

SampleBus ==
  /\ state \in {"STANDBY", "TORQUE_ENABLED"}
  /\ canFresh' \in BOOLEAN
  /\ crcOk' \in BOOLEAN
  /\ tempTrip' \in BOOLEAN
  /\ overCurrentLatch' \in {overCurrentLatch, TRUE}
  /\ state' = IF (canFresh' /\ crcOk' /\ ~tempTrip' /\ ~overCurrentLatch')
              THEN state
              ELSE "SAFE_TORQUE_OFF"

EnableTorque ==
  /\ state = "STANDBY"
  /\ canFresh = TRUE
  /\ crcOk = TRUE
  /\ tempTrip = FALSE
  /\ overCurrentLatch = FALSE
  /\ state' = "TORQUE_ENABLED"
  /\ UNCHANGED <<canFresh, crcOk, tempTrip, overCurrentLatch>>

FaultStop ==
  /\ state = "TORQUE_ENABLED"
  /\ (canFresh = FALSE \/ crcOk = FALSE \/ tempTrip = TRUE \/ overCurrentLatch = TRUE)
  /\ state' = "SAFE_TORQUE_OFF"
  /\ UNCHANGED <<canFresh, crcOk, tempTrip, overCurrentLatch>>

ExplicitReset ==
  /\ state = "SAFE_TORQUE_OFF"
  /\ state' = "STANDBY"
  /\ canFresh' = TRUE
  /\ crcOk' = TRUE
  /\ tempTrip' = FALSE
  /\ overCurrentLatch' = FALSE

Next ==
  \/ SampleBus
  \/ EnableTorque
  \/ FaultStop
  \/ ExplicitReset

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
