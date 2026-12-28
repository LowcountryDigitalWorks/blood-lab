#!/usr/bin/env python3
"""Reference oracle for sx-attachment-metadata.

Faithful Python port of the deterministic attachment rules in
LowcountryDigitalWorks/secure-exchange src/domain/attachment.ts
(validateAttachmentFilePolicy, normalizeDeclaredAttachmentMetadata,
safeFilename, extensionFromFilename, validateAttachment,
applyAttachmentScanResult, requireAttachmentRetrievable) at commit
1fe74deeb4c346872070e2a4c75ec4e824d191fc.

Input is a JSON request envelope selecting one operation:

  {"operation": "normalize", "policy": {...}, "input": {...}}
  {"operation": "policy",    "policy": {...}}
  {"operation": "attachment","attachment": {...}}
  {"operation": "scan",      "attachment": {...}, "scanResultRef": ..., "outcome": ..., "at": ...}
  {"operation": "retrieve",  "attachment": {...}}

Full TypeScript function names are accepted as aliases. Missing members are
JavaScript undefined; JavaScript semantics (property access on
null/undefined/primitives, .length in UTF-16 units, String.prototype.trim,
toLowerCase including U+0130 and Final_Sigma, iteration, includes on arrays
and strings, Number.isSafeInteger, Set uniqueness) and V8 TypeError messages
are emulated. Lone surrogate escapes decode to U+FFFD, matching the Blood
JSON parser.

CLI: sx-attachment-metadata reference [--json] [FILE|-]
Exit codes: 0 valid, 1 invalid, 2 unreadable / malformed JSON / usage error.
"""

from __future__ import annotations

import json
import math
import re
import sys
from typing import Any

MAX_POLICY_LIST_ITEMS = 32
MAX_ORIGINAL_FILENAME_LENGTH = 255
MAX_SAFE_FILENAME_LENGTH = 120
MAX_MEDIA_TYPE_LENGTH = 128
MAX_SCAN_RESULT_REF_LENGTH = 128
MAX_SAFE_INTEGER = 9007199254740991

MEDIA_TYPE_RE = re.compile(r"[a-z0-9][a-z0-9!#$&^_.+-]*/[a-z0-9][a-z0-9!#$&^_.+-]*", re.ASCII)
EXTENSION_RE = re.compile(r"[a-z0-9][a-z0-9._+-]{0,15}", re.ASCII)

JS_TRIM_CHARS = "".join(
    chr(c)
    for c in [0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x20, 0xA0, 0x1680]
    + list(range(0x2000, 0x200B))
    + [0x2028, 0x2029, 0x202F, 0x205F, 0x3000, 0xFEFF]
)

# Code points whose JavaScript (Unicode 17) lowercase differs from a simple
# one-to-one lowercase mapping.
LOWER_OVERRIDES = {
    0x130: "i\u0307",
}
# Python's Unicode database differs from JavaScript (Unicode 17) for these.
for _cp, _to in [
    (0x1C89, 0x1C8A), (0xA7CB, 0x0264), (0xA7CC, 0xA7CD), (0xA7CE, 0xA7CF), (0xA7D2, 0xA7D3),
    (0xA7D4, 0xA7D5), (0xA7DA, 0xA7DB), (0xA7DC, 0x019B),
] + [(c, c + 0x20) for c in range(0x10D50, 0x10D66)] + [(c, c + 0x1B) for c in range(0x16EA0, 0x16EB9)]:
    LOWER_OVERRIDES[_cp] = chr(_to)

