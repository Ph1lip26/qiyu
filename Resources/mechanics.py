"""中文车辆计算助手：轴荷转移与理想对称开放式差速器。"""

from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction
import re

_BAD = object()
_NUM = r"[+-]?\d+(?:\.\d+)?"
_UNUM = r"\d+(?:\.\d+)?"
_LEN_UNIT = r"mm|毫米|m|米"
_RPM_UNIT = r"rpm|r\s*/\s*min|r／min|转/分钟|转每分钟|转/分|转每分"
_LEN = rf"(?P<v>{_UNUM})\s*(?P<u>{_LEN_UNIT})(?![A-Za-z/²])"


def _clean(text):
    return (text.replace("−", "-").replace("－", "-").replace("＋", "+")
            .replace("　", " ").replace("＝", "="))


def _frac(value):
    return Fraction(value)


def _fmt(value):
    value = Fraction(value)
    if value.denominator == 1:
        return str(value.numerator)
    with localcontext() as ctx:
        ctx.prec = 32
        d = (Decimal(value.numerator) / Decimal(value.denominator)).quantize(
            Decimal("0.000001"), rounding=ROUND_HALF_UP)
    s = format(d, "f").rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def _signed(value):
    value = Fraction(value)
    if value > 0:
        return "+" + _fmt(value)
    return _fmt(value)


def _length(value, unit):
    v = _frac(value)
    return v / 1000 if unit.lower() in ("mm", "毫米") else v


def _same(values):
    if not values:
        return None
    first = values[0]
    return first if all(v == first for v in values[1:]) else _BAD


def _solve_load(text):
    if re.search(r"坡|斜|倾角|非水平|不水平|弯道|曲线|竖直", text):
        return None
    if not re.search(r"水平(?:的)?(?:路面|道路|地面|路)", text):
        return None
    if re.search(r"匀速|静止", text):
        return None

    ignore = re.search(
        r"(?:不计|忽略|不考虑|无须考虑|无需考虑)"
        r"(?:空气|滚动|行驶|其他|任何|一切|所有|各种|摩擦)?阻力"
        r"|(?:无|没有)(?:空气|滚动|行驶|其他|任何|一切|所有|各种|摩擦)?阻力"
        r"|阻力(?:忽略不计|不计)", text)
    negated = re.search(
        r"(?:不能|不可|无法|并未|没有|并非)(?:忽略|不计)", text)
    counted = re.search(
        r"(?<![不未])(?:计入|考虑|计及|包含|受|存在|加上)"
        r"(?:空气|滚动|行驶|其他|所有|各种|摩擦|路面)?阻力", text)
    if not ignore or negated or counted:
        return None

    masses = []
    for m in re.finditer(
            rf"(?:整车质量|车辆质量|车重|质量)\s*(?:为|是|=|：|:)?\s*"
            rf"({_UNUM})\s*(?:kg|千克|公斤)(?![A-Za-z])", text, re.I):
        masses.append(_frac(m.group(1)))
    for m in re.finditer(
            rf"(?<![A-Za-z])m\s*=\s*({_UNUM})\s*(?:kg|千克|公斤)(?![A-Za-z])",
            text, re.I):
        masses.append(_frac(m.group(1)))
    mass = _same(masses)

    bases = [_length(m.group("v"), m.group("u")) for m in re.finditer(
        rf"(?:轴距|(?<![A-Za-z])L\s*=)\s*(?:为|是|=|：|:)?\s*{_LEN}", text, re.I)]
    base = _same(bases)

    heights = [_length(m.group("v"), m.group("u")) for m in re.finditer(
        rf"(?:质心高度|质心高|重心高度|重心高|(?<![A-Za-z])h\s*=)"
        rf"\s*(?:为|是|=|：|:)?\s*{_LEN}", text, re.I)]
    height = _same(heights)

    if mass in (None, _BAD) or base in (None, _BAD) or height in (None, _BAD):
        return None
    if mass <= 0 or base <= 0 or height <= 0:
        return None

    acc = _acceleration(text)
    if acc is None or acc is _BAD:
        return None

    sides = re.findall(r"(前|后)(?:轴|轮)", text)
    if len(set(sides)) != 1:
        return None
    target = sides[0]
    if not (re.search(r"(?:法向|垂直)?(?:载荷|轮荷)", text)
            and re.search(r"变化|改变|增量|转移", text)):
        return None

    sign = -1 if target == "前" else 1
    raw = Fraction(sign) * mass * acc * height / base
    other = "后" if target == "前" else "前"
    op = "-" if sign < 0 else "+"
    a_txt = f"({_fmt(acc)})" if acc < 0 else _fmt(acc)
    expr = f"{op}{_fmt(mass)}×{a_txt}×{_fmt(height)}/{_fmt(base)}"
    return (
        f"公式：ΔN{target} = {op}m·a·h/L（a 向前为正）\n"
        f"代入：ΔN{target} = {expr}\n"
        f"结果：ΔN{target} = {_signed(raw)} N\n"
        f"守恒复核：ΔN{other} = {_signed(-raw)} N，ΔN前 + ΔN后 = 0 N"
    )


