"""Validation suite for the Apify n8n Automation Templates pack (stdlib only)."""
import ast
import hashlib
import json
import os
import py_compile
import re
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUGS = [
    "apify-email-mx-verifier",
    "apify-shopify-store-intel",
    "apify-website-tech-contact-extractor",
    "apify-ai-readiness-geo-auditor",
    "apify-mcp-security-auditor",
]
WORKFLOWS = {
    "apify-email-mx-verifier": "workflows/01-email-mx-verifier-n8n.json",
    "apify-shopify-store-intel": "workflows/02-shopify-store-intel-n8n.json",
    "apify-website-tech-contact-extractor": "workflows/03-website-tech-contact-extractor-n8n.json",
    "apify-ai-readiness-geo-auditor": "workflows/04-ai-readiness-geo-auditor-n8n.json",
    "apify-mcp-security-auditor": "workflows/05-mcp-security-auditor-n8n.json",
}
TOP_KEYS = {"name", "nodes", "connections", "active", "settings", "pinData", "meta", "tags"}
ZIP_PATH = ROOT / "release" / "apify-n8n-automation-templates-v1.0.zip"
SUMS_PATH = ROOT / "release" / "SHA256SUMS.txt"
FORBIDDEN = "0xnut6" + "." + "gumroad" + ".com"
TOKEN_PATTERNS = [
    re.compile(r"apify_api_[A-Za-z0-9]{10,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9_\-]{16,}"),
]


def load(rel):
    with open(ROOT / rel, encoding="utf-8") as fh:
        return json.load(fh)


def schema_for(slug):
    return load(f"schemas/{slug}.input_schema.json")


def validate_against_schema(payload, schema):
    """Minimal JSON-Schema checker for Apify input schemas. Returns list of errors."""
    errors = []
    if not isinstance(payload, dict):
        return ["payload is not an object"]
    props = schema.get("properties", {})
    for req in schema.get("required", []):
        if req not in payload:
            errors.append(f"missing required field {req}")
    for key, value in payload.items():
        if key not in props:
            errors.append(f"unknown field {key}")
            continue
        spec = props[key]
        t = spec.get("type")
        ok = {
            "array": isinstance(value, list),
            "boolean": isinstance(value, bool),
            "integer": isinstance(value, int) and not isinstance(value, bool),
            "number": isinstance(value, (int, float)) and not isinstance(value, bool),
            "string": isinstance(value, str),
            "object": isinstance(value, dict),
        }.get(t, True)
        if not ok:
            errors.append(f"{key}: expected {t}, got {type(value).__name__}")
            continue
        if "enum" in spec and value not in spec["enum"]:
            errors.append(f"{key}: {value!r} not in enum {spec['enum']}")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if "minimum" in spec and value < spec["minimum"]:
                errors.append(f"{key}: {value} < minimum {spec['minimum']}")
            if "maximum" in spec and value > spec["maximum"]:
                errors.append(f"{key}: {value} > maximum {spec['maximum']}")
        if isinstance(value, list):
            item_t = (spec.get("items") or {}).get("type")
            if spec.get("editor") == "stringList" or item_t == "string":
                for it in value:
                    if not isinstance(it, str):
                        errors.append(f"{key}: list item {it!r} is not a string")
    return errors


def inputs_from_set_node(wf):
    node = next(n for n in wf["nodes"] if n["name"] == "Inputs")
    out = {}
    for a in node["parameters"]["assignments"]["assignments"]:
        v = a["value"]
        if a["type"] == "array" and isinstance(v, str):
            v = json.loads(v[3:-2].strip() if v.startswith("={{") else v)
        out[a["name"]] = v
    return out


