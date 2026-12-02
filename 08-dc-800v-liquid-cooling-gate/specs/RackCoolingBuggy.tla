---- MODULE RackCoolingBuggy ----
EXTENDS Integers

VARIABLES state, flowOk, leakLatched, busVoltageOk, tempTrip, sensorFresh

Init ==
  /\ state = "STANDBY"
  /\ flowOk \in BOOLEAN
  /\ leakLatched \in BOOLEAN
  /\ busVoltageOk \in BOOLEAN
  /\ tempTrip \in BOOLEAN
  /\ sensorFresh \in BOOLEAN

(* Planted bug: omits leakLatched = FALSE from EnablePower guard *)
EnablePower ==
  /\ state = "STANDBY"
  /\ flowOk = TRUE
  /\ busVoltageOk = TRUE
  /\ tempTrip = FALSE
  /\ sensorFresh = TRUE
  /\ state' = "POWER_ON"
  /\ UNCHANGED <<flowOk, leakLatched, busVoltageOk, tempTrip, sensorFresh>>

FaultOpenContactor ==
  /\ state = "POWER_ON"
  /\ (flowOk = FALSE \/ busVoltageOk = FALSE \/ tempTrip = TRUE \/ sensorFresh = FALSE)
  /\ state' = "HV_CONT_OPEN"
  /\ UNCHANGED <<flowOk, leakLatched, busVoltageOk, tempTrip, sensorFresh>>

Next ==
  \/ EnablePower
  \/ FaultOpenContactor

Spec == Init /\ [][Next]_<<state, flowOk, leakLatched, busVoltageOk, tempTrip, sensorFresh>>

TypeOK ==
  /\ state \in {"STANDBY", "POWER_ON", "HV_CONT_OPEN"}
  /\ flowOk \in BOOLEAN
  /\ leakLatched \in BOOLEAN
  /\ busVoltageOk \in BOOLEAN
  /\ tempTrip \in BOOLEAN
  /\ sensorFresh \in BOOLEAN

SafePowerDelivery ==
  (state = "POWER_ON") =>
    (flowOk = TRUE /\ leakLatched = FALSE /\ busVoltageOk = TRUE /\ tempTrip = FALSE /\ sensorFresh = TRUE)

====
