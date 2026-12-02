---- MODULE VlmDrawingGateLoop ----
EXTENDS Integers

VARIABLES stage, has_defect, bom_parity, conf_ok

Init ==
  /\ stage = "ingest"
  /\ has_defect \in BOOLEAN
  /\ bom_parity \in BOOLEAN
  /\ conf_ok \in BOOLEAN

GroundRegions ==
  /\ stage = "ingest"
  /\ stage' = "ground"
  /\ UNCHANGED <<has_defect, bom_parity, conf_ok>>

Crop1800px ==
  /\ stage = "ground"
  /\ stage' = "crop_1800"
  /\ UNCHANGED <<has_defect, bom_parity, conf_ok>>

RunChecks ==
  /\ stage = "crop_1800"
  /\ stage' = "verify"
  /\ UNCHANGED <<has_defect, bom_parity, conf_ok>>

AutoPass ==
  /\ stage = "verify"
  /\ ~has_defect
  /\ bom_parity
  /\ conf_ok
  /\ stage' = "auto_pass"
  /\ UNCHANGED <<has_defect, bom_parity, conf_ok>>

RouteHumanQueue ==
  /\ stage = "verify"
  /\ (has_defect \/ ~bom_parity \/ ~conf_ok)
  /\ stage' = "human_queue"
  /\ UNCHANGED <<has_defect, bom_parity, conf_ok>>

HumanResolveLoop ==
  /\ stage = "human_queue"
  /\ stage' = "ingest"
  /\ has_defect' = FALSE
  /\ bom_parity' = TRUE
  /\ conf_ok' = TRUE

NextPlate ==
  /\ stage = "auto_pass"
  /\ stage' = "ingest"
  /\ has_defect' \in BOOLEAN
  /\ bom_parity' \in BOOLEAN
  /\ conf_ok' \in BOOLEAN

Next ==
  \/ GroundRegions
  \/ Crop1800px
  \/ RunChecks
  \/ AutoPass
  \/ RouteHumanQueue
  \/ HumanResolveLoop
  \/ NextPlate

Spec == Init /\ [][Next]_<<stage, has_defect, bom_parity, conf_ok>>

ZeroSilentEscapes ==
  (stage = "auto_pass") => (~has_defect /\ bom_parity /\ conf_ok)

====
