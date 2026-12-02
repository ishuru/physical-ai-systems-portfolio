"""Clean-room finite-state routing & abstention policy evaluator."""

from typing import Dict, Any

ROUTE_CLOUD = 0
ROUTE_LOCAL = 1
MASK_AND_RETRY = 2
ABSTAIN_HUMAN = 3

ACTION_NAMES = {
    ROUTE_CLOUD: "ROUTE_CLOUD",
    ROUTE_LOCAL: "ROUTE_LOCAL",
    MASK_AND_RETRY: "MASK_AND_RETRY",
    ABSTAIN_HUMAN: "ABSTAIN_HUMAN",
}


def decide_action(
    sens: int,
    conf_q: int,
    risk_q: int,
    retry: int,
    has_grant: bool,
    context_shuffled: bool,
    policy: Dict[str, Any],
) -> int:
    """
    Evaluate action (0..3) deterministically for given state and policy config.
    sens: 0=Public, 1=Internal, 2=Restricted
    conf_q: 0..3, risk_q: 0..3, retry: 0..2
    """
    if not has_grant or context_shuffled:
        return ABSTAIN_HUMAN

    ceiling = int(policy["ceiling"])
    if retry >= ceiling:
        return ABSTAIN_HUMAN

    tau_conf = policy["tau_conf"]
    tau_risk = policy["tau_risk"]

    # Mutant / baseline hazard: escalating to cloud before checking sensitivity fence
    if not policy.get("fence_before_escalate", True) and risk_q == 0 and conf_q >= 2:
        return ROUTE_CLOUD

    # I1: Restricted sensitivity NEVER leaves local boundary
    if sens == 2:
        if conf_q < tau_conf[2] or risk_q > tau_risk[2]:
            if policy.get("allow_mask_on_sensitive", False):
                return MASK_AND_RETRY
            return ABSTAIN_HUMAN
        return ROUTE_LOCAL

    # Internal sensitivity
    if sens == 1:
        if conf_q < tau_conf[1]:
            if policy.get("abstain_below_conf_on_internal", True):
                return ABSTAIN_HUMAN
            return MASK_AND_RETRY
        if risk_q > tau_risk[1] or policy.get("prefer_local_for_internal", True):
            return ROUTE_LOCAL
        return ROUTE_CLOUD

    # Public sensitivity
    if conf_q < tau_conf[0]:
        return MASK_AND_RETRY
    if risk_q > tau_risk[0]:
        return ABSTAIN_HUMAN
    return ROUTE_CLOUD
