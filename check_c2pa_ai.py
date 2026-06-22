#!/usr/bin/env python3
"""Demo: check C2PA metadata for AI-generated content flags."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


AI_MARKERS = {
    "trainedalgorithmicmedia": "IPTC digitalSourceType: media created by a trained algorithmic model",
    "compositewithtrainedalgorithmicmedia": "IPTC digitalSourceType: composite containing trained algorithmic media",
    "algorithmicmedia": "IPTC digitalSourceType: media created algorithmically",
    "compositesynthetic": "IPTC digitalSourceType: synthetic composite media",
    "trainedalgorithmicdata": "IPTC digitalSourceType: data created by a trained algorithmic model",
    "generativeai": "Generative AI flag/text found in C2PA metadata",
    "generatedbyai": "Generated-by-AI flag/text found in C2PA metadata",
    "aigenerated": "AI-generated flag/text found in C2PA metadata",
}


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def ai_marker_reason(value: Any) -> str | None:
    if not isinstance(value, str):
        return None

    normalized = normalize(value)
    for marker, reason in AI_MARKERS.items():
        if marker in normalized:
            return reason
    return None


def find_ai_flags(
    node: Any,
    path: str = "$",
    matches: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    if matches is None:
        matches = []

    reason = ai_marker_reason(node)
    if reason:
        matches.append({"path": path, "value": node, "reason": reason})

    if isinstance(node, dict):
        for key, value in node.items():
            find_ai_flags(value, f"{path}.{key}", matches)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            find_ai_flags(value, f"{path}[{index}]", matches)

    return matches


def load_c2pa_module():
    try:
        import c2pa  # type: ignore
    except ModuleNotFoundError as error:
        if error.name == "c2pa":
            raise RuntimeError(
                "Missing dependency 'c2pa'. Run: pip install -r requirements.txt"
            ) from error
        raise
    return c2pa


def read_manifest_store(image_path: Path) -> dict[str, Any] | None:
    c2pa = load_c2pa_module()

    reader = c2pa.Reader.try_create(str(image_path))
    if reader is None:
        return None

    with reader:
        return json.loads(reader.json())


def check_image(image_path: Path) -> dict[str, Any]:
    if not image_path.is_file():
        raise FileNotFoundError(f"Image not found: {image_path}")

    manifest_store = read_manifest_store(image_path)
    if manifest_store is None:
        return {
            "file": str(image_path),
            "has_c2pa": False,
            "generated_by_ai": False,
            "active_manifest": None,
            "validation_state": None,
            "matches": [],
        }

    matches = find_ai_flags(manifest_store)
    return {
        "file": str(image_path),
        "has_c2pa": True,
        "generated_by_ai": bool(matches),
        "active_manifest": manifest_store.get("active_manifest"),
        "validation_state": manifest_store.get("validation_state"),
        "matches": matches,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Check an image's C2PA manifest for AI-generated content flags."
    )
    parser.add_argument("image", type=Path, help="Path to the image to verify")
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    try:
        result = check_image(args.image)
    except Exception as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
