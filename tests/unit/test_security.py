"""Comprehensive security boundary tests covering Section 13.5 requirements."""

from __future__ import annotations

import ast
import re
import socket
import urllib.request
from pathlib import Path

import pytest
from tests.conftest import FIXTURES_DIR, REPO_ROOT, SCHEMAS_DIR

from cis_catalog.loaders import (
    CatalogLoader,
    DuplicateYAMLKeyError,
    PathTraversalError,
    StrictSafeLoader,
    UnsafeYAMLTagError,
    YAMLResourceLimitError,
    load_yaml_file,
    load_yaml_string,
    resolve_safe_path,
)
from cis_catalog.registry import BenchmarkRegistry, ProfileResolver
from cis_catalog.validators import CatalogValidator

pytestmark = [pytest.mark.unit, pytest.mark.security]

_SENSITIVE_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA|EC|DSA|OPENSSH|PGP|ENCRYPTED )?PRIVATE KEY-----"),
    re.compile(r"AWS_SECRET_ACCESS_KEY\s*[:=]"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]+"),
)


def _attr_chain(node: ast.AST) -> str | None:
    parts: list[str] = []
    curr: ast.AST = node
    while isinstance(curr, ast.Attribute):
        parts.append(curr.attr)
        curr = curr.value
    if isinstance(curr, ast.Name):
        parts.append(curr.id)
        return ".".join(reversed(parts))
    return None


def test_strict_safe_loader_rejects_python_and_custom_yaml_tags(
    security_fixtures_dir: Path,
) -> None:
    # Fixture containing !!python/object/apply:...
    with pytest.raises(UnsafeYAMLTagError):
        load_yaml_file(security_fixtures_dir / "python_tag.yaml")

    for payload in (
        "exploit: !!python/object/apply:os.system ['id']\n",
        "obj: !!python/object:builtins.dict {}\n",
        "custom: !arbitrary_tag value\n",
        "pair: !!python/tuple [1, 2]\n",
    ):
        loader = StrictSafeLoader(payload)
        try:
            with pytest.raises((UnsafeYAMLTagError, Exception)) as exc_info:
                loader.get_single_data()
            assert exc_info.type is not None
        finally:
            loader.dispose()

        with pytest.raises(UnsafeYAMLTagError):
            load_yaml_string(payload)


def test_strict_safe_loader_rejects_duplicate_keys_and_resource_bombs(
    security_fixtures_dir: Path,
) -> None:
    with pytest.raises(DuplicateYAMLKeyError):
        load_yaml_file(security_fixtures_dir / "duplicate_keys.yaml")

    with pytest.raises(DuplicateYAMLKeyError):
        load_yaml_string("root:\n  child: 1\n  child: 2\n")

    # Oversized payload (> max_bytes)
    with pytest.raises(YAMLResourceLimitError):
        load_yaml_string("key: " + ("a" * 512), max_bytes=256)

    # Deep nesting (> max_depth)
    deep = "".join("  " * i + "n:\n" for i in range(15)) + ("  " * 15) + "1\n"
    with pytest.raises(YAMLResourceLimitError):
        load_yaml_string(deep, max_depth=8)

    # Billion-laughs style anchor expansion (> max_nodes)
    alias_bomb = (
        "a: &a [1, 1, 1, 1, 1]\n"
        "b: &b [*a, *a, *a, *a, *a]\n"
        "c: &c [*b, *b, *b, *b, *b]\n"
        "d: &d [*c, *c, *c, *c, *c]\n"
    )
    with pytest.raises(YAMLResourceLimitError):
        load_yaml_string(alias_bomb, max_nodes=100)


