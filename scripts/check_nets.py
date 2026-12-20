"""Compare net membership by physical (designator, pad) endpoint. Python 3.9+."""
import argparse
from collections import defaultdict
import csv
from pathlib import Path
import re
import sys

NC = "<NC>"
COLUMNS = ("Net", "Designator", "Pin")
MARKERS = ("[", "]", "(", ")")


def csv_endpoints(stream):
    reader = csv.reader(stream, strict=True)
    header = [s.strip() for s in next(reader, [])]
    if sorted(header) != sorted(COLUMNS):
        raise ValueError("仅接受 Net,Designator,Pin 三列表头")
    indices = [header.index(k) for k in COLUMNS]
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"第 {reader.line_num} 行列数错误")
        yield reader.line_num, *(row[i].strip() for i in indices)


def protel_endpoints(stream):
    """Strict subset with optional leading component records and one block per net."""
    components, blocks = set(), set()
    opening = None
    for line_no, raw in enumerate(stream, 1):
        text = raw.strip()
        if not text:
            continue
        if not text.isprintable():
            raise ValueError(f"第 {line_no} 行有控制字符，请检查格式和编码")
        if opening is None:
            if text not in ("[", "(") or (text == "[" and blocks):
                raise ValueError(f"第 {line_no} 行不符合 Protel 纯文本块格式")
            opening, start, name, count = text, line_no, None, 0
            continue
        if text in MARKERS:
            if text != ("]" if opening == "[" else ")") or not name:
                raise ValueError(f"第 {line_no} 行分隔符不匹配或空块")
            if opening == "(" and not count:
                raise ValueError(f"第 {start} 行网络块缺少端点")
            opening = None
            continue
        if name is None:
            name = text
            if opening == "[":
                if not valid_id(name) or name.upper() in components:
                    raise ValueError(f"第 {line_no} 行元件位号无效或重复 {name}")
                components.add(name.upper())
            else:
                if name.casefold() == NC.casefold():
                    raise ValueError(f"第 {line_no} 行 {NC} 仅允许在 CSV 显式标注单个未接脚")
                if name.casefold() in blocks:
                    raise ValueError(f"第 {line_no} 行同名多块 {name}，可能是独立铜岛，禁止合并")
                blocks.add(name.casefold())
        elif opening == "(":
            if text.count("-") != 1:
                raise ValueError(f"第 {line_no} 行应为单个无歧义的 位号-焊盘号，复杂编号请核对后使用 CSV")
            designator, pin = text.split("-")
            if components and designator.upper() not in components:
                raise ValueError(f"第 {line_no} 行位号 {designator} 未在元件块声明")
            count += 1
            yield line_no, name, designator, pin
        # Remaining component fields (footprint, comment, etc.) are outside this check.
    if opening is not None:
        raise ValueError(f"第 {start} 行开始的块未闭合")


def valid_id(value):
    return value.isprintable() and bool(re.fullmatch(r"[^\s?,;()\[\]]+", value))


def read(path, encoding):
    parser = {".csv": csv_endpoints, ".net": protel_endpoints}.get(path.suffix.lower())
    if not parser:
        raise ValueError(f"{path} 仅支持 .csv 和经典 Protel 纯文本 .net")
    endpoints, names, designators = {}, {}, {}
    try:
        with path.open(encoding=encoding, newline="") as stream:
            for line, net, designator, pin in parser(stream):
                if not net or not net.isprintable() or not valid_id(designator) or not valid_id(pin):
                    raise ValueError(f"第 {line} 行网名、位号或焊盘号无效，未接脚用 {NC}")
                if names.setdefault(net.casefold(), net) != net or (net.casefold() == NC.casefold() and net != NC):
                    raise ValueError(f"第 {line} 行网名大小写有歧义 {net}")
                if designators.setdefault(designator.upper(), designator) != designator:
                    raise ValueError(f"第 {line} 行位号大小写有歧义 {designator}")
                key = (designator.upper(), pin)
                if key in endpoints:
                    raise ValueError(f"第 {line} 行端点 {key[0]}.{pin} 重复出现于 {endpoints[key]} 和 {net}")
                endpoints[key] = net
        if not endpoints:
            raise ValueError("没有可比较的端点")
    except (ValueError, csv.Error) as exc:
        raise ValueError(f"{path} | {exc}") from exc
    return endpoints


def groups(endpoints):
    result = defaultdict(set)
    for endpoint, net in endpoints.items():
        if net != NC:
            result[net].add(endpoint)
    return result


def compare(expected, actual):
    before, after = groups(expected), groups(actual)
    print(f"预期 {len(expected)} 端点 / {len(before)} 网，实际 {len(actual)} 端点 / {len(after)} 网")
    changes = []
    for ref, pin in sorted(expected.keys() | actual.keys()):
        key = ref, pin
        if key not in actual:
            changes.append(f"缺少 {ref}.{pin} 预期 {expected[key]}")
        elif key not in expected:
            changes.append(f"多出 {ref}.{pin} 实际 {actual[key]}")
        elif expected[key] != actual[key]:
            changes.append(f"换网 {ref}.{pin} {expected[key]} → {actual[key]}")

    for net, members in sorted(before.items()):
        targets = {actual[k] for k in members if k in actual} - {NC}
        if len(targets) > 1:
            changes.append(f"拆网 {net} → {', '.join(sorted(targets))}")
        elif targets:
            target = next(iter(targets))
            if target != net and after[target] == members:
                if target not in before and net not in after:
                    changes.append(f"疑似纯改名 {net} → {target}，端点集合相同，仍需核对网名引用与规则")
                else:
                    changes.append(f"网名重用 {net} → {target}，端点集合相同，检查标签互换")
    for net, members in sorted(after.items()):
        sources = {expected[k] for k in members if k in expected} - {NC}
        if len(sources) > 1:
            changes.append(f"并网 {', '.join(sorted(sources))} → {net}")
    return changes


def main():
    p = argparse.ArgumentParser(description="逐端点核对设计意图与实际网表，支持 CSV 或经典 Protel 文本 .net")
    p.add_argument("expected", type=Path)
    p.add_argument("actual", type=Path)
    p.add_argument("--encoding", choices=("utf-8-sig", "gbk"), default="utf-8-sig", help="两份输入的编码")
    p.add_argument("--actual-encoding", choices=("utf-8-sig", "gbk"), help="单独指定实际网表编码")
    args = p.parse_args()
    try:
        expected = read(args.expected, args.encoding)
        actual = read(args.actual, args.actual_encoding or args.encoding)
    except (ValueError, OSError) as exc:
        p.error(str(exc))
    changes = compare(expected, actual)
    for change in changes:
        print(f"[差异] {change}")
    if not changes:
        print("[一致] 限于输入的端点和网名，仍需核实来源、未列引脚、实际铜层导通与 DRC。")
    return int(bool(changes))


if __name__ == "__main__":
    sys.exit(main())
