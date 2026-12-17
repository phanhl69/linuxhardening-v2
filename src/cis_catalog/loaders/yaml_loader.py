"""Hardened YAML loading and path traversal protection (Section 13.5)."""

from __future__ import annotations

from collections.abc import Hashable
from pathlib import Path
from typing import Any, cast

import yaml

DEFAULT_MAX_YAML_BYTES = 5 * 1024 * 1024  # 5 MiB
DEFAULT_MAX_YAML_DEPTH = 32
DEFAULT_MAX_YAML_NODES = 50_000


class YAMLLoadError(Exception):
    """Base error raised for unsafe or malformed YAML inputs."""

    def __init__(
        self,
        message: str,
        *,
        file_path: str | Path | None = None,
        line: int | None = None,
        column: int | None = None,
    ) -> None:
        self.file_path = str(file_path) if file_path is not None else None
        self.line = line
        self.column = column
        location = ""
        if self.file_path:
            location = f" in {self.file_path}"
        if line is not None:
            location += f" (line {line}" + (f", column {column})" if column is not None else ")")
        super().__init__(f"{message}{location}")


class DuplicateYAMLKeyError(YAMLLoadError):
    """Raised when a YAML mapping contains duplicate keys."""


class UnsafeYAMLTagError(YAMLLoadError):
    """Raised when YAML contains disallowed or custom tags such as ``!!python/...``."""


class YAMLResourceLimitError(YAMLLoadError):
    """Raised when YAML input exceeds size, depth, or node-count safety bounds."""


class PathTraversalError(ValueError):
    """Raised when a file path attempts to escape its permitted root directory."""


def resolve_safe_path(base_dir: str | Path, target_path: str | Path) -> Path:
    """Resolve ``target_path`` and verify it stays strictly within ``base_dir``.

    Defends against ``..`` traversal and symlinks pointing outside ``base_dir``.
    """
    target_str = str(target_path)
    if "\x00" in target_str:
        raise PathTraversalError("Null byte detected in path")

    base_resolved = Path(base_dir).resolve(strict=False)
    candidate = Path(target_path)
    if not candidate.is_absolute():
        candidate = base_resolved / candidate

    target_resolved = candidate.resolve(strict=False)
    if not target_resolved.is_relative_to(base_resolved):
        raise PathTraversalError(
            f"Path {target_path!s} resolves to {target_resolved}, "
            f"outside permitted base directory {base_resolved}"
        )
    return target_resolved


class StrictSafeLoader(yaml.SafeLoader):
    """Subclass of ``yaml.SafeLoader`` enforcing duplicate-key and tag safety."""

    def __init__(self, stream: Any, *, source_path: str | Path | None = None) -> None:
        super().__init__(stream)
        self.source_path = str(source_path) if source_path is not None else None


def _construct_mapping_no_duplicates(
    loader: StrictSafeLoader,
    node: yaml.MappingNode,
    deep: bool = False,
) -> dict[Any, Any]:
    if not isinstance(node, yaml.MappingNode):
        raise YAMLLoadError(
            f"Expected a YAML mapping node, got {type(node).__name__}",
            file_path=loader.source_path,
            line=node.start_mark.line + 1 if node.start_mark else None,
            column=node.start_mark.column + 1 if node.start_mark else None,
        )

    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)  # type: ignore[no-untyped-call]
        if not isinstance(key, Hashable):
            raise YAMLLoadError(
                f"Unhashable YAML mapping key: {key!r}",
                file_path=loader.source_path,
                line=key_node.start_mark.line + 1 if key_node.start_mark else None,
                column=key_node.start_mark.column + 1 if key_node.start_mark else None,
            )
        if key in mapping:
            raise DuplicateYAMLKeyError(
                f"Duplicate YAML key {key!r}",
                file_path=loader.source_path,
                line=key_node.start_mark.line + 1 if key_node.start_mark else None,
                column=key_node.start_mark.column + 1 if key_node.start_mark else None,
            )
        value = loader.construct_object(value_node, deep=deep)  # type: ignore[no-untyped-call]
        mapping[key] = value
    return mapping


def _construct_undefined_reject(loader: StrictSafeLoader, node: yaml.Node) -> Any:
    raise UnsafeYAMLTagError(
        f"Disallowed or unsupported YAML tag {node.tag!r}",
        file_path=loader.source_path,
        line=node.start_mark.line + 1 if node.start_mark else None,
        column=node.start_mark.column + 1 if node.start_mark else None,
    )


StrictSafeLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_mapping_no_duplicates,
)
StrictSafeLoader.add_constructor(cast(Any, None), _construct_undefined_reject)


def _check_yaml_complexity(
    value: Any,
    *,
    max_depth: int,
    max_nodes: int,
    file_path: str | Path | None,
) -> None:
    """Iteratively verify depth and expanded node count to mitigate YAML bombs."""
    stack: list[tuple[Any, int]] = [(value, 1)]
    seen_nodes = 0
    while stack:
        current, depth = stack.pop()
        seen_nodes += 1
        if seen_nodes > max_nodes:
            raise YAMLResourceLimitError(
                f"YAML expanded node count exceeds limit ({max_nodes})",
                file_path=file_path,
            )
        if depth > max_depth:
            raise YAMLResourceLimitError(
                f"YAML nesting depth exceeds limit ({max_depth})",
                file_path=file_path,
            )
        if isinstance(current, dict):
            for k, v in current.items():
                stack.append((k, depth + 1))
                stack.append((v, depth + 1))
        elif isinstance(current, list):
            for item in current:
                stack.append((item, depth + 1))


def load_yaml_string(
    content: str,
    *,
    source_path: str | Path | None = None,
    max_bytes: int = DEFAULT_MAX_YAML_BYTES,
    max_depth: int = DEFAULT_MAX_YAML_DEPTH,
    max_nodes: int = DEFAULT_MAX_YAML_NODES,
) -> Any:
    """Parse a YAML string using ``StrictSafeLoader`` with resource limits."""
    encoded_size = len(content.encode("utf-8"))
    if encoded_size > max_bytes:
        raise YAMLResourceLimitError(
            f"YAML content size ({encoded_size} bytes) exceeds limit ({max_bytes} bytes)",
            file_path=source_path,
        )

    loader = StrictSafeLoader(content, source_path=source_path)
    try:
        data = loader.get_single_data()
    except YAMLLoadError:
        raise
    except yaml.constructor.ConstructorError as exc:
        mark = exc.problem_mark
        line = mark.line + 1 if mark else None
        col = mark.column + 1 if mark else None
        if exc.problem and "could not determine a constructor for the tag" in exc.problem:
            raise UnsafeYAMLTagError(
                f"Disallowed YAML tag: {exc.problem}",
                file_path=source_path,
                line=line,
                column=col,
            ) from exc
        raise YAMLLoadError(
            f"YAML construction error: {exc}",
            file_path=source_path,
            line=line,
            column=col,
        ) from exc
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        raise YAMLLoadError(
            f"YAML syntax error: {exc}",
            file_path=source_path,
            line=mark.line + 1 if mark else None,
            column=mark.column + 1 if mark else None,
        ) from exc
    finally:
        loader.dispose()  # type: ignore[no-untyped-call]

    _check_yaml_complexity(
        data,
        max_depth=max_depth,
        max_nodes=max_nodes,
        file_path=source_path,
    )
    return data


def load_yaml_file(
    file_path: str | Path,
    *,
    base_dir: str | Path | None = None,
    max_bytes: int = DEFAULT_MAX_YAML_BYTES,
    max_depth: int = DEFAULT_MAX_YAML_DEPTH,
    max_nodes: int = DEFAULT_MAX_YAML_NODES,
) -> Any:
    """Safely load a YAML file from disk with optional root-directory confinement."""
    target = (
        resolve_safe_path(base_dir, file_path)
        if base_dir is not None
        else Path(file_path).resolve(strict=False)
    )
    if not target.exists():
        raise FileNotFoundError(f"YAML file not found: {target}")
    if not target.is_file():
        raise YAMLLoadError("Target path is not a regular file", file_path=target)

    file_size = target.stat().st_size
    if file_size > max_bytes:
        raise YAMLResourceLimitError(
            f"YAML file size ({file_size} bytes) exceeds limit ({max_bytes} bytes)",
            file_path=target,
        )

    text = target.read_text(encoding="utf-8")
    return load_yaml_string(
        text,
        source_path=target,
        max_bytes=max_bytes,
        max_depth=max_depth,
        max_nodes=max_nodes,
    )
