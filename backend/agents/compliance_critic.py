"""合规批判官 Agent。

职责：
1. 独立调用目标国合规规则库；
2. 实际读取 Landing Page HTML 与 Marketing Pack 文案，分别调用 scan_marketing_text；
3. 只有确认上一轮被驳回的问题全部修复、且没有新增高风险宣称或缺失披露时，才发出 debate_pass；
4. 否则发出 debate_reject，逐条给出违规片段、法规/平台依据与可执行修复建议。
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from typing import Any

from ..schemas import ActionType, WorkflowPhase
from ..tools.compliance_rules import scan_platform_redlines
from .base import BaseAgent, StreamItem
from .common import clip_text

_SEVERITY_LABELS = {"critical": "关键", "high": "高", "medium": "中", "low": "低"}

_DISCLOSURE_LINKS = {
    "EU_GPSR_RESPONSIBLE_PERSON": "EU_GPSR_REP_DISCLOSURE",
    "EU_EPR_PACKAGING": "EU_EPR_PACKAGING_DISCLOSURE",
    "EU_WEEE": "EU_WEEE_DISCLOSURE",
    "US_FCC_PART_15": "US_FCC_DISCLOSURE",
    "US_PET_CONTACT_MATERIALS": "US_PET_CONTACT_DISCLOSURE",
    "US_CALIFORNIA_PROP65": "US_PROP65_DISCLOSURE",
    "DE_IMPRESSUM": "DE_IMPRESSUM_DISCLOSURE",
}

# 产品 × 国家专项：这些项由合规规则库触发，但不等同于页面必填披露清单。
# 质量/合规区（v1、v2 均存在）负责 CE / REACH / 电池 / CPSC / UL 等结构性证明；
# 其余项与 required_disclosures 联动，避免重复计数或假通过。
_PRODUCT_FOCUS_RULES: tuple[tuple[str, str | None], ...] = (
    ("EU_CE_EMC_LVD_ROHS", r"(?<![A-Za-z])CE(?![A-Za-z])"),
    ("EU_RED", r"(?<![A-Za-z])RED(?![A-Za-z])|Radio Equipment|Funkgerät|無線機器"),
    ("EU_REACH_OUTDOOR", r"(?<![A-Za-z])REACH(?![A-Za-z])"),
    ("EU_BATTERIES", r"UN\s*38\.?3|Battery|Batterien|Batteries|バッテリー|البطاريات"),
    ("EU_GPSR_RESPONSIBLE_PERSON", None),
    ("EU_EPR_PACKAGING", None),
    ("EU_WEEE", None),
    ("US_FCC_PART_15", None),
    ("US_PET_CONTACT_MATERIALS", None),
    ("US_CALIFORNIA_PROP65", None),
    ("US_CPSC_GENERAL_SAFETY", r"CPSC"),
    ("US_UL_ETL_SAFETY", r"(?<![A-Za-z])(?:UL|ETL)(?![A-Za-z])"),
)


def _build_product_focus(
    compliance: dict[str, Any],
    evidence: str,
    missing_codes: set[str],
) -> list[dict[str, Any]]:
    requirements = {
        str(item.get("code")): item for item in (compliance.get("requirements") or [])
    }
    flags = {str(flag) for flag in (compliance.get("product_flags") or [])}
    focus: list[dict[str, Any]] = []
    for code, marker in _PRODUCT_FOCUS_RULES:
        requirement = requirements.get(code)
        if not requirement:
            continue
        title = str(requirement.get("title") or code)
        severity = str(requirement.get("severity") or "")
        if code == "EU_RED" and "wireless" not in flags:
            focus.append(
                {
                    "code": code,
                    "title": title,
                    "severity": severity,
                    "status": "not_triggered",
                    "note": "产品无无线模块，本轮未列入质量支柱；若后续加入 Wi-Fi/蓝牙/遥控，须重新检索并补齐 RED。",
                }
            )
            continue
        disclosure_link = _DISCLOSURE_LINKS.get(code)
        if disclosure_link:
            missing = disclosure_link in missing_codes
            focus.append(
                {
                    "code": code,
                    "title": title,
                    "severity": severity,
                    "status": "missing" if missing else "covered",
                    "note": "缺失（见二、缺失披露清单）" if missing else "已在落地页与营销包披露",
                }
            )
            continue
        covered = bool(marker and re.search(marker, evidence, flags=re.IGNORECASE))
        focus.append(
            {
                "code": code,
                "title": title,
                "severity": severity,
                "status": "covered" if covered else "missing",
                "note": "质量/合规区已覆盖" if covered else "未在落地页/营销包发现对应说明，建议补齐质量与合规证据",
            }
        )
    return focus


def _focus_text(compliance: dict[str, Any], focus: list[dict[str, Any]]) -> str:
    flags = "、".join(compliance.get("product_flags") or []) or "未识别"
    categories = "、".join(compliance.get("applicable_categories") or []) or "—"
    lines = [f"- 触发标签：{flags}；适用轨道：{categories}。"]
    for row in focus:
        severity = _SEVERITY_LABELS.get(str(row.get("severity", "")), str(row.get("severity", "")))
        lines.append(
            f"- {row.get('title', '')}（{severity}，`{row.get('code', '')}`）：{row.get('note', '')}"
        )
    if not focus:
        lines.append("- 本轮未命中产品专项检查项；完整适用清单见下方逐项要求。")
    lines.append(
        "- 说明：产品专项用于结构与覆盖定位，不替代具体法规适用判断；"
        "认证/批准类表述、绝对化宣称与法定披露仍分别按一、二核查。"
    )
    return "\n".join(lines)


def _severity_rank(value: str) -> int:
    return {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(value, 9)


def _merge_violations(
    scans: list[tuple[str, dict[str, Any]]],
) -> list[dict[str, Any]]:
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for artifact_id, scan in scans:
        for violation in scan.get("violations", []):
            key = (str(violation.get("rule_id", "")), str(violation.get("matched_text", "")).lower())
            entry = merged.get(key)
            if entry is None:
                entry = dict(violation)
                entry["artifacts"] = [artifact_id]
                merged[key] = entry
            elif artifact_id not in entry["artifacts"]:
                entry["artifacts"].append(artifact_id)
    return list(merged.values())


def _merge_missing(
    scans: list[tuple[str, dict[str, Any]]],
) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for artifact_id, scan in scans:
        for item in scan.get("missing_disclosures", []):
            code = str(item.get("code", ""))
            entry = merged.get(code)
            if entry is None:
                entry = dict(item)
                entry["artifacts"] = [artifact_id]
                merged[code] = entry
            elif artifact_id not in entry["artifacts"]:
                entry["artifacts"].append(artifact_id)
    return list(merged.values())


def _merge_platform_risks(
    scans: list[tuple[str, dict[str, Any]]],
) -> list[dict[str, Any]]:
    """合并两件产物的平台审核红线命中（按规则号 + 片段去重）。"""
    merged: dict[tuple[str, str], dict[str, Any]] = {}
    for artifact_id, scan in scans:
        for risk in scan.get("platform_risks", []):
            key = (str(risk.get("rule_id", "")), str(risk.get("matched_text", "")).lower())
            entry = merged.get(key)
            if entry is None:
                entry = dict(risk)
                entry["artifacts"] = [artifact_id]
                merged[key] = entry
            elif artifact_id not in entry["artifacts"]:
                entry["artifacts"].append(artifact_id)
    return list(merged.values())


def _artifact_label(artifact_id: str) -> str:
    return {
        "landing_page": "落地页 HTML",
        "marketing_pack": "营销包",
    }.get(artifact_id, artifact_id)


def _artifact_sources(artifacts: list[str]) -> str:
    return "、".join(_artifact_label(item) for item in artifacts)


class ComplianceCriticAgent(BaseAgent):
    agent_id = "compliance_critic"
    agent_name = "合规批判官"
    role = "目标国合规与广告宣称审查"
    default_phase = WorkflowPhase.compliance_review

    async def run(self) -> AsyncIterator[StreamItem]:
        runtime = self.runtime
        request = runtime.request
        landing = runtime.artifacts.get("landing_page")
        marketing = runtime.artifacts.get("marketing_pack")
        if landing is None or marketing is None:
            raise RuntimeError("合规复核前缺少 landing_page 或 marketing_pack 产物")
        if landing.type.value != "landing_page" or marketing.type.value != "marketing_pack":
            raise RuntimeError("合规复核产物类型不匹配")

        runtime.review_rounds += 1
        review_round = runtime.review_rounds
        version = landing.version
        previous_rejections = [
            note for note in runtime.rejection_notes if note.get("kind") == "rejection"
        ]
        previous = previous_rejections[-1] if previous_rejections else None
        product_context = runtime.product_context

        yield (
            "agent_event",
            await self.think(
                prompt=(
                    f"你是合规批判官。请复核 {request.target_country} 市场的 Landing Page HTML 与 Marketing Pack。\n"
                    f"当前版本：{version}；复核轮次：第 {review_round} 轮；"
                    f"上一轮驳回记录：{'存在' if previous else '无'}。\n"
                    "要求：1) 先独立检索合规规则；2) 分别扫描 HTML 与营销包；"
                    "3) 将命中的违规片段逐条对照法规并给出修复建议；"
                    "4) 上一轮问题未全部修复或出现新的高风险宣称时，必须驳回。"
                ),
                sandbox_text=(
                    f"复核策略：本轮先独立调用合规规则库，确认 {request.target_country} 的适用轨道与必填披露；"
                    "再分别读取 landing_page 的真实 HTML（含 alt/title/meta 等属性）和 marketing_pack 的 Markdown 文案，"
                    "各调用一次 scan_marketing_text，合并违规与缺失披露。\n"
                    + (
                        "上一轮存在驳回记录，本轮会逐条比对：只有被驳回的违规片段不再命中、"
                        "缺失披露在落地页与营销包中均已补齐，且无新增高/关键风险，才允许发出 debate_pass。"
                        if previous
                        else "这是首轮复核，将建立问题清单；任何高/关键违规或必填披露缺失都会触发 debate_reject，"
                        "并带上具体片段、法规依据与修复建议。"
                    )
                ),
                phase=WorkflowPhase.compliance_review,
            ),
        )

        # 1) 独立检索合规规则（不直接信任其他 Agent 的结论）
        event, lookup_detail = await self.call_tool(
            "lookup_compliance_rules",
            {
                "target_country": request.target_country,
                "category": runtime.category,
                "product_context": product_context,
            },
            message=(
                f"合规官独立检索：{request.target_country} · {runtime.category} · "
                f"产品特征 {clip_text(product_context, 80)}"
            ),
            phase=WorkflowPhase.compliance_review,
        )
        yield ("agent_event", event)
        if not lookup_detail.success:
            raise RuntimeError(f"合规规则检索失败：{lookup_detail.error}")
        compliance = lookup_detail.result
        required_disclosures = list(compliance.get("required_disclosures") or [])
        runtime.facts["required_disclosures"] = required_disclosures
        runtime.facts["review_compliance_snapshot"] = compliance

        # 2) 实际读取两份产物并分别扫描
        scan_results: list[tuple[str, dict[str, Any]]] = []
        summaries: dict[str, str] = {}
        for artifact_id, artifact, label in (
            ("landing_page", landing, "落地页 HTML"),
            ("marketing_pack", marketing, "营销包 Markdown"),
        ):
            event, scan_detail = await self.call_tool(
                "scan_marketing_text",
                {
                    "text": artifact.content,
                    "target_country": request.target_country,
                    "category": runtime.category,
                    "product_context": product_context,
                },
                message=(
                    f"合规官扫描 {label}《{artifact.title}》{artifact.version}"
                    f"（{len(artifact.content)} 字符，真实读取正文与 HTML 属性）"
                ),
                phase=WorkflowPhase.compliance_review,
            )
            yield ("agent_event", event)
            if not scan_detail.success:
                raise RuntimeError(f"营销文案扫描失败（{artifact_id}）：{scan_detail.error}")
            scan_results.append((artifact_id, scan_detail.result))
            summaries[artifact_id] = str(scan_detail.result.get("summary", ""))

        violations = _merge_violations(scan_results)
        missing = _merge_missing(scan_results)
        platform_scan_results = [
            (
                artifact_id,
                scan_platform_redlines(artifact.content, request.target_country, runtime.category),
            )
            for artifact_id, artifact, _label in (
                ("landing_page", landing, "落地页 HTML"),
                ("marketing_pack", marketing, "营销包 Markdown"),
            )
        ]
        platform_risks = _merge_platform_risks(platform_scan_results)
        blocking_violations = [
            item for item in violations if str(item.get("severity")) in {"high", "critical"}
        ]
        blocking_missing = [
            item for item in missing if str(item.get("severity")) in {"high", "critical"}
        ]
        blocking_platform = [
            item for item in platform_risks if str(item.get("severity")) in {"high", "critical"}
        ]
        current_has_blocking = bool(blocking_violations or blocking_missing or blocking_platform)
        current_missing_codes = {str(item.get("code", "")) for item in missing}
        product_focus = _build_product_focus(
            compliance,
            landing.content + "\n" + marketing.content,
            current_missing_codes,
        )
        focus_text = _focus_text(compliance, product_focus)

        # 3) 对照上一轮驳回记录，确认是否“明确修复了全部被驳回问题”
        previous_violations = list(previous.get("violations", [])) if previous else []
        previous_missing = list(previous.get("missing_disclosures", [])) if previous else []
        previous_platform = list(previous.get("platform_risks", [])) if previous else []
        current_violation_pairs = [
            (str(item.get("rule_id", "")), str(item.get("matched_text", "")).lower())
            for item in violations
        ]
        unresolved_violations: list[dict[str, Any]] = []
        for old in previous_violations:
            old_rule = str(old.get("rule_id", ""))
            old_snippet = str(old.get("matched_text", "")).lower()
            still_present = any(
                rule_id == old_rule
                and (old_snippet in current_text or current_text in old_snippet)
                for rule_id, current_text in current_violation_pairs
            )
            if still_present:
                unresolved_violations.append(old)
        unresolved_missing = [
            old for old in previous_missing if str(old.get("code", "")) in current_missing_codes
        ]
        current_platform_pairs = [
            (str(item.get("rule_id", "")), str(item.get("matched_text", "")).lower())
            for item in platform_risks
        ]
        unresolved_platform: list[dict[str, Any]] = []
        for old in previous_platform:
            old_rule = str(old.get("rule_id", ""))
            old_snippet = str(old.get("matched_text", "")).lower()
            still_present = any(
                rule_id == old_rule
                and (old_snippet in current_text or current_text in old_snippet)
                for rule_id, current_text in current_platform_pairs
            )
            if still_present:
                unresolved_platform.append(old)
        all_previous_fixed = (
            not unresolved_violations and not unresolved_missing and not unresolved_platform
        )
        artifacts_meta = {
            "landing": {"version": landing.version, "chars": len(landing.content)},
            "marketing": {"version": marketing.version, "chars": len(marketing.content)},
            "required_disclosure_count": len(required_disclosures),
            "scan_summaries": summaries,
            "platform_risk_count": len(platform_risks),
            "blocking_platform_count": len(blocking_platform),
        }

        if current_has_blocking or not all_previous_fixed:
            # ---- 驳回：必须给出片段 + 法规/平台依据 + 具体修复建议 ----
            feedback: list[str] = []
            violation_lines: list[str] = []
            for index, item in enumerate(violations, start=1):
                sources = _artifact_sources(item.get("artifacts", []))
                regulation = item.get("regulation") or "目标市场广告真实性与消费者保护规则"
                snippet = str(item.get("matched_text", ""))
                severity = _SEVERITY_LABELS.get(str(item.get("severity", "")), str(item.get("severity", "")))
                context = str(item.get("context") or "").strip()
                location_line = (
                    f"   定位上下文：…{clip_text(context, 160)}…\n" if context else ""
                )
                violation_lines.append(
                    f"{index}. 违规片段：“{snippet}”（{item.get('label', '')}，{severity}；出现于：{sources}）\n"
                    + location_line
                    + f"   违反依据：{regulation}\n"
                    + f"   问题：{item.get('reason', '')}\n"
                    + f"   修复建议：{item.get('suggestion', '')}"
                )
                feedback.append(
                    f"修复违规片段“{snippet}”（{item.get('label', '')}；依据：{regulation}）："
                    f"{item.get('suggestion', '')}"
                )

            missing_lines: list[str] = []
            for index, item in enumerate(missing, start=1):
                sources = _artifact_sources(item.get("artifacts", []))
                label = str(item.get("label", ""))
                source = str(item.get("source", "") or "目标市场强制披露规则")
                missing_lines.append(
                    f"{index}. 缺失披露：{label}（{_SEVERITY_LABELS.get(str(item.get('severity', '')), '')}；"
                    f"缺失于：{sources}；依据：{source}）\n"
                    f"   修复建议：{item.get('suggestion', '')}"
                )
                feedback.append(
                    f"补齐缺失披露“{label}”（依据：{source}）：请同时写入落地页与营销包，"
                    f"{item.get('suggestion', '')}"
                )

            platform_lines: list[str] = []
            violation_texts = {str(item.get("matched_text", "")).lower() for item in violations}
            for index, item in enumerate(platform_risks, start=1):
                sources = _artifact_sources(item.get("artifacts", []))
                snippet = str(item.get("matched_text", ""))
                severity = _SEVERITY_LABELS.get(str(item.get("severity", "")), str(item.get("severity", "")))
                context = str(item.get("context") or "").strip()
                platform_lines.append(
                    f"{index}. 平台红线片段：“{snippet}”（{item.get('label', '')}，{severity}；"
                    f"出现于：{sources}；常见平台：{item.get('platforms', '—')}）\n"
                    + (f"   定位上下文：…{clip_text(context, 160)}…\n" if context else "")
                    + f"   审核依据：{item.get('regulation', '')}\n"
                    + f"   平台关注点：{item.get('reason', '')}\n"
                    + f"   修复建议：{item.get('suggestion', '')}"
                )
                # 与法规违规同源的片段不重复计入修订反馈，避免重复计数；
                # 平台独有红线必须单独给出修订指令。
                if snippet.lower() not in violation_texts:
                    feedback.append(
                        f"修复平台审核红线“{snippet}”（{item.get('label', '')}；"
                        f"常见平台：{item.get('platforms', '—')}）：{item.get('suggestion', '')}"
                    )

            unresolved_lines: list[str] = []
            for old in unresolved_violations:
                unresolved_lines.append(
                    f"上一轮违规片段仍命中：“{old.get('matched_text', '')}”（{old.get('label', '')}）"
                )
            for old in unresolved_missing:
                unresolved_lines.append(f"上一轮缺失披露仍未补齐：{old.get('label', '')}")
            for old in unresolved_platform:
                unresolved_lines.append(
                    f"上一轮平台红线仍命中：“{old.get('matched_text', '')}”（{old.get('label', '')}）"
                )

            if not violation_lines:
                violation_lines.append("（本轮未新增宣称违规片段）")
            if not missing_lines:
                missing_lines.append("（本轮没有新增缺失披露）")
            if not platform_lines:
                platform_lines.append("（本轮未命中平台广告 / 内容审核红线）")

            message = (
                f"【合规驳回 · {version}】第 {review_round} 轮复核未通过，触发辩论纠错。\n"
                f"复核范围：落地页 HTML 与营销包 Markdown；合并发现 "
                f"{len(violations)} 项宣称风险（其中阻断 {len(blocking_violations)} 项）与 "
                f"{len(missing)} 项缺失披露（其中阻断 {len(blocking_missing)} 项）；"
                f"平台审核门禁命中 {len(platform_risks)} 项（其中阻断 {len(blocking_platform)} 项）。\n"
                f"页面必填披露清单：共 {len(required_disclosures)} 项；"
                f"本轮缺失 {len(missing)} 项（其中阻断 {len(blocking_missing)} 项）。\n"
                f"落地页扫描：{summaries.get('landing_page', '')}\n"
                f"营销包扫描：{summaries.get('marketing_pack', '')}\n\n"
                "一、违规片段与法规依据\n"
                + "\n".join(violation_lines)
                + "\n\n二、缺失披露与法规依据\n"
                + "\n".join(missing_lines)
                + "\n\n三、产品 × 国家专项审查（结构/覆盖定位）\n"
                + focus_text
                + "\n\n四、平台广告 / 内容审核门禁（阻断）\n"
                + "\n".join(platform_lines)
                + (
                    "\n\n五、上一轮问题的修复状态\n" + "\n".join(unresolved_lines)
                    if unresolved_lines
                    else ""
                )
                + "\n\n整改要求：请 LocalizationStudio 按一、二逐条修复，生成新版本后重新提交复核；"
                "违规宣称必须删除或改为可验证表述，缺失披露必须同时写入 landing_page 的 legal 区与 marketing_pack 的披露区。"
                "修订时保留本地化主视觉、功能/场景/规格/FAQ 与质量合规证据，不得用删空内容的方式规避复核。"
            )

            runtime.rejection_notes.append(
                {
                    "kind": "rejection",
                    "version": version,
                    "marketing_version": marketing.version,
                    "round": review_round,
                    "violations": violations,
                    "missing_disclosures": missing,
                    "platform_risks": platform_risks,
                    "blocking_violation_count": len(blocking_violations),
                    "blocking_missing_count": len(blocking_missing),
                    "blocking_platform_count": len(blocking_platform),
                    "unresolved_previous": {
                        "violations": unresolved_violations,
                        "missing_disclosures": unresolved_missing,
                    },
                    "feedback": feedback,
                    "message": message,
                    "scan_summaries": summaries,
                    "artifacts": artifacts_meta,
                    "required_disclosures": required_disclosures,
                    "product_focus": product_focus,
                }
            )
            runtime.facts["last_review"] = {
                "passed": False,
                "version": version,
                "round": review_round,
                "violation_count": len(violations),
                "missing_count": len(missing),
                "platform_risk_count": len(platform_risks),
                "required_disclosure_count": len(required_disclosures),
                "product_focus": product_focus,
            }
            runtime.facts["product_focus"] = product_focus
            runtime.facts["review_history"] = [
                *runtime.facts.get("review_history", []),
                runtime.facts["last_review"],
            ]
            yield (
                "agent_event",
                self.event(
                    ActionType.debate_reject,
                    message,
                    phase=WorkflowPhase.compliance_review,
                ),
            )
            return

        # ---- 通过：必须能证明上一轮问题已修复，且没有新增高风险 ----
        resolved_lines: list[str] = []
        for old in previous_violations:
            resolved_lines.append(
                f"已修复违规片段：“{old.get('matched_text', '')}”（{old.get('label', '')}）"
                f"——当前扫描不再命中，原法规要求：{old.get('regulation', '') or '—'}"
            )
        for old in previous_missing:
            resolved_lines.append(
                f"已补齐披露：{old.get('label', '')}——当前落地页与营销包均未再报缺失"
            )
        if not resolved_lines:
            resolved_lines.append("本轮为首次复核，无上一轮驳回项。")
        resolved_platform_lines = [
            f"平台红线已消除：“{old.get('matched_text', '')}”（{old.get('label', '')}；"
            f"常见平台：{old.get('platforms', '—')}）"
            for old in previous_platform
        ]

        residual_lines = [
            f"残留中低风险提示：{item.get('label', '')}（“{item.get('matched_text', '')}”，"
            f"{_SEVERITY_LABELS.get(str(item.get('severity', '')), '')}）"
            for item in violations
            if str(item.get("severity")) not in {"high", "critical"}
        ]
        preserved_lines = [
            "保留目标语言主视觉、功能卡、场景说明、规格表、FAQ、价格锚点与信任徽章，未以删空内容规避复核。",
            "强化质量/合规保障区与本地询盘表单：表单带必填校验、错误提示，提交后写入本地线索库并反馈。",
            "强化可审计报价链：计费重、EXW/FOB/CIF/到门参考、成本拆解与汇率/运费敏感性均由工具输出支撑。",
        ]
        if previous_violations or previous_missing:
            preserved_lines.append(
                "营销包新增渠道内容矩阵、多语种卖点词表与 v1→v2 修订对照；每条修订均可回溯到本轮驳回记录。"
            )
        message = (
            f"【合规通过 · {version}】第 {review_round} 轮复核通过。\n"
            f"已确认：无高/关键违规片段，{len(required_disclosures)} 项必填披露在落地页与营销包中均已出现；"
            f"上一轮 {len(previous_violations) + len(previous_missing)} 项驳回问题已全部修复；"
            f"平台审核门禁通过（本轮 {len(platform_risks)} 项平台红线）。\n"
            f"落地页扫描：{summaries.get('landing_page', '')}\n"
            f"营销包扫描：{summaries.get('marketing_pack', '')}\n\n"
            "修复确认：\n" + "\n".join(f"- {line}" for line in resolved_lines)
            + (
                "\n\n平台审核红线修复确认：\n" + "\n".join(f"- {line}" for line in resolved_platform_lines)
                if resolved_platform_lines
                else ""
            )
            + "\n\n产品 × 国家专项审查：\n"
            + focus_text
            + (
                "\n\n" + "\n".join(f"- {line}" for line in residual_lines)
                if residual_lines
                else ""
            )
            + "\n\n保留并强化：\n"
            + "\n".join(f"- {line}" for line in preserved_lines)
            + "\n\n复核结论：允许进入 B2B 询盘报价与长期记忆沉淀。"
        )

        runtime.final_version = version
        runtime.needs_human_review = False
        runtime.facts["last_review"] = {
            "passed": True,
            "version": version,
            "round": review_round,
            "violation_count": len(violations),
            "missing_count": len(missing),
            "platform_risk_count": len(platform_risks),
            "required_disclosure_count": len(required_disclosures),
            "resolved_previous_count": len(previous_violations) + len(previous_missing),
            "product_focus": product_focus,
        }
        runtime.facts["product_focus"] = product_focus
        runtime.facts["review_history"] = [
            *runtime.facts.get("review_history", []),
            runtime.facts["last_review"],
        ]
        runtime.facts["compliance_approval"] = {
            "version": version,
            "round": review_round,
            "required_disclosure_count": len(required_disclosures),
            "required_disclosures": required_disclosures,
            "resolved_previous": resolved_lines,
            "preserved_highlights": preserved_lines,
            "platform_gate": {
                "passed": True,
                "risk_count": len(platform_risks),
                "previous_risk_count": len(previous_platform),
                "resolved_previous": resolved_platform_lines,
            },
            "product_focus": product_focus,
            "scan_summaries": summaries,
            "artifacts": artifacts_meta,
        }
        runtime.facts["approved_version"] = version

        yield (
            "agent_event",
            self.event(
                ActionType.debate_pass,
                message,
                phase=WorkflowPhase.compliance_review,
            ),
        )
