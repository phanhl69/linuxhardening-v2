"""Profile resolution with inheritance, exclusions, and dependency checks."""

from __future__ import annotations

from cis_catalog.models.profile import ProfileDefinition, ResolvedProfile
from cis_catalog.models.rule import Rule
from cis_catalog.registry.benchmark_registry import BenchmarkEntry, cis_id_sort_key


class ProfileResolutionError(ValueError):
    """Raised when a profile cannot be resolved (unknown profile or cyclic inheritance)."""


class ProfileResolver:
    """Resolves CIS Benchmark profiles into deterministic ordered rule sets."""

    def resolve(
        self,
        benchmark: BenchmarkEntry,
        profile_identifier: str,
        *,
        include_dependencies: bool = False,
    ) -> ResolvedProfile:
        """Resolve ``profile_identifier`` (``profile_id`` or ``name``) for ``benchmark``."""
        profiles_by_key: dict[str, ProfileDefinition] = {}
        for prof in benchmark.profiles.values():
            profiles_by_key[prof.profile_id] = prof
            if prof.name:
                profiles_by_key[prof.name] = prof
            if prof.title:
                profiles_by_key[prof.title] = prof

        if profile_identifier not in profiles_by_key:
            # Support ad-hoc resolution when rules reference profile tokens directly
            # without dedicated profile YAML files, provided metadata lists the profile.
            known_meta = set(benchmark.metadata.profiles) if benchmark.metadata else set()
            if profile_identifier not in known_meta:
                raise ProfileResolutionError(
                    f"Unknown profile {profile_identifier!r} in benchmark "
                    f"{benchmark.benchmark_id} {benchmark.benchmark_version}"
                )
            matching_rules = [
                r
                for r in benchmark.rules
                if profile_identifier in r.profiles or profile_identifier in r.supported_profiles
            ]
            return ResolvedProfile(
                profile_id=profile_identifier,
                benchmark_id=benchmark.benchmark_id,
                benchmark_version=benchmark.benchmark_version,
                inheritance_chain=[profile_identifier],
                rule_uids=[r.rule_uid for r in matching_rules],
                rules=matching_rules,
            )

        target_profile = profiles_by_key[profile_identifier]
        chain = self._resolve_inheritance_chain(target_profile, profiles_by_key)

        chain_tokens: set[str] = set()
        explicit_includes: set[str] = set()
        explicit_excludes: set[str] = set()
        for prof in chain:
            chain_tokens.add(prof.profile_id)
            if prof.name:
                chain_tokens.add(prof.name)
            if prof.title:
                chain_tokens.add(prof.title)
            explicit_includes.update(prof.included_rules)
            explicit_excludes.update(prof.excluded_rules)

        selected: dict[str, Rule] = {}
        for rule in benchmark.rules:
            rule_tokens = set(rule.profiles) | set(rule.supported_profiles)
            if (
                rule.rule_uid in explicit_includes or bool(rule_tokens & chain_tokens)
            ) and rule.rule_uid not in explicit_excludes:
                selected[rule.rule_uid] = rule

        warnings: list[str] = []
        if include_dependencies:
            queue = list(selected.keys())
            while queue:
                uid = queue.pop(0)
                rule = selected[uid]
                for dep_uid in rule.dependencies:
                    if dep_uid in explicit_excludes:
                        warnings.append(
                            f"Rule {uid} depends on excluded rule {dep_uid}"
                        )
                        continue
                    if dep_uid not in selected:
                        dep_rule = benchmark.rules_by_uid.get(dep_uid)
                        if dep_rule is not None:
                            selected[dep_uid] = dep_rule
                            queue.append(dep_uid)
                        else:
                            warnings.append(
                                f"Rule {uid} depends on missing rule {dep_uid}"
                            )
        else:
            for uid, rule in selected.items():
                for dep_uid in rule.dependencies:
                    if dep_uid not in selected:
                        warnings.append(
                            f"Rule {uid} depends on {dep_uid} which is not in resolved profile "
                            f"{target_profile.profile_id!r}"
                        )

        for uid, rule in selected.items():
            for conflict_uid in rule.conflicts:
                if conflict_uid in selected:
                    warnings.append(
                        f"Resolved profile {target_profile.profile_id!r} contains conflicting "
                        f"rules {uid} and {conflict_uid}"
                    )

        ordered_rules = sorted(selected.values(), key=lambda r: cis_id_sort_key(r.cis_id))
        return ResolvedProfile(
            profile_id=target_profile.profile_id,
            benchmark_id=benchmark.benchmark_id,
            benchmark_version=benchmark.benchmark_version,
            inheritance_chain=[p.profile_id for p in chain],
            rule_uids=[r.rule_uid for r in ordered_rules],
            rules=ordered_rules,
            excluded_rule_uids=sorted(explicit_excludes),
            warnings=warnings,
        )

    def _resolve_inheritance_chain(
        self,
        profile: ProfileDefinition,
        profiles_by_key: dict[str, ProfileDefinition],
    ) -> list[ProfileDefinition]:
        ordered: list[ProfileDefinition] = []
        visiting: set[str] = set()
        visited: set[str] = set()

        def dfs(curr: ProfileDefinition) -> None:
            pid = curr.profile_id
            if pid in visiting:
                raise ProfileResolutionError(
                    f"Circular profile inheritance detected involving {pid!r}"
                )
            if pid in visited:
                return
            visiting.add(pid)
            for parent_key in curr.inherits_from:
                parent = profiles_by_key.get(parent_key)
                if parent is None:
                    raise ProfileResolutionError(
                        f"Profile {pid!r} inherits from unknown profile {parent_key!r}"
                    )
                dfs(parent)
            visiting.remove(pid)
            visited.add(pid)
            ordered.append(curr)

        dfs(profile)
        return ordered
