import test from "node:test";
import assert from "node:assert/strict";

import {
  caseTextPresentation,
  displayCount,
  displayMoney,
  displayPercent,
  displayProbe,
  displayProbeResult,
  displayScale100,
  displayUnit,
  heldoutScenarioCount,
  modelAssistanceUnavailableMessage,
  resolveCfpbCounts,
  shouldApplyRequest,
} from "./frontendLogic.js";

test("missing display values stay unavailable while measured zero survives", () => {
  assert.equal(displayCount(null), "—");
  assert.equal(displayCount(0), "0");
  assert.equal(displayPercent(undefined), "—");
  assert.equal(displayPercent(0), "0%");
  assert.equal(displayMoney(null), "—");
  assert.equal(displayMoney(0), "$0.00");
  assert.equal(displayUnit(undefined, "ms"), "—");
  assert.equal(displayUnit(0, "ms"), "0 ms");
  assert.equal(displayScale100(null), "—");
  assert.equal(displayScale100(0), "0 / 100");
  assert.equal(displayScale100(0.685), "69 / 100");
});

test("only the latest non-aborted queue request may update state", () => {
  assert.equal(shouldApplyRequest(7, 8), false);
  assert.equal(shouldApplyRequest(8, 8), true);
  assert.equal(shouldApplyRequest(8, 8, true), false);
});

test("availability probe objects render as text instead of React children", () => {
  const probe = {
    checked_at: "2026-08-31T02:52:17Z",
    target: "https://adshield-ai-seven.vercel.app",
    passed: false,
  };
  assert.equal(displayProbe(probe), "2026-08-31T02:52:17Z · https://adshield-ai-seven.vercel.app");
  assert.equal(displayProbeResult(probe), "failed");
  assert.equal(displayProbeResult(probe, "probe_failed"), "probe failed");
  assert.equal(displayProbe(null), "Unavailable");
});

test("held-out count is read from the response rather than a UI constant", () => {
  assert.equal(
    heldoutScenarioCount({ holdout_set: { candidate_v2_1: { scenario_count: 23 } } }),
    23,
  );
  assert.equal(heldoutScenarioCount({ holdout_set: { v1: { scenario_count: 11 } } }), 11);
  assert.equal(heldoutScenarioCount({}), null);
});

test("model-assistance empty state reports the actual control boundary", () => {
  assert.match(modelAssistanceUnavailableMessage("disabled_public_demo"), /public demo/);
  assert.match(modelAssistanceUnavailableMessage("disabled_server"), /server configuration/);
  assert.match(modelAssistanceUnavailableMessage("unavailable_no_key"), /No provider API key/);
  assert.doesNotMatch(modelAssistanceUnavailableMessage("disabled_server"), /No provider API key/);
});

test("CFPB overview counts prefer the dynamic contract and retain unknowns", () => {
  assert.deepEqual(
    resolveCfpbCounts({
      cfpb_derived_cases: 956,
      cfpb_public_narrative_cases: 249,
      cfpb_structured_summary_cases: 707,
    }),
    { total: 956, publicNarratives: 249, structuredSummaries: 707 },
  );
  assert.deepEqual(resolveCfpbCounts({}), {
    total: null,
    publicNarratives: null,
    structuredSummaries: null,
  });
});

test("CFPB text kinds cannot collapse structured summaries into narratives", () => {
  assert.equal(
    caseTextPresentation({ source: "CFPB", text_kind: "public_narrative" }).badge,
    "PUBLIC NARRATIVE",
  );
  assert.equal(
    caseTextPresentation({ source: "CFPB", text_kind: "structured_summary" }).badge,
    "STRUCTURED SUMMARY",
  );
  assert.equal(
    caseTextPresentation({ source: "CFPB", text_kind: "structured_summary" }).availability,
    "Product / issue fields only",
  );
  assert.equal(
    caseTextPresentation({
      source: "Meta",
      has_public_narrative: false,
      text_kind: "authorized_ad_creative",
    }).badge,
    "SOURCE RECORD",
  );
  assert.equal(caseTextPresentation({ source: "CFPB" }).badge, "PROVENANCE UNAVAILABLE");
});
