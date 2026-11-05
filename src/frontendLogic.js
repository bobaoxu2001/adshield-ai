const numberFormatter = new Intl.NumberFormat("en-US");
const moneyFormatter = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function isMissingValue(value) {
  return value === null || value === undefined || value === "";
}

function finiteNumber(value) {
  if (isMissingValue(value)) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

export function displayCount(value, unavailable = "—") {
  const number = finiteNumber(value);
  return number === null ? unavailable : numberFormatter.format(number);
}

export function displayPercent(value, unavailable = "—") {
  const number = finiteNumber(value);
  if (number === null) return unavailable;
  const percentage = number * 100;
  const digits = number > 0 && number < 0.01 ? 1 : 0;
  return `${percentage.toFixed(digits)}%`;
}

export function displayMoney(value, unavailable = "—") {
  const number = finiteNumber(value);
  return number === null ? unavailable : moneyFormatter.format(number);
}

export function displayUnit(value, unit, unavailable = "—") {
  const number = finiteNumber(value);
  return number === null ? unavailable : `${numberFormatter.format(number)} ${unit}`;
}

export function displayScale100(value, unavailable = "—") {
  const number = finiteNumber(value);
  return number === null ? unavailable : `${Math.round(number * 100)} / 100`;
}

export function displayProbe(probe, unavailable = "Unavailable") {
  if (isMissingValue(probe)) return unavailable;
  if (typeof probe === "string" || typeof probe === "number") return String(probe);
  if (typeof probe !== "object") return unavailable;
  const checkedAt = probe.checked_at || probe.observed_at || probe.timestamp;
  const target = probe.target;
  return [checkedAt, target].filter((value) => !isMissingValue(value)).join(" · ") || unavailable;
}

export function displayProbeResult(probe, explicitResult, unavailable = "Result unavailable") {
  if (!isMissingValue(explicitResult)) return String(explicitResult).replaceAll("_", " ");
  if (probe && typeof probe === "object" && typeof probe.passed === "boolean") {
    return probe.passed ? "passed" : "failed";
  }
  return unavailable;
}

export function shouldApplyRequest(requestId, latestRequestId, aborted = false) {
  return !aborted && requestId === latestRequestId;
}

export function heldoutScenarioCount(payload) {
  const candidates = [
    payload?.holdout_set?.candidate_v2_1?.scenario_count,
    payload?.holdout_set?.v1?.scenario_count,
    payload?.scenario_count,
  ];
  const value = candidates.find((candidate) => !isMissingValue(candidate));
  return finiteNumber(value);
}

export function modelAssistanceUnavailableMessage(status) {
  const messages = {
    disabled_public_demo:
      "Optional model assistance is disabled in the public demo. No model call is made and no output is fabricated.",
    disabled_server:
      "Optional model assistance is disabled by server configuration. No model call is made and no output is fabricated.",
    unavailable_no_key:
      "No provider API key is configured. No model call is made and no output is fabricated.",
  };
  return (
    messages[status] ||
    "Optional model assistance is unavailable. No model call is made and no output is fabricated."
  );
}

export function resolveCfpbCounts(overview = {}) {
  const source = overview.sources?.find((item) => item.key === "cfpb") || {};
  return {
    total: overview.cfpb_derived_cases ?? source.records ?? null,
    publicNarratives:
      overview.cfpb_public_narrative_cases ?? source.public_narrative_records ?? null,
    structuredSummaries:
      overview.cfpb_structured_summary_cases ?? source.structured_summary_records ?? null,
  };
}

export function caseTextPresentation(record = {}) {
  const source = String(record.source || "").toUpperCase();
  const kind = String(record.text_kind || "").toLowerCase();
  const isCfpb = source === "CFPB" || String(record.case_id || "").startsWith("cfpb-");
  const isPublicNarrative =
    kind === "public_narrative" || (isCfpb && record.has_public_narrative === true);
  const isStructuredSummary =
    kind === "structured_summary" || (isCfpb && record.has_public_narrative === false);

  if (kind === "authorized_ad_creative") {
    return {
      badge: "SOURCE RECORD",
      heading: record.text_label || "Authorized ad creative",
      availability: "Authorized creative available",
      provenance:
        record.text_provenance || "Authorized source creative retained for analyst review.",
      tone: "policy",
    };
  }

  if (isPublicNarrative) {
    return {
      badge: "PUBLIC NARRATIVE",
      heading: record.text_label || "Public consumer narrative",
      availability: "Source text available",
      provenance:
        record.text_provenance ||
        "Original public consumer complaint narrative published by the CFPB.",
      tone: "approve",
    };
  }
  if (isStructuredSummary) {
    return {
      badge: "STRUCTURED SUMMARY",
      heading: record.text_label || "Structured complaint summary",
      availability: "Product / issue fields only",
      provenance:
        record.text_provenance ||
        "Generated from CFPB product and issue fields; this is not consumer-authored narrative text.",
      tone: "medium",
    };
  }
  if (isCfpb) {
    return {
      badge: "PROVENANCE UNAVAILABLE",
      heading: record.text_label || "Complaint text",
      availability: "Evidence scope unavailable",
      provenance:
        record.text_provenance ||
        "The API did not identify whether this text is a public narrative or a structured summary.",
      tone: "neutral",
    };
  }
  return {
    badge: "SOURCE RECORD",
    heading: record.text_label || "Source record",
    availability: "Source record available",
    provenance: record.text_provenance || "Source-scoped record supplied by the public API.",
    tone: "policy",
  };
}