def eval_json_body(wf, http_node, json_input):
    """Evaluate the n8n jsonBody expression with Node.js for a given $json input."""
    body = http_node["parameters"]["jsonBody"]
    assert body.startswith("={{") and body.endswith("}}"), body
    expr = body[3:-2]
    script = (
        "const $json = JSON.parse(process.argv[1]);"
        "const out = (" + expr + ");"
        "process.stdout.write(typeof out === 'string' ? out : JSON.stringify(out));"
    )
    res = subprocess.run(["node", "-e", script, json.dumps(json_input)], capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        raise AssertionError(res.stderr)
    return json.loads(res.stdout)


def http_node_of(wf):
    nodes = [n for n in wf["nodes"] if n["type"] == "n8n-nodes-base.httpRequest"]
    assert len(nodes) == 1
    return nodes[0]


def python_payload(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign) and any(getattr(t, "id", None) == "payload" for t in stmt.targets):
            return ast.literal_eval(stmt.value)
    raise AssertionError(f"no payload assignment in {path}")


def node_payload(path):
    text = path.read_text(encoding="utf-8")
    m = re.search(r"const payload = (\{.*?\});", text, re.S)
    assert m, f"no payload in {path}"
    return json.loads(m.group(1))


def all_text_files():
    for p in sorted(ROOT.rglob("*")):
        if p.is_file() and p.suffix != ".zip" and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts:
            yield p


class TestWorkflowStructure(unittest.TestCase):
    def test_five_workflow_files_exist(self):
        found = sorted(p.name for p in (ROOT / "workflows").glob("*.json"))
        self.assertEqual(found, sorted(Path(v).name for v in WORKFLOWS.values()))

    def test_top_level_keys_and_types(self):
        for slug, rel in WORKFLOWS.items():
            with self.subTest(slug=slug):
                wf = load(rel)
                self.assertTrue(TOP_KEYS.issubset(wf.keys()), TOP_KEYS - set(wf.keys()))
                self.assertIsInstance(wf["name"], str)
                self.assertIn(slug, wf["name"])
                self.assertIsInstance(wf["nodes"], list)
                self.assertGreaterEqual(len(wf["nodes"]), 6)
                self.assertIsInstance(wf["connections"], dict)
                self.assertIs(wf["active"], False)
                self.assertIsInstance(wf["settings"], dict)
                self.assertIsInstance(wf["pinData"], dict)
                self.assertIsInstance(wf["meta"], dict)
                self.assertIsInstance(wf["tags"], list)

    def test_unique_node_ids_and_names(self):
        for slug, rel in WORKFLOWS.items():
            with self.subTest(slug=slug):
                nodes = load(rel)["nodes"]
                ids = [n["id"] for n in nodes]
                names = [n["name"] for n in nodes]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertEqual(len(names), len(set(names)))
                for n in nodes:
                    self.assertRegex(n["id"], r"^[0-9a-f-]{36}$")
                    self.assertEqual(len(n["position"]), 2)
                    self.assertTrue(n["type"].startswith("n8n-nodes-base."))

    def test_connection_graph_has_no_dangling_nodes(self):
        for slug, rel in WORKFLOWS.items():
            with self.subTest(slug=slug):
                wf = load(rel)
                names = {n["name"] for n in wf["nodes"]}
                referenced = set()
                for src, outs in wf["connections"].items():
                    self.assertIn(src, names, f"dangling source {src}")
                    for output in outs["main"]:
                        for link in output:
                            self.assertIn(link["node"], names, f"dangling target {link['node']}")
                            self.assertEqual(link["type"], "main")
                            referenced.add(link["node"])
                            referenced.add(src)
                sticky = {n["name"] for n in wf["nodes"] if n["type"] == "n8n-nodes-base.stickyNote"}
                self.assertEqual(names - referenced, sticky, "every non-sticky node must be connected")

    def test_required_node_kinds(self):
        for slug, rel in WORKFLOWS.items():
            with self.subTest(slug=slug):
                types = [n["type"] for n in load(rel)["nodes"]]
                self.assertIn("n8n-nodes-base.manualTrigger", types)
                self.assertIn("n8n-nodes-base.set", types)
                self.assertIn("n8n-nodes-base.httpRequest", types)
                self.assertIn("n8n-nodes-base.code", types)
                self.assertIn("n8n-nodes-base.if", types)
                self.assertIn("n8n-nodes-base.stickyNote", types)

    def test_http_node_endpoint_method_and_version(self):
        for slug, rel in WORKFLOWS.items():
            with self.subTest(slug=slug):
                h = http_node_of(load(rel))
                self.assertEqual(h["typeVersion"], 4.2)
                p = h["parameters"]
                self.assertEqual(p["method"], "POST")
                self.assertEqual(p["url"], f"https://api.apify.com/v2/acts/0xnut6~{slug}/run-sync-get-dataset-items")
                self.assertTrue(p["sendBody"])
                self.assertEqual(p["specifyBody"], "json")
                headers = {x["name"]: x["value"] for x in p["headerParameters"]["parameters"]}
                self.assertEqual(headers["Authorization"], '={{ "Bearer " + $env.APIFY_TOKEN }}')
                self.assertEqual(headers["Content-Type"], "application/json")

    def test_code_nodes_are_valid_javascript(self):
        for slug, rel in WORKFLOWS.items():
            with self.subTest(slug=slug):
                for n in load(rel)["nodes"]:
                    if n["type"] == "n8n-nodes-base.code":
                        code = n["parameters"]["jsCode"]
                        wrapped = "(async function($input, $) {\n" + code + "\n})"
                        with tempfile.TemporaryDirectory() as td:
                            f = Path(td) / "code.js"
                            f.write_text(wrapped, encoding="utf-8")
                            res = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
                        self.assertEqual(res.returncode, 0, res.stderr)

    def test_code_nodes_execute_on_sample_items(self):
        samples = {
            "apify-email-mx-verifier": {"input": "a@b.com", "verdict": "deliverable", "spf": {"present": True}, "reasons": ["x"]},
            "apify-shopify-store-intel": {"domain": "x.com", "status": "ok", "isShopify": True, "priceStats": {"minPrice": 1}, "topVendors": [{"name": "V"}]},
            "apify-website-tech-contact-extractor": {"domain": "x.com", "status": "ok", "contactEmails": ["a@x.com"], "commercialLinks": {}, "socialProfiles": {}},
            "apify-ai-readiness-geo-auditor": {"domain": "x.com", "grade": "D", "aiCrawlers": {"blockedBots": []}, "topFixes": ["fix"]},
            "apify-mcp-security-auditor": {"target": "o/r", "status": "ok", "pass_ci": False, "findings": [{"severity": "high", "title": "t"}]},
        }
        expected_route = {
            "apify-email-mx-verifier": "clean",
            "apify-shopify-store-intel": "shopify",
            "apify-website-tech-contact-extractor": "lead",
            "apify-ai-readiness-geo-auditor": "opportunity",
            "apify-mcp-security-auditor": "fail",
        }
        for slug, rel in WORKFLOWS.items():
            with self.subTest(slug=slug):
                code = next(n for n in load(rel)["nodes"] if n["type"] == "n8n-nodes-base.code")["parameters"]["jsCode"]
                script = (
                    "const items = JSON.parse(process.argv[1]);"
                    "const $input = { all: () => items.map((j) => ({ json: j })) };"
                    "(async () => { const f = async function() {\n" + code + "\n};"
                    "process.stdout.write(JSON.stringify(await f())); })();"
                )
                res = subprocess.run(["node", "-e", script, json.dumps([samples[slug], {}])], capture_output=True, text=True, timeout=60)
                self.assertEqual(res.returncode, 0, res.stderr)
                rows = json.loads(res.stdout)
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0]["json"]["route"], expected_route[slug])
                for row in rows:
                    for v in row["json"].values():
                        self.assertNotIsInstance(v, (dict, list), "rows must be flat")