def _acceleration(text):
    pat = re.compile(
        rf"(?<![A-Za-z0-9.])({_NUM})\s*"
        r"(m\s*/\s*s(?:\s*(?:²|\^2|2))|米\s*/\s*秒(?:\s*(?:²|\^2|2))|米每二次方秒)",
        re.I)
    matches = list(pat.finditer(text))
    if not matches:
        return None
    values = []
    for m in matches:
        num = m.group(1)
        val = _frac(num)
        before = text[:m.start()]
        after = text[m.end():]
        clause_before = re.split(r"[，,。；;！!？?\n]", before)[-1]
        clause_after = re.split(r"[，,。；;！!？?\n]", after)[0]
        ctx = (before[-14:] + clause_before[-12:] + "|" + after[:14]
               + clause_after[:18])
        forward = re.search(r"向前|前向|正向|前进|加速(?!度)", ctx)
        backward = re.search(r"向后|后向|反向|倒车|后退", ctx)
        brake = re.search(r"制动|刹车|减速度|减速", ctx)
        if forward and backward:
            return _BAD
        if brake:
            if forward or val < 0:
                return _BAD
            values.append(-val)
        elif forward:
            if val < 0:
                return _BAD
            values.append(val)
        elif backward:
            if val < 0:
                return _BAD
            values.append(-val)
        elif num[0] in "+-" or val == 0:
            values.append(val)
        else:
            return _BAD
    return _same(values)


def _solve_diff(text):
    if "差速器" not in text:
        return None
    if re.search(r"非对称|不对称|非理想|不理想|非开放|不开放|限滑|LSD|托森|粘性|"
                 r"摩擦片|锁止式差速器|差速锁", text, re.I):
        return None
    if not all(k in text for k in ("理想", "对称", "开放", "差速器")):
        return None

    carriers = [_frac(m.group(1)) for m in re.finditer(
        rf"(?:差速器壳体|差速器壳|差速器外壳|壳体)(?:的)?转速"
        rf"\s*(?:为|是|=|：|:)?\s*({_NUM})\s*(?:{_RPM_UNIT})", text, re.I)]
    carrier = _same(carriers)
    if carrier in (None, _BAD) or carrier <= 0:
        return None

    locks = set()
    for m in re.finditer(
            rf"(左|右)(?:侧)?(?:半轴|输出轴|车轮)\s*(?:被)?(?:锁止|锁死|锁定|固定|卡死)",
            text):
        locks.add(m.group(1))
    for m in re.finditer(
            rf"(?:锁止|锁死|锁定|固定|卡死)\s*(左|右)(?:侧)?(?:半轴|输出轴|车轮)", text):
        locks.add(m.group(1))
    if len(locks) > 1:
        return None

    shaft_re = re.compile(
        rf"(左|右)(?:侧)?(?:半轴|输出轴|车轮)(?:的)?(?:转速)?"
        rf"\s*(?:为|是|=|：|:)?\s*({_NUM})(?:\s*({_RPM_UNIT}))?", re.I)
    given = {}
    for m in shaft_re.finditer(text):
        if not m.group(3):
            return None
        side, val = m.group(1), _frac(m.group(2))
        if side in given and given[side] != val:
            return None
        given[side] = val
    for side in locks:
        if side in given and given[side] != 0:
            return None
        given[side] = Fraction(0)
    if len(given) != 1:
        return None

    targets = set()
    target_patterns = [
        r"(左|右)(?:侧)?(?:半轴|输出轴)(?:的)?转速\s*(?:应|应该|应当)?"
        r"\s*(?:是|为|等于)?\s*(?:多少|多大|几|何值|多高)",
        r"(?:求|问|计算|则)\s*(左|右)(?:侧)?(?:半轴|输出轴)(?:的)?转速",
        r"(左|右)(?:侧)?(?:半轴|输出轴)(?:的)?转速\s*(?:是|为)?\s*[?？]",
    ]
    for p in target_patterns:
        targets.update(re.findall(p, text))
    if len(targets) != 1:
        return None
    target = next(iter(targets))
    if target in given:
        return None
    known_side, known_val = next(iter(given.items()))
    result = 2 * carrier - known_val
    other_known = known_val

    if re.search(r"(?:仅|只)(?:需|需要|要)?\s*(?:回答|答|输出|给出|写)?\s*"
                 r"(?:一个)?\s*(?:数字|数值|数)", text):
        return _fmt(result)

    known_expr = _fmt(other_known)
    if target == "右":
        subst = f"2×{_fmt(carrier)} rpm = {known_expr} + n右"
    else:
        subst = f"2×{_fmt(carrier)} rpm = n左 + {known_expr}"
    sum_sides = other_known + result
    return (
        "公式：2n壳 = n左 + n右\n"
        f"代入：{subst} = {_fmt(2 * carrier)} rpm\n"
        f"结果：n{target} = {_signed(result)} rpm\n"
        f"守恒复核：n左 + n右 = {_fmt(sum_sides)} rpm，"
        f"(n左 + n右)/2 = {_fmt(sum_sides / 2)} rpm = n壳"
    )


def solve(text):
    """识别并求解两类严格适用模型；不适用、缺参或有歧义时返回 None。"""
    if not isinstance(text, str) or not text.strip():
        return None
    text = _clean(text)
    if "差速器" in text:
        return _solve_diff(text)
    return _solve_load(text)