#!/usr/bin/env python3
"""Print a config value from ./content-intel.config.yaml (dotted key) or the
whole config as JSON; --validate checks it against schema/config.schema.json
(required keys + top-level JSON types + the client_slug pattern, all read
straight from the schema file — no jsonschema dependency, so nested-property
validation beyond the top level is not performed)."""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import cilib  # noqa: E402

SCHEMA_PATH = Path(__file__).parent.parent / "schema" / "config.schema.json"

_JSON_TYPE_MAP = {"string": str, "integer": int, "number": (int, float),
                   "boolean": bool, "object": dict, "array": list}


def load_schema():
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def get(cfg, dotted):
    cur = cfg
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def validate(cfg):
    errs = []
    schema = load_schema()
    required = schema.get("required", [])
    props = schema.get("properties", {})
    for k in required:
        prop = props.get(k, {})
        py_t = _JSON_TYPE_MAP.get(prop.get("type"))
        if k not in cfg:
            errs.append(f"missing key: {k}")
        elif py_t is not None and not isinstance(cfg[k], py_t):
            errs.append(f"{k}: expected {prop.get('type')}")
    slug_pattern = props.get("client_slug", {}).get("pattern", r"^[a-z0-9_-]+$")
    if "client_slug" in cfg and not re.fullmatch(slug_pattern, str(cfg["client_slug"])):
        errs.append(f"client_slug must match {slug_pattern}")
    vp = cfg.get("vault_path")
    if vp and not Path(vp).expanduser().exists():
        errs.append(f"vault_path does not exist: {vp}")
    wp = cfg.get("wiki_pipeline_root")
    if wp and not (Path(wp).expanduser() / "scripts" / "wikilib.py").exists():
        errs.append(f"wiki_pipeline_root has no scripts/wikilib.py: {wp}")
    return errs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("key", nargs="?")
    ap.add_argument("--config")
    ap.add_argument("--validate", action="store_true")
    a = ap.parse_args()
    cfg = cilib.load_config(a.config)
    if a.validate:
        errs = validate(cfg)
        print(json.dumps({"ok": not errs, "errors": errs, "config": cfg["_config_path"]}, indent=1))
        sys.exit(1 if errs else 0)
    if a.key:
        v = get(cfg, a.key)
        if v is None:
            sys.exit(2)
        print(v if isinstance(v, (str, int, float)) else json.dumps(v))
    else:
        cilib.jprint({k: v for k, v in cfg.items() if not k.startswith("_")})


if __name__ == "__main__":
    main()
