import assert from "node:assert/strict";
import { TailnetEdgeRouter } from "./src/tailnet_router.mjs";

const router = new TailnetEdgeRouter(
  ["operator@example.org", "edge-worker@example.org"],
  async (req, who) => ({
    status: 200,
    body: { ok: true, caller: who.loginName, path: req.path },
  })
);

// 1. Unknown peer fails closed with 403
const r1 = await router.handleTailnetRequest(
  { path: "/api/edge/telemetry" },
  { loginName: "untrusted@external.net" }
);
assert.equal(r1.status, 403);

// 2. Missing identity fails closed
const r2 = await router.handleTailnetRequest({ path: "/api/edge/telemetry" }, null);
assert.equal(r2.status, 403);

// 3. Allowlisted tailnet peer cannot reach non-edge paths
const r3 = await router.handleTailnetRequest(
  { path: "/admin/raw-shell" },
  { loginName: "operator@example.org" }
);
assert.equal(r3.status, 404);

// 4. Allowlisted peer reaching edge API succeeds
const r4 = await router.handleTailnetRequest(
  { path: "/api/edge/telemetry" },
  { loginName: "edge-worker@example.org" }
);
assert.equal(r4.status, 200);
assert.equal(r4.body.caller, "edge-worker@example.org");

console.log(JSON.stringify({ tailnet_router_tests_passed: 4 }));
