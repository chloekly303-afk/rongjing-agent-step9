"""Global evidence registry for Step 9.

Every market/compliance/trade item exposed to the UI carries:
source, publisher, URL (when applicable), dates, scope, trust, freshness and caveat.
The registry is intentionally read-only and offline: it never pretends to be a live feed.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from .config import DATA_DIR

DEFAULT_EVIDENCE_SEED_PATH = DATA_DIR / "evidence_seed.json"
_KIND_LABELS = {
    "market": "市场情报",
    "compliance": "合规规则",
    "trade": "报价假设",
    "platform": "平台审核",
}
_TRUST_LABELS = {
    "official_reference": "官方入口索引",
    "demo_snapshot": "演示快照",
    "internal_rule": "内部演示规则",
}


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _parse_date(value: Any) -> date | None:
    if value in (None, ""):
        return None
    try:
        text = str(value).strip()
        if len(text) == 10:
            return date.fromisoformat(text)
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except (TypeError, ValueError):
        return None


@dataclass(frozen=True)
class EvidenceRegistry:
    seed_path: Path = DEFAULT_EVIDENCE_SEED_PATH

    def _load(self) -> dict[str, Any]:
        path = Path(self.seed_path)
        if not path.exists():
            return {"schema_version": 1, "notice": "证据种子文件不存在", "items": []}
        try:
            import json

            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("items"), list):
                raise ValueError("evidence seed invalid")
            return data
        except Exception:  # pragma: no cover - a missing seed must not crash the app
            return {"schema_version": 1, "notice": "证据种子无法读取", "items": []}

    def _items(self) -> list[dict[str, Any]]:
        raw = self._load()
        items = []
        for item in raw.get("items", []):
            if isinstance(item, dict):
                items.append(self._decorate(item))
        return items

    @staticmethod
    def _decorate(item: dict[str, Any]) -> dict[str, Any]:
        item = copy.deepcopy(item)
        today = _today()
        valid_until = _parse_date(item.get("valid_until"))
        days_remaining = (valid_until - today).days if valid_until else None
        if days_remaining is None:
            freshness = "unknown"
            freshness_label = "未设置有效期"
        elif days_remaining < 0:
            freshness = "expired"
            freshness_label = f"已过期 {abs(days_remaining)} 天"
        elif days_remaining <= 30:
            freshness = "expiring"
            freshness_label = f"即将到期（剩余 {days_remaining} 天）"
        else:
            freshness = "fresh"
            freshness_label = f"有效（剩余 {days_remaining} 天）"
        item["kind_label"] = _KIND_LABELS.get(str(item.get("kind")), str(item.get("kind") or "证据"))
        item["trust_label"] = _TRUST_LABELS.get(str(item.get("trust")), str(item.get("trust") or "未标注"))
        item["freshness"] = freshness
        item["freshness_label"] = freshness_label
        item["expired"] = freshness == "expired"
        item["days_remaining"] = days_remaining
        item["evidence_scope"] = {
            "countries": list(item.get("countries") or []),
            "categories": list(item.get("categories") or []),
        }
        # Never claim a live fetch for built-in data.
        item["is_live"] = bool(item.get("is_live"))
        item["source_label"] = (
            f"{item.get('publisher', '数据发布方')} · {item.get('url') or '内置快照（无外部链接）'}"
        )
        return item

    # ------------------------------------------------------------------
    # Query API
    # ------------------------------------------------------------------
    def list(
        self,
        *,
        kind: str | None = None,
        country: str | None = None,
        include_expired: bool = True,
        query: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        raw = self._load()
        items = self._items()
        if kind:
            items = [item for item in items if item.get("kind") == kind]
        if country:
            country = str(country)
            items = [
                item
                for item in items
                if country in (item.get("countries") or []) or "*" in (item.get("countries") or [])
            ]
        if query:
            q = str(query).lower()
            items = [
                item
                for item in items
                if q in str(item.get("title", "")).lower()
                or q in str(item.get("summary", "")).lower()
                or q in str(item.get("id", "")).lower()
                or q in str(item.get("publisher", "")).lower()
            ]
        expired_count = sum(1 for item in items if item.get("expired"))
        expiring_count = sum(1 for item in items if item.get("freshness") == "expiring")
        if not include_expired:
            items = [item for item in items if not item.get("expired")]
        all_items = self._items()
        return {
            "notice": raw.get("notice", ""),
            "generated_at": raw.get("generated_at"),
            "count": len(items),
            "total": len(all_items),
            "expired_count": expired_count,
            "expiring_count": expiring_count,
            "items": items[: max(1, min(int(limit or 100), 500))],
            "kinds": [
                {"kind": k, "label": v, "count": sum(1 for i in all_items if i.get("kind") == k)}
                for k, v in _KIND_LABELS.items()
            ],
        }

    def get(self, evidence_id: str) -> dict[str, Any] | None:
        for item in self._items():
            if item.get("id") == evidence_id:
                return item
        return None

    def by_ids(self, ids: list[str]) -> list[dict[str, Any]]:
        wanted = [str(i) for i in ids if i]
        found = {item["id"]: item for item in self._items() if item.get("id") in wanted}
        return [found[i] for i in wanted if i in found]

    def alerts(self, ids: list[str]) -> list[dict[str, Any]]:
        out = []
        for item in self.by_ids(ids):
            if item.get("expired") or item.get("freshness") == "expiring":
                out.append(
                    {
                        "id": item.get("id"),
                        "title": item.get("title"),
                        "freshness": item.get("freshness"),
                        "freshness_label": item.get("freshness_label"),
                        "valid_until": item.get("valid_until"),
                        "action": "请复核官方原始来源后再对外承诺" if item.get("expired") else "请在有效期内使用并关注更新",
                    }
                )
        return out

    # ------------------------------------------------------------------
    # Rule → evidence mapping and run references
    # ------------------------------------------------------------------
    @staticmethod
    def _matches_rule(item: dict[str, Any], rule_code: str, source: str) -> bool:
        codes = " ".join(str(x) for x in (item.get("match_keywords") or [])).lower()
        hay = f"{rule_code} {source}".lower()
        if str(item.get("kind")) == "platform":
            return any(k in hay for k in ("platform", "平台", "广告", "绝对化"))
        for kw in (item.get("match_keywords") or []):
            key = str(kw).lower()
            if key and key != "*" and key in hay:
                return True
        return False

    def evidence_for_rule(
        self, rule_code: str, source: str, country: str, category: str
    ) -> dict[str, Any] | None:
        candidates = []
        for item in self._items():
            if item.get("kind") not in {"compliance", "platform"}:
                continue
            countries = item.get("countries") or []
            if country not in countries and "*" not in countries:
                continue
            cats = item.get("categories") or []
            if "*" not in cats and category not in cats:
                continue
            if self._matches_rule(item, rule_code, source):
                candidates.append(item)
        # Prefer compliance over platform; then a more specific country item.
        candidates.sort(
            key=lambda i: (
                0 if i.get("kind") == "compliance" else 1,
                0 if country in (i.get("countries") or []) else 1,
                str(i.get("id")),
            )
        )
        return copy.deepcopy(candidates[0]) if candidates else None

    def references_for_run(
        self,
        *,
        country: str,
        category: str,
        rules: list[dict[str, Any]] | None = None,
        include_trade: bool = True,
    ) -> list[str]:
        ids: list[str] = []
        # Market + broad country references
        for item in self._items():
            if item.get("kind") == "market":
                cs = item.get("countries") or []
                if country in cs or "*" in cs:
                    ids.append(item["id"])
        for rule in rules or []:
            code = str(rule.get("code") or "")
            source = str(rule.get("source") or rule.get("title") or "")
            found = self.evidence_for_rule(code, source, country, category)
            if found:
                ids.append(found["id"])
        if include_trade:
            ids.extend(
                [
                    "ev-trade-fx-2026q4",
                    "ev-trade-freight-2026h2",
                    "ev-trade-duty-demo",
                    "ev-trade-payment-fee-demo",
                    "ev-platform-ad-redline",
                ]
            )
        # De-dupe while preserving order
        return list(dict.fromkeys(i for i in ids if i))

    def summary(self) -> dict[str, Any]:
        items = self._items()
        return {
            "total": len(items),
            "expired": sum(1 for i in items if i.get("expired")),
            "expiring": sum(1 for i in items if i.get("freshness") == "expiring"),
            "by_kind": {k: sum(1 for i in items if i.get("kind") == k) for k in _KIND_LABELS},
            "is_live": False,
        }
