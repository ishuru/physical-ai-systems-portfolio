/**
 * Clean-room Cloudflare Durable Object + Tailscale Identity Router reference.
 * Enforces allowlisted tailnet peer identity (`who.loginName`) and fails closed
 * on unauthorized callers or private non-routable actions.
 */

export class TailnetEdgeRouter {
  constructor(allowlistedPeers, upstreamHandler) {
    this.allowlist = new Set(allowlistedPeers);
    this.upstreamHandler = upstreamHandler;
  }

  async handleTailnetRequest(req, who) {
    if (!who || typeof who.loginName !== "string" || !this.allowlist.has(who.loginName)) {
      return { status: 403, body: { error: "forbidden_tailnet_peer" } };
    }
    if (!req || !req.path || !req.path.startsWith("/api/edge/")) {
      return { status: 404, body: { error: "route_not_exposed" } };
    }
    return await this.upstreamHandler(req, who);
  }
}
