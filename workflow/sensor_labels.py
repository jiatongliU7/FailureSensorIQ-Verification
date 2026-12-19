"""Translate known legacy MCP and simulator labels without changing raw records."""
from copy import deepcopy

# Exact wire values from older archives, keyed by their English equivalents.
LEGACY = {
    "CONNECTED": "\u63a5\u901a",
    "DIRECT_OUTPUT": "\u76f4\u63a5\u8f93\u51fa",
    "DERIVABLE_OUTPUT": "\u53ef\u63a8\u5bfc\u8f93\u51fa",
    "NOT_COVERED": "\u672a\u8986\u76d6",
    "instrument_only": "\u4ec5\u4eea\u8868\u53ef\u68c0\u6d4b\u6027\uff0c\u672a\u542b\u8fd0\u884c\u6ce2\u52a8",
    "z_assumption": "Z\u5411\u4e0a\u754c\u4e3a\u8bbe\u8ba1\u5047\u8bbe\uff0c\u672a\u5efa\u6a21\u9a8c\u8bc1",
    "axial_scope": "\u4ec5\u4eea\u8868\u53ef\u68c0\u6d4b\u6027\uff0c\u672a\u542b\u8fd0\u884c\u6ce2\u52a8\uff1bZ\u5411\u4e0a\u754c\u4e3a\u8bbe\u8ba1\u5047\u8bbe\uff0c\u672a\u5efa\u6a21\u9a8c\u8bc1\uff1b\u4e0d\u5bf9\u4e2d/\u4e0d\u5e73\u8861\u53ef\u80fd\u5b58\u5728\u66f4\u5927\u8f74\u5411\u632f\u52a8"
}

_LABELS = {LEGACY[key]: key for key in ("CONNECTED", "DIRECT_OUTPUT", "DERIVABLE_OUTPUT", "NOT_COVERED")}
_INSTRUMENT = "Instrument detectability only. Operating variability is excluded."
_Z_BOUND = "The Z-axis upper bound is a design assumption that has not been validated by modeling."
_LABELS.update({
    LEGACY["instrument_only"]: _INSTRUMENT,
    LEGACY["z_assumption"]: _Z_BOUND,
    LEGACY["axial_scope"]: (
        f"{_INSTRUMENT} {_Z_BOUND} Misalignment or unbalance may cause greater axial vibration."
    ),
})


def english_label(value):
    return _LABELS.get(value, value) if isinstance(value, str) else value


def english_feature(record):
    """Translate only descriptive fields in the copy returned to the caller."""
    result = deepcopy(record)
    for field in ("scope_note", "coverage_class"):
        if field in result:
            result[field] = english_label(result[field])
    bound = result.get("z_cross_axis_bound")
    if isinstance(bound, dict) and "reason" in bound:
        bound["reason"] = english_label(bound["reason"])
    return result