CASED_RANGES = [(65, 90), (97, 122), (170, 170), (181, 181), (186, 186), (192, 214), (216, 246), (248, 442), (444, 447), (452, 659), (662, 696), (704, 705), (736, 740), (837, 837), (880, 883), (886, 887), (890, 893), (895, 895), (902, 902), (904, 906), (908, 908), (910, 929), (931, 1013), (1015, 1153), (1162, 1327), (1329, 1366), (1376, 1416), (4256, 4293), (4295, 4295), (4301, 4301), (4304, 4346), (4348, 4351), (5024, 5109), (5112, 5117), (7296, 7306), (7312, 7354), (7357, 7359), (7424, 7615), (7680, 7957), (7960, 7965), (7968, 8005), (8008, 8013), (8016, 8023), (8025, 8025), (8027, 8027), (8029, 8029), (8031, 8061), (8064, 8116), (8118, 8124), (8126, 8126), (8130, 8132), (8134, 8140), (8144, 8147), (8150, 8155), (8160, 8172), (8178, 8180), (8182, 8188), (8305, 8305), (8319, 8319), (8336, 8348), (8450, 8450), (8455, 8455), (8458, 8467), (8469, 8469), (8473, 8477), (8484, 8484), (8486, 8486), (8488, 8488), (8490, 8493), (8495, 8500), (8505, 8505), (8508, 8511), (8517, 8521), (8526, 8526), (8544, 8575), (8579, 8580), (9398, 9449), (11264, 11492), (11499, 11502), (11506, 11507), (11520, 11557), (11559, 11559), (11565, 11565), (42560, 42605), (42624, 42653), (42786, 42887), (42891, 42894), (42896, 42972), (42993, 42998), (43000, 43002), (43824, 43866), (43868, 43881), (43888, 43967), (64256, 64262), (64275, 64279), (65313, 65338), (65345, 65370), (66560, 66639), (66736, 66771), (66776, 66811), (66928, 66938), (66940, 66954), (66956, 66962), (66964, 66965), (66967, 66977), (66979, 66993), (66995, 67001), (67003, 67004), (67456, 67456), (67459, 67461), (67463, 67504), (67506, 67514), (68736, 68786), (68800, 68850), (68944, 68965), (68976, 68997), (71840, 71903), (93760, 93823), (93856, 93880), (93883, 93907), (119808, 119892), (119894, 119964), (119966, 119967), (119970, 119970), (119973, 119974), (119977, 119980), (119982, 119993), (119995, 119995), (119997, 120003), (120005, 120069), (120071, 120074), (120077, 120084), (120086, 120092), (120094, 120121), (120123, 120126), (120128, 120132), (120134, 120134), (120138, 120144), (120146, 120485), (120488, 120512), (120514, 120538), (120540, 120570), (120572, 120596), (120598, 120628), (120630, 120654), (120656, 120686), (120688, 120712), (120714, 120744), (120746, 120770), (120772, 120779), (122624, 122633), (122635, 122654), (122661, 122666), (122928, 122989), (125184, 125251), (127280, 127305), (127312, 127337), (127344, 127369)]
CASE_IGNORABLE_RANGES = [(39, 39), (46, 46), (58, 58), (94, 94), (96, 96), (168, 168), (173, 173), (175, 175), (180, 180), (183, 184), (688, 879), (884, 885), (890, 890), (900, 901), (903, 903), (1155, 1161), (1369, 1369), (1375, 1375), (1425, 1469), (1471, 1471), (1473, 1474), (1476, 1477), (1479, 1479), (1524, 1524), (1536, 1541), (1552, 1562), (1564, 1564), (1600, 1600), (1611, 1631), (1648, 1648), (1750, 1757), (1759, 1768), (1770, 1773), (1807, 1807), (1809, 1809), (1840, 1866), (1958, 1968), (2027, 2037), (2042, 2042), (2045, 2045), (2070, 2093), (2137, 2139), (2184, 2184), (2192, 2193), (2199, 2207), (2249, 2306), (2362, 2362), (2364, 2364), (2369, 2376), (2381, 2381), (2385, 2391), (2402, 2403), (2417, 2417), (2433, 2433), (2492, 2492), (2497, 2500), (2509, 2509), (2530, 2531), (2558, 2558), (2561, 2562), (2620, 2620), (2625, 2626), (2631, 2632), (2635, 2637), (2641, 2641), (2672, 2673), (2677, 2677), (2689, 2690), (2748, 2748), (2753, 2757), (2759, 2760), (2765, 2765), (2786, 2787), (2810, 2815), (2817, 2817), (2876, 2876), (2879, 2879), (2881, 2884), (2893, 2893), (2901, 2902), (2914, 2915), (2946, 2946), (3008, 3008), (3021, 3021), (3072, 3072), (3076, 3076), (3132, 3132), (3134, 3136), (3142, 3144), (3146, 3149), (3157, 3158), (3170, 3171), (3201, 3201), (3260, 3260), (3263, 3263), (3270, 3270), (3276, 3277), (3298, 3299), (3328, 3329), (3387, 3388), (3393, 3396), (3405, 3405), (3426, 3427), (3457, 3457), (3530, 3530), (3538, 3540), (3542, 3542), (3633, 3633), (3636, 3642), (3654, 3662), (3761, 3761), (3764, 3772), (3782, 3782), (3784, 3790), (3864, 3865), (3893, 3893), (3895, 3895), (3897, 3897), (3953, 3966), (3968, 3972), (3974, 3975), (3981, 3991), (3993, 4028), (4038, 4038), (4141, 4144), (4146, 4151), (4153, 4154), (4157, 4158), (4184, 4185), (4190, 4192), (4209, 4212), (4226, 4226), (4229, 4230), (4237, 4237), (4253, 4253), (4348, 4348), (4957, 4959), (5906, 5908), (5938, 5939), (5970, 5971), (6002, 6003), (6068, 6069), (6071, 6077), (6086, 6086), (6089, 6099), (6103, 6103), (6109, 6109), (6155, 6159), (6211, 6211), (6277, 6278), (6313, 6313), (6432, 6434), (6439, 6440), (6450, 6450), (6457, 6459), (6679, 6680), (6683, 6683), (6742, 6742), (6744, 6750), (6752, 6752), (6754, 6754), (6757, 6764), (6771, 6780), (6783, 6783), (6823, 6823), (6832, 6877), (6880, 6891), (6912, 6915), (6964, 6964), (6966, 6970), (6972, 6972), (6978, 6978), (7019, 7027), (7040, 7041), (7074, 7077), (7080, 7081), (7083, 7085), (7142, 7142), (7144, 7145), (7149, 7149), (7151, 7153), (7212, 7219), (7222, 7223), (7288, 7293), (7376, 7378), (7380, 7392), (7394, 7400), (7405, 7405), (7412, 7412), (7416, 7417), (7468, 7530), (7544, 7544), (7579, 7679), (8125, 8125), (8127, 8129), (8141, 8143), (8157, 8159), (8173, 8175), (8189, 8190), (8203, 8207), (8216, 8217), (8228, 8228), (8231, 8231), (8234, 8238), (8288, 8292), (8294, 8303), (8305, 8305), (8319, 8319), (8336, 8348), (8400, 8432), (11388, 11389), (11503, 11505), (11631, 11631), (11647, 11647), (11744, 11775), (11823, 11823), (12293, 12293), (12330, 12333), (12337, 12341), (12347, 12347), (12441, 12446), (12540, 12542), (40981, 40981), (42232, 42237), (42508, 42508), (42607, 42610), (42612, 42621), (42623, 42623), (42652, 42655), (42736, 42737), (42752, 42785), (42864, 42864), (42888, 42890), (42993, 42996), (43000, 43001), (43010, 43010), (43014, 43014), (43019, 43019), (43045, 43046), (43052, 43052), (43204, 43205), (43232, 43249), (43263, 43263), (43302, 43309), (43335, 43345), (43392, 43394), (43443, 43443), (43446, 43449), (43452, 43453), (43471, 43471), (43493, 43494), (43561, 43566), (43569, 43570), (43573, 43574), (43587, 43587), (43596, 43596), (43632, 43632), (43644, 43644), (43696, 43696), (43698, 43700), (43703, 43704), (43710, 43711), (43713, 43713), (43741, 43741), (43756, 43757), (43763, 43764), (43766, 43766), (43867, 43871), (43881, 43883), (44005, 44005), (44008, 44008), (44013, 44013), (64286, 64286), (64434, 64450), (65024, 65039), (65043, 65043), (65056, 65071), (65106, 65106), (65109, 65109), (65279, 65279), (65287, 65287), (65294, 65294), (65306, 65306), (65342, 65342), (65344, 65344), (65392, 65392), (65438, 65439), (65507, 65507), (65529, 65531), (66045, 66045), (66272, 66272), (66422, 66426), (67456, 67461), (67463, 67504), (67506, 67514), (68097, 68099), (68101, 68102), (68108, 68111), (68152, 68154), (68159, 68159), (68325, 68326), (68900, 68903), (68942, 68942), (68969, 68973), (68975, 68975), (69291, 69292), (69317, 69317), (69370, 69375), (69446, 69456), (69506, 69509), (69633, 69633), (69688, 69702), (69744, 69744), (69747, 69748), (69759, 69761), (69811, 69814), (69817, 69818), (69821, 69821), (69826, 69826), (69837, 69837), (69888, 69890), (69927, 69931), (69933, 69940), (70003, 70003), (70016, 70017), (70070, 70078), (70089, 70092), (70095, 70095), (70191, 70193), (70196, 70196), (70198, 70199), (70206, 70206), (70209, 70209), (70367, 70367), (70371, 70378), (70400, 70401), (70459, 70460), (70464, 70464), (70502, 70508), (70512, 70516), (70587, 70592), (70606, 70606), (70608, 70608), (70610, 70610), (70625, 70626), (70712, 70719), (70722, 70724), (70726, 70726), (70750, 70750), (70835, 70840), (70842, 70842), (70847, 70848), (70850, 70851), (71090, 71093), (71100, 71101), (71103, 71104), (71132, 71133), (71219, 71226), (71229, 71229), (71231, 71232), (71339, 71339), (71341, 71341), (71344, 71349), (71351, 71351), (71453, 71453), (71455, 71455), (71458, 71461), (71463, 71467), (71727, 71735), (71737, 71738), (71995, 71996), (71998, 71998), (72003, 72003), (72148, 72151), (72154, 72155), (72160, 72160), (72193, 72202), (72243, 72248), (72251, 72254), (72263, 72263), (72273, 72278), (72281, 72283), (72330, 72342), (72344, 72345), (72544, 72544), (72546, 72548), (72550, 72550), (72752, 72758), (72760, 72765), (72767, 72767), (72850, 72871), (72874, 72880), (72882, 72883), (72885, 72886), (73009, 73014), (73018, 73018), (73020, 73021), (73023, 73029), (73031, 73031), (73104, 73105), (73109, 73109), (73111, 73111), (73177, 73177), (73459, 73460), (73472, 73473), (73526, 73530), (73536, 73536), (73538, 73538), (73562, 73562), (78896, 78912), (78919, 78933), (90398, 90409), (90413, 90415), (92912, 92916), (92976, 92982), (92992, 92995), (93504, 93506), (93547, 93548), (94031, 94031), (94095, 94111), (94176, 94177), (94179, 94180), (94194, 94195), (110576, 110579), (110581, 110587), (110589, 110590), (113821, 113822), (113824, 113827), (118528, 118573), (118576, 118598), (119143, 119145), (119155, 119170), (119173, 119179), (119210, 119213), (119362, 119364), (121344, 121398), (121403, 121452), (121461, 121461), (121476, 121476), (121499, 121503), (121505, 121519), (122880, 122886), (122888, 122904), (122907, 122913), (122915, 122916), (122918, 122922), (122928, 122989), (123023, 123023), (123184, 123197), (123566, 123566), (123628, 123631), (124139, 124143), (124398, 124399), (124643, 124643), (124646, 124646), (124654, 124655), (124661, 124661), (124671, 124671), (125136, 125142), (125252, 125259), (127995, 127999), (917505, 917505), (917536, 917631), (917760, 917999)]


