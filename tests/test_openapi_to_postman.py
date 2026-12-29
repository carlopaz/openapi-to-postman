"""Tests for the OpenAPI to Postman converter."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "petstore.json"

sys.path.insert(0, str(ROOT))
from openapi_to_postman import build_collection, load_spec  # noqa: E402


def test_load_spec():
    spec = load_spec(EXAMPLE)
    assert spec["info"]["title"] == "Studio API Example"
    assert len(spec["paths"]) == 2


def test_build_collection_groups_and_requests():
    collection = build_collection(load_spec(EXAMPLE))
    assert collection["info"]["schema"].endswith("/collection.json")
    assert len(collection["item"]) == 1
    assert collection["item"][0]["name"] == "Pets"

    requests = collection["item"][0]["item"]
    assert len(requests) == 3
    assert [r["request"]["method"] for r in requests] == ["GET", "POST", "GET"]
    assert requests[0]["request"]["url"]["query"][0]["key"] == "limit"
    assert all(len(r["event"][0]["script"]["exec"]) == 6 for r in requests)


def test_ref_is_resolved_into_json_body():
    collection = build_collection(load_spec(EXAMPLE), "https://sandbox.example.org/api")
    create = collection["item"][0]["item"][1]["request"]
    assert create["url"]["raw"] == "https://sandbox.example.org/api/pets"
    assert create["url"]["host"] == ["sandbox.example.org"]
    assert json.loads(create["body"]["raw"]) == {
        "name": "Luna",
        "age": 0,
        "vaccinated": True,
    }


def test_cli_writes_collection_and_rejects_invalid_spec(tmp_path):
    out = tmp_path / "collection.json"
    result = subprocess.run(
        [sys.executable, "openapi_to_postman.py", str(EXAMPLE), "-o", str(out)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert "OK: 3 requests written" in result.stdout
    assert len(json.loads(out.read_text(encoding="utf-8"))["item"][0]["item"]) == 3

    bad = tmp_path / "bad.json"
    bad.write_text("{}", encoding="utf-8")
    failed = subprocess.run(
        [sys.executable, "openapi_to_postman.py", str(bad), "-o", str(out)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert failed.returncode == 1
    assert "missing 'paths'" in failed.stderr
