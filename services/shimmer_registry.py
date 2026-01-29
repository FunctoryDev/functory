# services/shimmer_registry.py
from __future__ import annotations

import re
import fnmatch
import uuid
import asyncio
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Tuple, Literal

Mode = Literal["pre", "post", "around"]

@dataclass
class ShimRule:
    id: str
    enabled: bool
    priority: int
    target_project: Optional[str]   # ex: "proj-A" (libre, selon ce que tu mets dans body)
    target_namespace: Optional[str] # ex: "quant.signals"
    target_name_glob: Optional[str] # ex: "run_*"
    target_name_regex: Optional[str]# ex: r"^(train|fit)_.*$"
    target_function_id: Optional[str] # si tu matches par ID direct
    mode: Mode                      # "pre" | "post" | "around"
    code: str                       # code Python du shim
    note: Optional[str] = None

    def matches(
        self,
        *,
        project: Optional[str],
        namespace: Optional[str],
        name: Optional[str],
        function_id: Optional[str],
    ) -> bool:
        if not self.enabled:
            return False

        if self.target_function_id and function_id:
            if self.target_function_id == function_id:
                return True
            # si on cible explicitement l'ID, pas besoin de tester le reste
            return False

        if self.target_project and project and self.target_project != project:
            return False

        if self.target_namespace and namespace and self.target_namespace != namespace:
            return False

        if self.target_name_glob and name:
            if fnmatch.fnmatch(name, self.target_name_glob):
                return True

        if self.target_name_regex and name:
            if re.search(self.target_name_regex, name):
                return True

        # si on a mis un scope (projet/namespace) sans matcher le name, c'est pas match.
        # si rien n'est défini, règle trop large → on ne matche pas par défaut
        return False


class ShimmerRegistry:
    """
    - In-memory thread/async safe.
    - Applique les règles (par priorité décroissante).
    - Injecte une clé spéciale dans le body : "__shim__" = { rules: [...] }.
    - L'autre projet (cible) peut charger/exec ces règles avant/pendant/après l'appel.
    """
    def __init__(self):
        self._rules: Dict[str, ShimRule] = {}
        self._lock = asyncio.Lock()

    async def add_rule(self, **data) -> ShimRule:
        async with self._lock:
            rid = data.get("id") or uuid.uuid4().hex
            rule = ShimRule(
                id=rid,
                enabled=bool(data.get("enabled", True)),
                priority=int(data.get("priority", 100)),
                target_project=data.get("target_project"),
                target_namespace=data.get("target_namespace"),
                target_name_glob=data.get("target_name_glob"),
                target_name_regex=data.get("target_name_regex"),
                target_function_id=data.get("target_function_id"),
                mode=data.get("mode", "around"),
                code=data.get("code", ""),
                note=data.get("note"),
            )
            self._rules[rule.id] = rule
            return rule

    async def list_rules(self) -> List[Dict[str, Any]]:
        async with self._lock:
            return [asdict(r) for r in sorted(self._rules.values(), key=lambda x: (-x.priority, x.id))]

    async def get_rule(self, rid: str) -> Optional[Dict[str, Any]]:
        async with self._lock:
            r = self._rules.get(rid)
            return asdict(r) if r else None

    async def update_rule(self, rid: str, **patch) -> Optional[Dict[str, Any]]:
        async with self._lock:
            r = self._rules.get(rid)
            if not r:
                return None
            for k, v in patch.items():
                if hasattr(r, k) and v is not None:
                    setattr(r, k, v)
            self._rules[rid] = r
            return asdict(r)

    async def delete_rule(self, rid: str) -> bool:
        async with self._lock:
            return self._rules.pop(rid, None) is not None

    async def apply_to_request(
        self,
        *,
        body: Dict[str, Any],
        project: Optional[str],
        namespace: Optional[str],
        name: Optional[str],
        function_id: Optional[str],
    ) -> Dict[str, Any]:
        """
        Retourne un nouveau body avec injection "__shim__" si des règles matchent.
        """
        async with self._lock:
            matches = [
                r for r in self._rules.values()
                if r.matches(
                    project=project,
                    namespace=namespace,
                    name=name,
                    function_id=function_id,
                )
            ]
            if not matches:
                return body

            # priorité décroissante
            matches.sort(key=lambda r: (-r.priority, r.id))

            shim_payload = {
                "rules": [
                    {
                        "id": r.id,
                        "mode": r.mode,
                        "code": r.code,
                        "note": r.note,
                    }
                    for r in matches
                ]
            }

            new_body = dict(body)
            if "__shim__" in new_body and isinstance(new_body["__shim__"], dict):
                # fusion simple
                old = new_body["__shim__"]
                merged = dict(old)
                merged.setdefault("rules", [])
                merged["rules"].extend(shim_payload["rules"])
                new_body["__shim__"] = merged
            else:
                new_body["__shim__"] = shim_payload

            return new_body


# Singleton module-level
REGISTRY = ShimmerRegistry()