def _in_ranges(cp: int, ranges: list[tuple[int, int]]) -> bool:
    lo, hi = 0, len(ranges) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        a, b = ranges[mid]
        if cp < a:
            hi = mid - 1
        elif cp > b:
            lo = mid + 1
        else:
            return True
    return False


class Undefined:
    def __repr__(self) -> str:
        return "undefined"


UNDEFINED = Undefined()


class JsThrow(Exception):
    """DomainError or runtime TypeError raised by the TypeScript source."""

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def domain(code: str, message: str) -> JsThrow:
    return JsThrow(message, code)


# ---------------------------------------------------------------- JS helpers

def utf16_units(s: str) -> list[int]:
    units: list[int] = []
    for ch in s:
        cp = ord(ch)
        if cp > 0xFFFF:
            cp -= 0x10000
            units.append(0xD800 + (cp >> 10))
            units.append(0xDC00 + (cp & 0x3FF))
        else:
            units.append(cp)
    return units


def units_to_str(units: list[int]) -> str:
    out: list[str] = []
    i = 0
    while i < len(units):
        u = units[i]
        if 0xD800 <= u <= 0xDBFF and i + 1 < len(units) and 0xDC00 <= units[i + 1] <= 0xDFFF:
            out.append(chr(0x10000 + ((u - 0xD800) << 10) + (units[i + 1] - 0xDC00)))
            i += 2
        elif 0xD800 <= u <= 0xDFFF:
            out.append("\ufffd")
            i += 1
        else:
            out.append(chr(u))
            i += 1
    return "".join(out)


