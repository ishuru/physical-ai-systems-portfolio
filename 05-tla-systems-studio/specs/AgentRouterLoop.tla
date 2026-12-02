---- MODULE AgentRouterLoop ----
EXTENDS Integers

VARIABLES job_class, route, temp, cooled

Init ==
  /\ job_class = "none"
  /\ route = "idle"
  /\ temp \in {74, 80, 84}
  /\ cooled = TRUE

SpawnPublic ==
  /\ route = "idle"
  /\ job_class' = "public"
  /\ route' = "queued"
  /\ UNCHANGED <<temp, cooled>>

SpawnPrivate ==
  /\ route = "idle"
  /\ job_class' = "private"
  /\ route' = "queued"
  /\ UNCHANGED <<temp, cooled>>

AdmitPublicCloud ==
  /\ route = "queued"
  /\ job_class = "public"
  /\ route' = "cloud"
  /\ UNCHANGED <<job_class, temp, cooled>>

AdmitLocal ==
  /\ route \in {"queued", "deferred"}
  /\ temp <= 82
  /\ cooled = TRUE
  /\ route' = "local"
  /\ temp' = temp + 2
  /\ UNCHANGED <<job_class, cooled>>

DeferThermal ==
  /\ route = "queued"
  /\ (temp > 82 \/ cooled = FALSE)
  /\ route' = "deferred"
  /\ cooled' = FALSE
  /\ UNCHANGED <<job_class, temp>>

CoolDown ==
  /\ route = "deferred"
  /\ temp' = 74
  /\ cooled' = TRUE
  /\ UNCHANGED <<job_class, route>>

CompleteJob ==
  /\ route \in {"cloud", "local"}
  /\ route' = "idle"
  /\ job_class' = "none"
  /\ UNCHANGED <<temp, cooled>>

Next ==
  \/ SpawnPublic
  \/ SpawnPrivate
  \/ AdmitPublicCloud
  \/ AdmitLocal
  \/ DeferThermal
  \/ CoolDown
  \/ CompleteJob

Spec == Init /\ [][Next]_<<job_class, route, temp, cooled>>

TypeOK ==
  /\ job_class \in {"none", "public", "private"}
  /\ route \in {"idle", "queued", "local", "cloud", "deferred"}
  /\ temp \in 74..86
  /\ cooled \in BOOLEAN

PrivacyFence ==
  ~(job_class = "private" /\ route = "cloud")

ThermalCeiling ==
  (route = "local") => (temp <= 84 /\ cooled = TRUE)

====
