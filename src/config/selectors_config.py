#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Adapter layer giữa selectors.json (structure-first) và code (enum-friendly).
Trả về danh sách selectors đã chuẩn hóa để SelectorHelper tiêu thụ.
"""

from __future__ import annotations

import logging
from enum import Enum
from typing import Any, Dict, List, Optional

from src.core.selector_loader import SelectorLoader

logger = logging.getLogger("SelectorConfig")


class SiteType(str, Enum):
    """Các platform được hỗ trợ. Update khi thêm platform mới."""

    TIKTOK = "tiktok"
    ETSY = "etsy"

    @classmethod
    def from_value(cls, value: str) -> Optional["SiteType"]:
        if not value:
            return None
        value = value.lower()
        for member in cls:
            if member.value == value:
                return member
        return None


class SelectorType(str, Enum):
    """Các loại selector hỗ trợ."""

    CSS = "css"
    XPATH = "xpath"
    ID = "id"
    CLASS = "class"
    TAG = "tag"

    @classmethod
    def from_value(cls, value: str) -> Optional["SelectorType"]:
        if not value:
            return None
        value = value.lower()
        for member in cls:
            if member.value == value:
                return member
        return None


def _normalize_selector_entry(
    selector_entry: Dict[str, Any],
    field_config: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Convert raw selector dict (từ JSON) sang format SelectorHelper mong đợi.

    Ưu tiên attribute được định nghĩa trực tiếp trong selector, sau đó
    fallback sang field-level `extract`. Nếu có `extract_pattern` ở field
    level nhưng không có ở selector entry thì apply vào entry.
    """
    selector_value = selector_entry.get("value")
    selector_type_value = selector_entry.get("type")

    if not selector_value or not selector_type_value:
        raise ValueError("Selector entry phải có 'value' và 'type'")

    selector_type = SelectorType.from_value(selector_type_value)
    if not selector_type:
        raise ValueError(f"Unknown selector type: {selector_type_value}")

    normalized = {
        "type": selector_type,
        "selector": selector_value,
        "description": selector_entry.get("description", ""),
    }

    attribute = selector_entry.get("attribute") or field_config.get("extract")
    if attribute:
        normalized["attribute"] = attribute

    extract_pattern = selector_entry.get("extract_pattern") or field_config.get(
        "extract_pattern"
    )
    if extract_pattern:
        normalized["extract_pattern"] = extract_pattern

    return normalized


def get_selectors(site_type: SiteType, field: str) -> List[Dict[str, Any]]:
    """
    Lấy selectors đã chuẩn hóa cho platform/field cụ thể.
    """
    if not isinstance(site_type, SiteType):
        raise ValueError("site_type must be instance of SiteType enum")

    field_config = SelectorLoader.get_field_config(site_type.value, field)
    if not field_config:
        logger.warning("⚠️ Không tìm thấy config cho %s.%s", site_type.value, field)
        return []

    raw_selectors = field_config.get("selectors", [])
    normalized_selectors: List[Dict[str, Any]] = []

    for idx, selector_entry in enumerate(raw_selectors, start=1):
        try:
            normalized_selectors.append(
                _normalize_selector_entry(selector_entry, field_config)
            )
        except Exception as exc:  # pragma: no cover - logging path
            logger.warning(
                "⚠️ Bỏ qua selector #%d của %s.%s: %s",
                idx,
                site_type.value,
                field,
                str(exc),
            )

    return normalized_selectors