def js_length(v: Any, prop: str = "length") -> Any:
    """JavaScript v.length (may be undefined for numbers/booleans/objects)."""
    if v is UNDEFINED:
        raise JsThrow(f"Cannot read properties of undefined (reading '{prop}')")
    if v is None:
        raise JsThrow(f"Cannot read properties of null (reading '{prop}')")
    if isinstance(v, str):
        return len(utf16_units(v))
    if isinstance(v, list):
        return len(v)
    return UNDEFINED


def get_prop(v: Any, key: str) -> Any:
    if v is UNDEFINED:
        raise JsThrow(f"Cannot read properties of undefined (reading '{key}')")
    if v is None:
        raise JsThrow(f"Cannot read properties of null (reading '{key}')")
    if isinstance(v, dict):
        return v.get(key, UNDEFINED)
    if isinstance(v, list):
        if key == "length":
            return len(v)
        if re.fullmatch(r"0|[1-9][0-9]*", key):
            i = int(key)
            if i < len(v):
                return v[i]
        return UNDEFINED
    if isinstance(v, str):
        if key == "length":
            return len(utf16_units(v))
        if re.fullmatch(r"0|[1-9][0-9]*", key):
            units = utf16_units(v)
            i = int(key)
            if i < len(units):
                return units_to_str([units[i]])
        return UNDEFINED
    return UNDEFINED


def is_strict_equal(a: Any, b: Any) -> bool:
    if a is UNDEFINED or b is UNDEFINED:
        return a is UNDEFINED and b is UNDEFINED
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    return a is b


def js_number_to_string(x: float | int) -> str:
    if isinstance(x, int):
        return str(x)
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if x == 0:
        return "0"
    r = repr(float(x))
    neg = r.startswith("-")
    if neg:
        r = r[1:]
    if "e" in r:
        mant, exp = r.split("e")
        exp_i = int(exp)
    else:
        mant, exp_i = r, 0
    if "." in mant:
        ip, fp = mant.split(".")
    else:
        ip, fp = mant, ""
    digits = (ip + fp).lstrip("0")
    lead = len(ip + fp) - len(digits)
    n = len(ip) - lead + exp_i
    digits = digits.rstrip("0") or "0"
    k = len(digits)
    if k <= n <= 21:
        out = digits + "0" * (n - k)
    elif 0 < n <= 21:
        out = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        out = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        out = digits[0] + ("." + digits[1:] if k > 1 else "") + ("e+" if e >= 0 else "e-") + str(abs(e))
    return ("-" + out) if neg else out


def js_to_string(v: Any) -> str:
    if v is UNDEFINED:
        return "undefined"
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return js_number_to_string(v)
    if isinstance(v, str):
        return v
    if isinstance(v, list):
        return ",".join("" if (e is None or e is UNDEFINED) else js_to_string(e) for e in v)
    return "[object Object]"


