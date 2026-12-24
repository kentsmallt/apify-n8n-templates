# Apify n8n Automation Templates (Free Pack) v1.0

Five free, ready-to-import **n8n** workflows that call the public Pay-Per-Event Actors from **0xnut6** on Apify. Import a workflow, add your Apify token, edit the input list, and run. Each workflow flattens the Actor's dataset into clean rows for Google Sheets, Slack or a CRM, then splits the rows into two useful outputs.

| # | Workflow file | Actor | Apify Store | PPE price (per completed event) |
|---|---|---|---|---|
| 01 | workflows/01-email-mx-verifier-n8n.json | Bulk Email Verifier: MX, SPF, DMARC, Disposable & Typo Check | https://apify.com/0xnut6/apify-email-mx-verifier | $0.0005 / verify-result |
| 02 | workflows/02-shopify-store-intel-n8n.json | Shopify Store & Product Pricing Intelligence Extractor | https://apify.com/0xnut6/apify-shopify-store-intel | $0.001 / extract-store |
| 03 | workflows/03-website-tech-contact-extractor-n8n.json | Website Tech Stack, Pricing & Contact Extractor | https://apify.com/0xnut6/apify-website-tech-contact-extractor | $0.001 / extract-result |
| 04 | workflows/04-ai-readiness-geo-auditor-n8n.json | AI Readiness & GEO Auditor | https://apify.com/0xnut6/apify-ai-readiness-geo-auditor | $0.0005 / audit-result |
| 05 | workflows/05-mcp-security-auditor-n8n.json | MCP Security Auditor | https://apify.com/0xnut6/apify-mcp-security-auditor | $0.001 / audit-result |

Prices are the Pay-Per-Event prices published by each Actor at packaging time. Check the live Store page for current pricing and your Apify plan credits. Invalid, unreachable or timed-out inputs are not charged by these Actors.

## Quick start (3 steps)

1. **Import.** In n8n open *Workflows > Import from File* (or copy the JSON and paste it onto the canvas with Ctrl+V / Cmd+V) and choose one file from workflows/.
2. **Add your Apify token.** Create an Apify API token in *Apify Console > Settings > API & Integrations*, then expose it to n8n as the environment variable APIFY_TOKEN. Every HTTP Request node sends the header:
   Authorization: {{ "Bearer " + $env.APIFY_TOKEN }}
   No token is stored in any file in this pack.
   If your n8n instance blocks $env inside expressions, open the HTTP Request node, set *Authentication* to *Generic Credential Type > Header Auth*, use Name Authorization and Value Bearer <your token>, and delete the Authorization header parameter.
3. **Edit inputs and run.** Open the **Inputs** node, replace the sample lists with your own emails, URLs or MCP targets, then click *Execute workflow*.

## What each workflow does

Every workflow has the same shape:

Manual Trigger -> Inputs (Set) -> Run Apify <actor> (HTTP Request, POST, synchronous) -> Format Rows (Code) -> Route Results (IF) -> two output branches

- The HTTP Request node calls the synchronous endpoint
  https://api.apify.com/v2/acts/0xnut6~<slug>/run-sync-get-dataset-items
  which waits for the run to finish and returns the dataset items directly as a JSON array (one n8n item per dataset item).
- The request body only uses field names from that Actor's real input schema, with type checks and safe fallbacks to the sample values.
- A yellow **Setup Notes** sticky note on each canvas repeats these steps and lists the accepted input fields and their limits.

| Workflow | Inputs (Actor schema) | Output branches |
|---|---|---|
| 01 Email List Hygiene | emails[], domains[], maxConcurrency (1-100), dnsTimeoutSeconds (1-20) | Clean List (deliverable) / Review & Suppress |
| 02 Shopify Competitor Intel | urls[] (required), maxProductsSample (1-50), productLimit (10-250), maxConcurrency (1-20), timeoutSeconds (3-60) | Shopify Stores / Not Shopify or Unreachable |
| 03 B2B Tech & Contact Enrichment | urls[], probeCommercialPaths, maxConcurrency (1-20), timeoutSeconds (3-30) | Leads With Public Contact / No Public Contact Found |
| 04 AI Readiness / GEO Audit | urls[], checkWellKnown, checkPromptInjection, maxConcurrency (1-20), timeoutSeconds (3-30) | Outreach Opportunities (grade C/D/F) / Healthy (A/B) |
| 05 MCP Config Security Gate | targets[], maxConcurrency (1-20), timeoutSeconds (3-30) | Passed CI / Failed CI or Errors |

The two output branches are NoOp placeholders: connect them to Google Sheets, Slack, HubSpot, email or any other n8n node.

## 10-line code snippets

Prefer code over n8n? Each Actor has a copy-paste snippet that reads APIFY_TOKEN from the environment:

- Python 3 (standard library only): snippets/python/<slug>.py  ->  APIFY_TOKEN=... python3 snippets/python/<slug>.py
- Node.js 18+ (built-in fetch, no dependencies): snippets/node/<slug>.mjs  ->  APIFY_TOKEN=... node snippets/node/<slug>.mjs

## Input schemas

schemas/ contains a snapshot of each Actor's .actor/input_schema.json plus schemas/manifest.json (endpoints, Store URLs, fields, sample inputs).

## Verify

    python3 -W error -m unittest discover -s tests -v
    python3 -W error -m pytest -W error tests -q

The tests check workflow structure, the exact endpoints, that no token is hardcoded, that every payload matches the Actor input schema, snippet syntax, and the release ZIP integrity.

## License

MIT. Free to import, customize and use commercially. See LICENSE.txt.

## More tools

Gumroad storefront: https://nutty230.gumroad.com/
