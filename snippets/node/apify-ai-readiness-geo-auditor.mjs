const URL = "https://api.apify.com/v2/acts/0xnut6~apify-ai-readiness-geo-auditor/run-sync-get-dataset-items";
const payload = {"urls": ["https://apify.com", "https://stripe.com"], "checkWellKnown": true, "checkPromptInjection": true, "maxConcurrency": 5, "timeoutSeconds": 12};
const res = await fetch(URL, {
  method: "POST",
  headers: { Authorization: "Bearer " + process.env.APIFY_TOKEN, "Content-Type": "application/json" },
  body: JSON.stringify(payload),
});
if (!res.ok) throw new Error('Apify HTTP ' + res.status + ': ' + (await res.text()));
const items = await res.json(); // array of dataset items
console.log(JSON.stringify(items, null, 2));
