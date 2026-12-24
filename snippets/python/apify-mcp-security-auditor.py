import json, os, urllib.request
URL = "https://api.apify.com/v2/acts/0xnut6~apify-mcp-security-auditor/run-sync-get-dataset-items"
payload = {"targets": ["modelcontextprotocol/servers", "https://example.com/.well-known/mcp.json"], "maxConcurrency": 5, "timeoutSeconds": 12}
headers = {"Authorization": "Bearer " + os.environ["APIFY_TOKEN"], "Content-Type": "application/json"}
req = urllib.request.Request(URL, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
with urllib.request.urlopen(req, timeout=300) as resp:
    items = json.load(resp)  # list of dataset items
for item in items:
    print(json.dumps(item, ensure_ascii=False))