def js_trim(s: str) -> str:
    return s.strip(JS_TRIM_CHARS)


def js_lower(s: str) -> str:
    chars = list(s)
    out: list[str] = []
    for i, ch in enumerate(chars):
        cp = ord(ch)
        if cp < 0x80:
            out.append(ch.lower())
            continue
        if cp == 0x3A3:
            before = False
            j = i - 1
            while j >= 0:
                c = ord(chars[j])
                if _in_ranges(c, CASE_IGNORABLE_RANGES):
                    j -= 1
                    continue
                before = _in_ranges(c, CASED_RANGES)
                break
            after = False
            j = i + 1
            while j < len(chars):
                c = ord(chars[j])
                if _in_ranges(c, CASE_IGNORABLE_RANGES):
                    j += 1
                    continue
                after = _in_ranges(c, CASED_RANGES)
                break
            out.append("\u03c2" if before and not after else "\u03c3")
            continue
        if cp in LOWER_OVERRIDES:
            out.append(LOWER_OVERRIDES[cp])
            continue
        out.append(ch.lower())
    return "".join(out)


def call_method_string(v: Any, expr: str, method: str) -> str:
    """Evaluate expr.method() where the method exists only on strings."""
    if v is UNDEFINED:
        raise JsThrow(f"Cannot read properties of undefined (reading '{method}')")
    if v is None:
        raise JsThrow(f"Cannot read properties of null (reading '{method}')")
    if not isinstance(v, str):
        raise JsThrow(f"{expr}.{method} is not a function")
    if method == "trim":
        return js_trim(v)
    if method == "toLowerCase":
        return js_lower(v)
    raise AssertionError(method)


def js_iterate(v: Any) -> list[Any]:
    """for...of iteration; strings yield code points."""
    if isinstance(v, list):
        return list(v)
    if isinstance(v, str):
        return list(v)
    raise JsThrow("value is not iterable")


def js_set_size(v: Any) -> int:
    if isinstance(v, list):
        uniq: list[Any] = []
        for e in v:
            if not any(_same_value_zero(e, u) for u in uniq):
                uniq.append(e)
        return len(uniq)
    if isinstance(v, str):
        return len(set(v))
    if v is None:
        raise JsThrow("object is not iterable (cannot read property Symbol(Symbol.iterator))")
    if isinstance(v, bool):
        raise JsThrow(f"boolean {'true' if v else 'false'} is not iterable (cannot read property Symbol(Symbol.iterator))")
    if isinstance(v, (int, float)):
        raise JsThrow(f"number {js_number_to_string(v)} is not iterable (cannot read property Symbol(Symbol.iterator))")
    raise JsThrow("object is not iterable (cannot read property Symbol(Symbol.iterator))")


def _same_value_zero(a: Any, b: Any) -> bool:
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return is_strict_equal(a, b)


def js_includes(v: Any, needle: Any, expr: str) -> bool:
    """v.includes(needle) for arrays (SameValueZero) or strings (substring)."""
    if v is UNDEFINED:
        raise JsThrow("Cannot read properties of undefined (reading 'includes')")
    if v is None:
        raise JsThrow("Cannot read properties of null (reading 'includes')")
    if isinstance(v, list):
        return any(_same_value_zero(e, needle) for e in v)
    if isinstance(v, str):
        return js_to_string(needle) in v
    raise JsThrow(f"{expr}.includes is not a function")


def is_safe_integer(v: Any) -> bool:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    if isinstance(v, float):
        if not math.isfinite(v) or v != math.floor(v):
            return False
    return abs(v) <= MAX_SAFE_INTEGER


def number_le_zero(v: Any) -> bool:
    return v <= 0


def length_eq_zero(n: Any) -> bool:
    return n is not UNDEFINED and n == 0


def length_gt(n: Any, limit: int) -> bool:
    return n is not UNDEFINED and n > limit


def length_le_zero(n: Any) -> bool:
    return n is not UNDEFINED and n <= 0


# ------------------------------------------------------- attachment.ts port

def has_control_characters(value: Any) -> bool:
    for character in js_iterate(value):
        if character is UNDEFINED:
            raise JsThrow("Cannot read properties of undefined (reading 'codePointAt')")
        if character is None:
            raise JsThrow("Cannot read properties of null (reading 'codePointAt')")
        if not isinstance(character, str):
            raise JsThrow("character.codePointAt is not a function")
        cp = ord(character[0]) if character else None
        if cp is not None and (cp < 0x20 or cp == 0x7F):
            return True
    return False


def assert_unique_bounded_list(values: Any, label: str) -> None:
    n = js_length(values)
    if length_eq_zero(n) or length_gt(n, MAX_POLICY_LIST_ITEMS) or js_set_size(values) != n:
        raise domain("INVALID_ATTACHMENT_POLICY", f"{label} must be a non-empty bounded unique list.")


