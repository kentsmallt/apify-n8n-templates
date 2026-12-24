import json, os, urllib.request
URL = "https://api.apify.com/v2/acts/0xnut6~apify-email-mx-verifier/run-sync-get-dataset-items"
payload = {"emails": ["hello@example.com", "google.com", "test@mailinator.com", "user@gmial.com"], "domains": [], "maxConcurrency": 20, "dnsTimeoutSeconds": 5}
headers = {"Authorization": "Bearer " + os.environ["APIFY_TOKEN"], "Content-Type": "application/json"}
req = urllib.request.Request(URL, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
with urllib.request.urlopen(req, timeout=300) as resp:
    items = json.load(resp)  # list of dataset items
for item in items:
    print(json.dumps(item, ensure_ascii=False))