class TestPayloadSchemas(unittest.TestCase):
    def test_schema_snapshots_match_actor_repos_when_available(self):
        base = ROOT.parents[1]
        checked = 0
        for slug in SLUGS:
            live = base / slug / ".actor" / "input_schema.json"
            if live.exists():
                self.assertEqual(json.loads(live.read_text()), schema_for(slug), f"snapshot drift for {slug}")
                checked += 1
        self.assertIn(checked, (0, 5))

    def test_manifest_matches_schemas(self):
        manifest = load("schemas/manifest.json")
        self.assertEqual([a["slug"] for a in manifest["actors"]], SLUGS)
        for a in manifest["actors"]:
            s = schema_for(a["slug"])
            self.assertEqual(a["inputFields"], list(s["properties"]))
            self.assertEqual(a["required"], s.get("required", []))
            self.assertEqual(a["endpoint"], f"https://api.apify.com/v2/acts/0xnut6~{a['slug']}/run-sync-get-dataset-items")
            self.assertEqual(validate_against_schema(a["sampleInput"], s), [])

    def test_workflow_inputs_node_payload_matches_schema(self):
        for slug, rel in WORKFLOWS.items():
            with self.subTest(slug=slug):
                payload = inputs_from_set_node(load(rel))
                self.assertEqual(validate_against_schema(payload, schema_for(slug)), [])

    def test_workflow_json_body_evaluates_to_schema_valid_payload(self):
        for slug, rel in WORKFLOWS.items():
            with self.subTest(slug=slug):
                wf = load(rel)
                h = http_node_of(wf)
                configured = inputs_from_set_node(wf)
                # Case 1: Inputs node values flow through unchanged.
                self.assertEqual(eval_json_body(wf, h, configured), configured)
                # Case 2: empty input falls back to schema-valid defaults.
                fallback = eval_json_body(wf, h, {})
                self.assertEqual(validate_against_schema(fallback, schema_for(slug)), [])
                self.assertEqual(fallback, configured)
                # Body keys must be exactly schema fields.
                keys = re.findall(r'^\s+"([A-Za-z]+)"\s*:', h["parameters"]["jsonBody"], re.M)
                self.assertEqual(sorted(keys), sorted(schema_for(slug)["properties"]))

    def test_python_snippet_payloads_match_schema(self):
        for slug in SLUGS:
            with self.subTest(slug=slug):
                p = ROOT / "snippets" / "python" / f"{slug}.py"
                self.assertEqual(validate_against_schema(python_payload(p), schema_for(slug)), [])
                self.assertIn(f"https://api.apify.com/v2/acts/0xnut6~{slug}/run-sync-get-dataset-items", p.read_text())
                self.assertIn('os.environ["APIFY_TOKEN"]', p.read_text())

    def test_node_snippet_payloads_match_schema(self):
        for slug in SLUGS:
            with self.subTest(slug=slug):
                p = ROOT / "snippets" / "node" / f"{slug}.mjs"
                self.assertEqual(validate_against_schema(node_payload(p), schema_for(slug)), [])
                self.assertIn(f"https://api.apify.com/v2/acts/0xnut6~{slug}/run-sync-get-dataset-items", p.read_text())
                self.assertIn("process.env.APIFY_TOKEN", p.read_text())

    def test_validator_rejects_bad_payloads(self):
        s = schema_for("apify-shopify-store-intel")
        self.assertTrue(validate_against_schema({}, s))
        self.assertTrue(validate_against_schema({"urls": ["a"], "bogusKey": 1}, s))
        self.assertTrue(validate_against_schema({"urls": ["a"], "productLimit": 5}, s))
        self.assertTrue(validate_against_schema({"urls": ["a"], "maxConcurrency": 2.5}, s))
        self.assertTrue(validate_against_schema({"urls": "a"}, s))
        self.assertTrue(validate_against_schema({"urls": [1]}, s))


