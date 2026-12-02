---- MODULE AgentRouterBuggy ----
EXTENDS Integers

VARIABLES job_class, route, temp

Init ==
  /\ job_class \in {"public", "private"}
  /\ route = "idle"
  /\ temp = 74

\* Deliberate bug: missing job_class = "public" guard before routing to cloud.
AdmitCloudBuggy ==
  /\ route = "idle"
  /\ route' = "cloud"
  /\ UNCHANGED <<job_class, temp>>

Complete ==
  /\ route = "cloud"
  /\ route' = "idle"
  /\ UNCHANGED <<job_class, temp>>

Next ==
  \/ AdmitCloudBuggy
  \/ Complete

Spec == Init /\ [][Next]_<<job_class, route, temp>>

PrivacyFence ==
  ~(job_class = "private" /\ route = "cloud")

====
