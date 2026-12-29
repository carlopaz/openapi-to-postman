#!/usr/bin/env python3
"""Convert an OpenAPI 3.x specification into a Postman Collection v2.1."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

try:
    import yaml
except ImportError:
    yaml = None

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


def load_spec(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in {".yaml", ".yml"}:
        if yaml is None:
            raise RuntimeError("PyYAML is required to read YAML specs: pip install PyYAML")
        data = yaml.safe_load(text)
    else:
        data = json.loads(text)
    if not isinstance(data, dict) or "paths" not in data:
        raise ValueError("The file does not look like an OpenAPI specification (missing 'paths').")
    return data


def resolve_ref(ref: str, spec: dict[str, Any]) -> Any:
    if not ref.startswith("#/"):
        return {}
    node: Any = spec
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(node, dict) or part not in node:
            return {}
        node = node[part]
    return node


def sample_from_schema(schema: Any, spec: dict[str, Any], depth: int = 0) -> Any:
    if not isinstance(schema, dict) or depth > 6:
        return None
    if "$ref" in schema:
        return sample_from_schema(resolve_ref(schema["$ref"], spec), spec, depth + 1)
    if "example" in schema:
        return schema["example"]
    if "default" in schema:
        return schema["default"]
    kind = schema.get("type")
    if isinstance(schema.get("enum"), list) and schema["enum"]:
        return schema["enum"][0]
    if kind == "object" or "properties" in schema:
        props = schema.get("properties") or {}
        return {key: sample_from_schema(value, spec, depth + 1) for key, value in props.items()}
    if kind == "array":
        return [sample_from_schema(schema.get("items", {}), spec, depth + 1)]
    return {"string": "string", "integer": 0, "number": 0, "boolean": True}.get(kind, None)


def base_url(spec: dict[str, Any], override: str | None = None) -> str:
    if override:
        return override.rstrip("/")
    servers = spec.get("servers") or []
    if servers and isinstance(servers[0], dict) and servers[0].get("url"):
        return str(servers[0]["url"]).rstrip("/")
    return "https://api.example.com"


def build_request(
    method: str,
    path: str,
    operation: dict[str, Any],
    spec: dict[str, Any],
    root: str,
) -> dict[str, Any]:
    params = (spec.get("paths", {}).get(path, {}).get("parameters") or []) + (
        operation.get("parameters") or []
    )
    headers = [{"key": "Accept", "value": "application/json"}]
    if method in {"post", "put", "patch"}:
        headers.append({"key": "Content-Type", "value": "application/json"})
    for param in params:
        if param.get("in") == "header" and param.get("name"):
            headers.append({"key": param["name"], "value": "string"})

    parsed = urlparse(root)
    host = parsed.netloc or root
    full_path = parsed.path.rstrip("/") + path
    url: dict[str, Any] = {
        "raw": root + path,
        "host": [host],
        "path": [part for part in full_path.split("/") if part],
    }
    if parsed.scheme:
        url["protocol"] = parsed.scheme

    query = [
        {"key": param["name"], "value": "string", "disabled": not bool(param.get("required"))}
        for param in params
        if param.get("in") == "query" and param.get("name")
    ]
    if query:
        url["query"] = query
        url["raw"] += "?" + "&".join(f"{item['key']}={item['value']}" for item in query)

    body = None
    content = (operation.get("requestBody") or {}).get("content") or {}
    media = content.get("application/json") or next(iter(content.values()), None)
    if media:
        payload = sample_from_schema(media.get("schema", {}), spec)
        if payload is not None:
            body = {
                "mode": "raw",
                "raw": json.dumps(payload, ensure_ascii=False, indent=2),
                "options": {"raw": {"language": "json"}},
            }

    return {
        "method": method.upper(),
        "header": headers,
        "url": url,
        **({"body": body} if body else {}),
        "description": operation.get("description", ""),
    }


def build_collection(spec: dict[str, Any], override: str | None = None) -> dict[str, Any]:
    root = base_url(spec, override)
    info = spec.get("info", {})
    groups: dict[str, list[dict[str, Any]]] = {}

    for path, path_item in (spec.get("paths") or {}).items():
        if not isinstance(path_item, dict):
            continue
        for method, operation in path_item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            tag = (operation.get("tags") or ["General"])[0]
            name = operation.get("summary") or f"{method.upper()} {path}"
            groups.setdefault(tag, []).append(
                {
                    "name": name,
                    "request": build_request(method, path, operation, spec, root),
                    "event": [
                        {
                            "listen": "test",
                            "script": {
                                "exec": [
                                    "pm.test('Status code is successful', () => {",
                                    "    pm.expect(pm.response.code).to.be.below(400);",
                                    "});",
                                    "pm.test('Response time is under 2s', () => {",
                                    "    pm.expect(pm.response.responseTime).to.be.below(2000);",
                                    "});",
                                ],
                                "type": "text/javascript",
                            },
                        }
                    ],
                }
            )

    return {
        "info": {
            "name": info.get("title", "OpenAPI Collection"),
            "description": info.get("description", "Generated by openapi-to-postman"),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "item": [{"name": tag, "item": items} for tag, items in groups.items()],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert OpenAPI 3.x JSON/YAML to a Postman v2.1 collection."
    )
    parser.add_argument("spec", type=Path, help="Path to the OpenAPI JSON or YAML file")
    parser.add_argument(
        "-o", "--output", type=Path, default=Path("collection.json"), help="Output file (default: collection.json)"
    )
    parser.add_argument("--base-url", help="Override the server URL from the spec")
    args = parser.parse_args(argv)

    try:
        spec = load_spec(args.spec)
        collection = build_collection(spec, args.base_url)
        args.output.write_text(json.dumps(collection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    count = sum(len(group["item"]) for group in collection["item"])
    print(f"OK: {count} requests written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