class TestSnippetsSyntax(unittest.TestCase):
    def test_python_snippets_compile(self):
        files = sorted((ROOT / "snippets" / "python").glob("*.py"))
        self.assertEqual(len(files), 5)
        with tempfile.TemporaryDirectory() as td:
            for f in files:
                with self.subTest(file=f.name):
                    ast.parse(f.read_text(encoding="utf-8"))
                    py_compile.compile(str(f), cfile=str(Path(td) / (f.stem + ".pyc")), doraise=True)
                    self.assertLessEqual(len(f.read_text().strip().splitlines()), 10)

    def test_node_snippets_pass_node_check(self):
        files = sorted((ROOT / "snippets" / "node").glob("*.mjs"))
        self.assertEqual(len(files), 5)
        for f in files:
            with self.subTest(file=f.name):
                res = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertLessEqual(len(f.read_text().strip().splitlines()), 10)


class TestHygiene(unittest.TestCase):
    def test_no_hardcoded_tokens(self):
        for p in all_text_files():
            text = p.read_text(encoding="utf-8", errors="replace")
            for pat in TOKEN_PATTERNS:
                self.assertIsNone(pat.search(text), f"possible token in {p}")

    def test_no_forbidden_domain_and_correct_storefront(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("https://nutty230.gumroad.com/", readme)
        for p in all_text_files():
            self.assertNotIn(FORBIDDEN, p.read_text(encoding="utf-8", errors="replace").lower(), str(p))

    def test_readme_links_all_store_pages(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for slug in SLUGS:
            self.assertIn(f"https://apify.com/0xnut6/{slug}", readme)
        self.assertIn("MIT", (ROOT / "LICENSE.txt").read_text(encoding="utf-8"))

    def test_no_junk_files(self):
        for p in ROOT.rglob("*"):
            if "release" in p.relative_to(ROOT).parts:
                continue
            self.assertNotIn(p.name, {"__pycache__", ".pytest_cache", ".DS_Store"})
            self.assertNotEqual(p.suffix, ".pyc")


def expected_zip_members():
    members = ["README.md", "LICENSE.txt"]
    members += [WORKFLOWS[s] for s in SLUGS]
    members += [f"snippets/python/{s}.py" for s in SLUGS]
    members += [f"snippets/node/{s}.mjs" for s in SLUGS]
    members += [f"schemas/{s}.input_schema.json" for s in SLUGS]
    members += ["schemas/manifest.json", "tests/test_apify_n8n_templates.py"]
    return sorted(members)


class TestReleaseZip(unittest.TestCase):
    def test_zip_exists_and_is_intact(self):
        self.assertTrue(ZIP_PATH.exists(), ZIP_PATH)
        with zipfile.ZipFile(ZIP_PATH) as zf:
            self.assertIsNone(zf.testzip())
            names = sorted(n for n in zf.namelist() if not n.endswith("/"))
        self.assertEqual(names, expected_zip_members())

    def test_zip_contents_match_source(self):
        with zipfile.ZipFile(ZIP_PATH) as zf:
            for name in expected_zip_members():
                self.assertEqual(zf.read(name), (ROOT / name).read_bytes(), name)

    def test_sha256_matches_sums_file(self):
        self.assertTrue(SUMS_PATH.exists())
        digest = hashlib.sha256(ZIP_PATH.read_bytes()).hexdigest()
        line = SUMS_PATH.read_text(encoding="utf-8").strip().splitlines()[0]
        self.assertEqual(line.split()[0], digest)
        self.assertEqual(line.split()[-1].lstrip("*"), ZIP_PATH.name)


if __name__ == "__main__":
    unittest.main()
