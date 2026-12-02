---- MODULE RackCoolingSafety ----
EXTENDS Integers

VARIABLES state, flowOk, leakLatched, busVoltageOk, tempTrip, sensorFresh

Init ==
  /\ state = "STANDBY"
  /\ flowOk \in BOOLEAN
  /\ leakLatched \in BOOLEAN
  /\ busVoltageOk \in BOOLEAN
  /\ tempTrip \in BOOLEAN
  /\ sensorFresh \in BOOLEAN

SampleRack ==
  /\ state \in {"STANDBY", "POWER_ON"}
  /\ flowOk' \in BOOLEAN
  /\ leakLatched' \in {leakLatched, TRUE}
  /\ busVoltageOk' \in BOOLEAN
  /\ tempTrip' \in BOOLEAN
  /\ sensorFresh' \in BOOLEAN
  /\ state' = IF (flowOk' /\ ~leakLatched' /\ busVoltageOk' /\ ~tempTrip' /\ sensorFresh')
              THEN state
              ELSE "HV_CONT_OPEN"

EnablePower ==
  /\ state = "STANDBY"
  /\ flowOk = TRUE
  /\ leakLatched = FALSE
  /\ busVoltageOk = TRUE
  /\ tempTrip = FALSE
  /\ sensorFresh = TRUE
  /\ state' = "POWER_ON"
  /\ UNCHANGED <<flowOk, leakLatched, busVoltageOk, tempTrip, sensorFresh>>

FaultOpenContactor ==
  /\ state = "POWER_ON"
  /\ (flowOk = FALSE \/ leakLatched = TRUE \/ busVoltageOk = FALSE \/ tempTrip = TRUE \/ sensorFresh = FALSE)
  /\ state' = "HV_CONT_OPEN"
  /\ UNCHANGED <<flowOk, leakLatched, busVoltageOk, tempTrip, sensorFresh>>

MaintReset ==
  /\ state = "HV_CONT_OPEN"
  /\ state' = "STANDBY"
  /\ flowOk' = TRUE
  /\ leakLatched' = FALSE
  /\ busVoltageOk' = TRUE
  /\ tempTrip' = FALSE
  /\ sensorFresh' = TRUE

Next ==
  \/ SampleRack
  \/ EnablePower
  \/ FaultOpenContactor
  \/ MaintReset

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
