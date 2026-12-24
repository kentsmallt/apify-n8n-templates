const URL = "https://api.apify.com/v2/acts/0xnut6~apify-email-mx-verifier/run-sync-get-dataset-items";
const payload = {"emails": ["hello@example.com", "google.com", "test@mailinator.com", "user@gmial.com"], "domains": [], "maxConcurrency": 20, "dnsTimeoutSeconds": 5};
const res = await fetch(URL, {
  method: "POST",
  headers: { Authorization: "Bearer " + process.env.APIFY_TOKEN, "Content-Type": "application/json" },
  body: JSON.stringify(payload),
});
if (!res.ok) throw new Error('Apify HTTP ' + res.status + ': ' + (await res.text()));
const items = await res.json(); // array of dataset items
console.log(JSON.stringify(items, null, 2));
