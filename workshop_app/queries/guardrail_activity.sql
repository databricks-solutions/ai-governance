-- Guardrail activity - blocked/failed requests from a governed endpoint's inference table.
--
-- Unity Gateway inference tables do NOT expose a dedicated guardrail-decision column, so the
-- inspect both status and response: a structured refusal can arrive with HTTP 200.
-- These are candidate records, not automatic proof of guardrail enforcement. A NULL status
-- can also be incomplete telemetry. Rows can take up to an hour to land; enable logging
-- on the endpoint (it needs an external-storage catalog).
--
-- Placeholder:
--   ${table} - the inference-table name, catalog.schema.<prefix>_payload
--              (e.g. main.ai_governance_workshop.workshop_governed_payload)

SELECT event_time,
       requester,
       status_code,
       destination_model,
       substr(request, 1, 400)  AS request_excerpt,
       substr(response, 1, 400) AS response_excerpt
FROM ${table}
WHERE status_code IS NULL OR status_code >= 400
   OR lower(CAST(response AS STRING)) LIKE '%content_filter%'
   OR lower(CAST(response AS STRING)) LIKE '%"guardrail"%'
   OR lower(CAST(response AS STRING)) LIKE '%"refusal"%'
ORDER BY event_time DESC
LIMIT 10