def validate_attachment_file_policy(policy: Any) -> Any:
    pref = js_length(get_prop(policy, "policyRef"))
    did = js_length(get_prop(policy, "deploymentId"))
    msize = get_prop(policy, "maxAttachmentSizeBytes")
    mcount = get_prop(policy, "maxAttachmentsPerMessage")
    if (
        length_eq_zero(pref)
        or length_eq_zero(did)
        or not is_safe_integer(msize)
        or number_le_zero(msize)
        or not is_safe_integer(mcount)
        or number_le_zero(mcount)
        or (mcount is not UNDEFINED and mcount > 20)
    ):
        raise domain("INVALID_ATTACHMENT_POLICY", "Attachment policy limits or identifiers are invalid.")

    cats = get_prop(policy, "allowedMediaCategories")
    types = get_prop(policy, "allowedMediaTypes")
    exts = get_prop(policy, "allowedExtensions")
    assert_unique_bounded_list(cats, "Media categories")
    assert_unique_bounded_list(types, "Media types")
    assert_unique_bounded_list(exts, "Extensions")

    for media_type in js_iterate(types):
        lower = call_method_string(media_type, "mediaType", "toLowerCase")
        n = js_length(media_type)
        if not is_strict_equal(media_type, lower) or length_gt(n, MAX_MEDIA_TYPE_LENGTH) or not (
            isinstance(media_type, str) and MEDIA_TYPE_RE.fullmatch(media_type)
        ):
            raise domain("INVALID_ATTACHMENT_POLICY", "Attachment policy contains an invalid normalized media type.")

    for extension in js_iterate(exts):
        lower = call_method_string(extension, "extension", "toLowerCase")
        if not is_strict_equal(extension, lower) or not (
            isinstance(extension, str) and EXTENSION_RE.fullmatch(extension)
        ):
            raise domain("INVALID_ATTACHMENT_POLICY", "Attachment policy contains an invalid normalized extension.")
    return policy


def _is_allowed_filename_char(ch: str) -> bool:
    return ch.isascii() and (ch.isalnum() or ch in "._ -")


def safe_filename(original: Any) -> str:
    if original is UNDEFINED:
        raise JsThrow("Cannot read properties of undefined (reading 'split')")
    if original is None:
        raise JsThrow("Cannot read properties of null (reading 'split')")
    if not isinstance(original, str):
        raise JsThrow("original.split is not a function")
    parts = re.split(r"[\\/]", original)
    basename = parts[-1]
    candidate = "".join(ch if _is_allowed_filename_char(ch) else "_" for ch in basename)
    candidate = candidate.lstrip(". ")
    candidate = candidate.rstrip(". ")
    candidate = re.sub(r" +", " ", candidate)
    if len(candidate) == 0:
        candidate = "attachment"
    units = utf16_units(candidate)
    return units_to_str(units[:MAX_SAFE_FILENAME_LENGTH])


def extension_from_filename(filename: str) -> str:
    units = utf16_units(filename)
    dot = -1
    for i, u in enumerate(units):
        if u == 0x2E:
            dot = i
    if dot <= 0 or dot == len(units) - 1:
        return ""
    return js_lower(units_to_str(units[dot + 1:]))


def normalize_declared_attachment_metadata(inp: Any, policy: Any) -> dict:
    validate_attachment_file_policy(policy)

    fname = get_prop(inp, "originalDisplayFilename")
    n = js_length(fname)
    if length_eq_zero(n) or length_gt(n, MAX_ORIGINAL_FILENAME_LENGTH) or has_control_characters(fname):
        raise domain("INVALID_ATTACHMENT_METADATA", "Attachment display filename is invalid.")

    size = get_prop(inp, "sizeBytes")
    max_size = get_prop(policy, "maxAttachmentSizeBytes")
    if not is_safe_integer(size) or number_le_zero(size) or size > max_size:
        raise domain("INVALID_ATTACHMENT_METADATA", "Attachment size is outside the configured policy.")

    category = get_prop(inp, "declaredMediaCategory")
    if not js_includes(get_prop(policy, "allowedMediaCategories"), category, "policy.allowedMediaCategories"):
        raise domain("INVALID_ATTACHMENT_METADATA", "Declared attachment media category is not permitted.")

    normalized_media_type = call_method_string(get_prop(inp, "declaredMediaType"), "input.declaredMediaType", "trim")
    normalized_media_type = js_lower(normalized_media_type)
    n = len(utf16_units(normalized_media_type))
    if (
        n == 0
        or n > MAX_MEDIA_TYPE_LENGTH
        or not MEDIA_TYPE_RE.fullmatch(normalized_media_type)
        or not js_includes(get_prop(policy, "allowedMediaTypes"), normalized_media_type, "policy.allowedMediaTypes")
    ):
        raise domain("INVALID_ATTACHMENT_METADATA", "Declared attachment media type is not permitted.")

    safe_download = safe_filename(fname)
    normalized_extension = extension_from_filename(safe_download)
    if len(utf16_units(normalized_extension)) == 0 or not js_includes(
        get_prop(policy, "allowedExtensions"), normalized_extension, "policy.allowedExtensions"
    ):
        raise domain("INVALID_ATTACHMENT_METADATA", "Declared attachment filename extension is not permitted.")

    return {
        "originalDisplayFilename": fname,
        "safeDownloadFilename": safe_download,
        "normalizedMediaCategory": category,
        "normalizedMediaType": normalized_media_type,
        "normalizedExtension": normalized_extension,
        "sizeBytes": size,
    }