def test_resolve_safe_path_blocks_traversal_null_bytes_and_escaping_symlinks(
    tmp_path: Path,
) -> None:
    root = tmp_path / "safe_root"
    root.mkdir()
    inside = root / "rule.yaml"
    inside.write_text("ok: true\n", encoding="utf-8")
    outside = tmp_path / "outside.yaml"
    outside.write_text("secret: true\n", encoding="utf-8")

    # Valid relative resolution works
    assert resolve_safe_path(root, "rule.yaml") == inside.resolve()

    # Traversal via ..
    for bad in ("../outside.yaml", "sub/../../outside.yaml", str(outside)):
        with pytest.raises(PathTraversalError):
            resolve_safe_path(root, bad)

    # Null byte injection
    with pytest.raises(PathTraversalError):
        resolve_safe_path(root, "rule.yaml\x00.txt")

    # Symlink escaping root
    escape_link = root / "escape.yaml"
    escape_link.symlink_to(outside)
    with pytest.raises(PathTraversalError):
        resolve_safe_path(root, escape_link)
    with pytest.raises(PathTraversalError):
        load_yaml_file(escape_link, base_dir=root)


def test_ast_scan_src_cis_catalog_has_no_unsafe_execution_calls() -> None:
    src_dir = REPO_ROOT / "src" / "cis_catalog"
    py_files = sorted(src_dir.rglob("*.py"))
    assert len(py_files) > 0

    for py_file in py_files:
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(py_file))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue

            if isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
                raise AssertionError(f"Forbidden {node.func.id}() in {py_file}:{node.lineno}")

            chain = _attr_chain(node.func)
            if chain in {"pickle.loads", "pickle.load", "os.system", "os.popen"}:
                raise AssertionError(f"Forbidden call {chain}() in {py_file}:{node.lineno}")

            if chain == "yaml.load":
                # yaml.load is only safe if Loader=yaml.SafeLoader / StrictSafeLoader is passed
                loader_kw = next((kw for kw in node.keywords if kw.arg == "Loader"), None)
                loader_chain = _attr_chain(loader_kw.value) if loader_kw else None
                if loader_chain not in {"yaml.SafeLoader", "SafeLoader", "StrictSafeLoader"}:
                    raise AssertionError(
                        f"Unsafe yaml.load() without SafeLoader in {py_file}:{node.lineno}"
                    )

            if chain and chain.startswith("subprocess."):
                for kw in node.keywords:
                    if (
                        kw.arg == "shell"
                        and isinstance(kw.value, ast.Constant)
                        and kw.value.value is True
                    ):
                        raise AssertionError(
                            f"subprocess call with shell=True in {py_file}:{node.lineno}"
                        )


def test_fixtures_and_benchmarks_contain_no_credentials_or_private_keys() -> None:
    scanned = 0
    for directory in (FIXTURES_DIR, REPO_ROOT / "benchmarks"):
        for path in directory.rglob("*"):
            if path.is_file():
                scanned += 1
                text = path.read_text(encoding="utf-8", errors="ignore")
                for pattern in _SENSITIVE_PATTERNS:
                    assert not pattern.search(text), (
                        f"Credential/private-key pattern {pattern.pattern!r} matched in {path}"
                    )
    assert scanned > 333


def test_core_catalog_operations_require_zero_network_calls(
    monkeypatch: pytest.MonkeyPatch,
    valid_catalog_dir: Path,
) -> None:
    def _deny_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("Network access is forbidden during offline catalog tests")

    monkeypatch.setattr(socket, "socket", _deny_network)
    monkeypatch.setattr(socket, "create_connection", _deny_network)
    monkeypatch.setattr(urllib.request, "urlopen", _deny_network)

    catalog = CatalogLoader().load_catalog(valid_catalog_dir, strict=True)
    report = CatalogValidator(schemas_dir=SCHEMAS_DIR).validate_catalog(catalog)
    assert report.valid is True

    registry = BenchmarkRegistry.from_catalog(catalog)
    bm = registry.get_benchmark("cis-ubuntu-24.04-lts", "2.0.0")
    assert bm is not None
    resolved = ProfileResolver().resolve(bm, "level-1-server")
    assert len(resolved.rule_uids) == 2