STATES = ["PENDING_UPLOAD", "QUARANTINED", "CLEAN", "REJECTED", "DELETED"]
OUTCOMES = ["CLEAN", "MALICIOUS", "INDETERMINATE"]


def validate_attachment(att: Any) -> Any:
    checks_zero = [js_length(get_prop(att, k)) for k in ("attachmentId", "deploymentId", "threadId", "messageId", "contentRef")]
    safe = get_prop(att, "safeDownloadFilename")
    safe_len = js_length(safe)
    size = get_prop(att, "sizeBytes")
    version = get_prop(att, "version")
    if (
        any(length_eq_zero(x) for x in checks_zero)
        or length_eq_zero(safe_len)
        or length_gt(safe_len, MAX_SAFE_FILENAME_LENGTH)
        or has_control_characters(safe)
        or js_includes(safe, "/", "attachment.safeDownloadFilename")
        or js_includes(safe, "\\", "attachment.safeDownloadFilename")
        or not is_safe_integer(size)
        or number_le_zero(size)
        or not is_safe_integer(version)
        or number_le_zero(version)
        or not js_includes(STATES, get_prop(att, "state"), "states")
    ):
        raise domain("INVALID_ATTACHMENT_METADATA", "Attachment metadata is invalid.")
    return att


def apply_attachment_scan_result(att: Any, scan_ref: Any, outcome: Any, at: Any) -> Any:
    n = js_length(scan_ref)
    if (
        length_eq_zero(n)
        or length_gt(n, MAX_SCAN_RESULT_REF_LENGTH)
        or has_control_characters(scan_ref)
        or not js_includes(OUTCOMES, outcome, "outcomes")
    ):
        raise domain("INVALID_SCAN_RESULT", "Normalized attachment scan result is invalid.")
    last_ref = get_prop(att, "lastScanResultRef")
    if is_strict_equal(last_ref, scan_ref):
        if is_strict_equal(get_prop(att, "lastScanOutcome"), outcome):
            return ("same", att)
        raise domain("INVALID_SCAN_RESULT", "A replayed scan result reference changed outcome.")
    if not is_strict_equal(get_prop(att, "state"), "QUARANTINED"):
        raise domain("INVALID_ATTACHMENT_STATE", "Attachment is not eligible for a scan-state transition.")
    state = "CLEAN" if outcome == "CLEAN" else "REJECTED" if outcome == "MALICIOUS" else "QUARANTINED"
    out: dict = dict(att) if isinstance(att, dict) else {}
    if not isinstance(att, dict):
        # Spreading arrays/strings/primitives copies index keys only.
        if isinstance(att, list):
            out = {str(i): e for i, e in enumerate(att)}
        elif isinstance(att, str):
            out = {str(i): c for i, c in enumerate(att)}
    out["state"] = state
    version = get_prop(att, "version")
    out["version"] = js_add_one(version)
    out["lastScanResultRef"] = scan_ref
    out["lastScanOutcome"] = outcome
    out["lastScanAt"] = at
    return ("new", out)


def js_add_one(v: Any) -> Any:
    if isinstance(v, bool):
        return 2 if v else 1
    if isinstance(v, (int, float)):
        return v + 1
    if v is None:
        return 1
    if v is UNDEFINED:
        return None  # NaN -> serialized as null
    if isinstance(v, str):
        try:
            return float(v.strip(JS_TRIM_CHARS) or "0") + 1
        except ValueError:
            return None
    return None


def require_attachment_retrievable(att: Any) -> None:
    state = get_prop(att, "state")
    if not is_strict_equal(state, "CLEAN") or not (get_prop(att, "deletedAt") is UNDEFINED):
        raise domain("INVALID_ATTACHMENT_STATE", "Attachment is not eligible for normal retrieval.")


# ------------------------------------------------------------- request layer

OPERATIONS = {
    "normalize": "normalize",
    "normalizeDeclaredAttachmentMetadata": "normalize",
    "policy": "policy",
    "validateAttachmentFilePolicy": "policy",
    "attachment": "attachment",
    "validateAttachment": "attachment",
    "scan": "scan",
    "applyAttachmentScanResult": "scan",
    "retrieve": "retrieve",
    "requireAttachmentRetrievable": "retrieve",
}


def run_request(root: Any) -> dict:
    op_raw = get_prop(root, "operation") if isinstance(root, (dict, list, str)) else UNDEFINED
    op = OPERATIONS.get(op_raw) if isinstance(op_raw, str) else None
    rep: dict = {
        "valid": False,
        "operation": op_raw if isinstance(op_raw, str) else None,
        "safe_filename": None,
        "normalized": None,
        "result": None,
        "error_code": None,
        "errors": [],
    }
    if op is None:
        rep["errors"] = ["Request operation must be one of: normalize, policy, attachment, scan, retrieve."]
        rep["error_count"] = 1
        return rep
    try:
        if op == "normalize":
            res = normalize_declared_attachment_metadata(get_prop(root, "input"), get_prop(root, "policy"))
            rep["normalized"] = res
            rep["safe_filename"] = res["safeDownloadFilename"]
        elif op == "policy":
            validate_attachment_file_policy(get_prop(root, "policy"))
            rep["result"] = True
        elif op == "attachment":
            validate_attachment(get_prop(root, "attachment"))
            rep["result"] = True
        elif op == "scan":
            _, out = apply_attachment_scan_result(
                get_prop(root, "attachment"),
                get_prop(root, "scanResultRef"),
                get_prop(root, "outcome"),
                get_prop(root, "at"),
            )
            rep["result"] = {
                "state": out.get("state"),
                "version": out.get("version"),
                "lastScanResultRef": out.get("lastScanResultRef"),
                "lastScanOutcome": out.get("lastScanOutcome"),
                "lastScanAt": out.get("lastScanAt"),
            }
        elif op == "retrieve":
            require_attachment_retrievable(get_prop(root, "attachment"))
            rep["result"] = True
        rep["valid"] = True
    except JsThrow as e:
        rep["errors"] = [e.message]
        rep["error_code"] = e.code
    rep["error_count"] = len(rep["errors"])
    return rep


def _sanitize_numbers(v: Any) -> Any:
    """Map Blood's numeric model: overflow -> 0 (handled), keep ints as ints."""
    return v


def replace_lone_surrogates(v: Any) -> Any:
    if isinstance(v, str):
        if any(0xD800 <= ord(c) <= 0xDFFF for c in v):
            return "".join("\ufffd" if 0xD800 <= ord(c) <= 0xDFFF else c for c in v)
        return v
    if isinstance(v, list):
        return [replace_lone_surrogates(e) for e in v]
    if isinstance(v, dict):
        return {replace_lone_surrogates(k): replace_lone_surrogates(x) for k, x in v.items()}
    return v


_NUM_RE = re.compile(r"(-?)(\d+)(?:\.(\d+))?(?:[eE]([+-]?\d+))?")


def blood_number(token: str) -> Any:
    """Numbers as the Blood JSON value exposes them through f64 conversion."""
    x = float(token)
    if x == 0.0 and any(ch in "123456789" for ch in _NUM_RE.match(token).group(2) + (_NUM_RE.match(token).group(3) or "")):
        # Underflow to zero, or overflow that Blood reports as 0.0.
        m = _NUM_RE.match(token)
        digits = (m.group(2) + (m.group(3) or "")).lstrip("0")
        exp = int(m.group(4) or "0")
        lead_exp = len(m.group(2).lstrip("0")) - 1 + exp if m.group(2).lstrip("0") else None
        if lead_exp is None:
            frac = m.group(3) or ""
            stripped = frac.lstrip("0")
            lead_exp = -(len(frac) - len(stripped)) - 1 + exp
        if lead_exp >= 16:
            return math.inf if not token.startswith("-") else -math.inf
        return 0
    if math.isinf(x):
        return x
    if x == int(x) and abs(x) < 1e21:
        return int(x)
    return x


def parse_json(text: str) -> Any:
    def reject(c: str) -> Any:
        raise ValueError(f"invalid constant {c}")

    value = json.loads(text, parse_constant=reject, parse_int=blood_number, parse_float=blood_number)
    return replace_lone_surrogates(value)


def render_json(rep: dict) -> str:
    return json.dumps(rep, separators=(",", ":"), ensure_ascii=False) + "\n"


def render_human(rep: dict, source: str) -> str:
    lines = [f"sx-attachment-metadata: {source}"]
    op = rep["operation"] if rep["operation"] is not None else "<unknown>"
    lines.append(f"operation: {op}")
    if rep["safe_filename"] is not None:
        lines.append(f"safe_filename: {rep['safe_filename']}")
    if rep["error_code"] is not None:
        lines.append(f"error_code: {rep['error_code']}")
    lines.append(f"errors: {rep['error_count']}")
    for e in rep["errors"]:
        lines.append(f"  - {e}")
    lines.append("result: VALID" if rep["valid"] else "result: INVALID")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    json_mode = False
    file_arg: str | None = None
    for a in argv:
        if a == "--json":
            json_mode = True
        elif file_arg is None:
            file_arg = a
    from_stdin = file_arg is None or file_arg == "-"
    source = "<stdin>" if from_stdin else file_arg
    try:
        if from_stdin:
            raw = sys.stdin.buffer.read()
        else:
            with open(source, "rb") as fh:
                raw = fh.read()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        print(f"sx-attachment-metadata: cannot read {source}", file=sys.stderr)
        return 2
    try:
        root = parse_json(text)
    except (ValueError, RecursionError):
        print(f"sx-attachment-metadata: invalid JSON in {source}", file=sys.stderr)
        return 2
    rep = run_request(root)
    sys.stdout.write(render_json(rep) if json_mode else render_human(rep, source))
    return 0 if rep["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
