"""Read the embedded InteractiveHtmlBomForAD dataset without running HTML or JS."""
import json
import re
from pathlib import Path

# Limits for local engineering exports. Don't expand an arbitrary file without bounds.
MAX_HTML = 64 * 1024 * 1024
MAX_UNITS = 32 * 1024 * 1024
MAX_CODES = 1_000_000
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
# LZ-String stores low-order bits first in codes, but high-order bits first in digits.
DIGITS = {c: int(f"{i:06b}"[::-1], 2) for i, c in enumerate(ALPHABET)}
EMBED = re.compile(
    r"""\b(?:var|let|const)\s+pcbdata\s*=\s*JSON\.parse\(\s*"""
    r"""LZString\.decompressFromBase64\(\s*(["'])([A-Za-z0-9+/]+={0,3})\1\s*\)\s*\)"""
)


def decompress(payload):
    """Decode LZ-String compressToBase64, whose symbols are UTF-16 code units."""
    data = iter(payload.rstrip("="))
    bits = available = 0

    def take(width):
        nonlocal bits, available
        while available < width:
            try:
                bits |= DIGITS[next(data)] << available
            except (StopIteration, KeyError) as exc:
                raise ValueError("压缩数据无效或被截断") from exc
            available += 6
        value = bits & ((1 << width) - 1)
        bits >>= width
        available -= width
        return value

    dictionary = [None, None, None]  # codes 0/1 = new literal, 2 = end
    previous = ""
    chunks = []
    length = 0
    while True:
        code = take(len(dictionary).bit_length())
        if code == 2:
            break
        if code < 2:
            word = chr(take(8 if code == 0 else 16))
            dictionary.append(word)
        elif code < len(dictionary):
            word = dictionary[code]
        elif code == len(dictionary) and previous:
            word = previous + previous[0]
        else:
            raise ValueError("LZ-String 字典索引异常")
        if previous:
            dictionary.append(previous + word[0])
        previous = word
        length += len(word)
        if length > MAX_UNITS or len(dictionary) > MAX_CODES:
            raise ValueError("数据超限，请关闭走线、网表和铺铜后重导")
        chunks.append(word)
    return "".join(chunks).encode("utf-16-le", "surrogatepass").decode("utf-16-le")


def read_html(path):
    path = Path(path)
    if path.stat().st_size > MAX_HTML:
        raise ValueError("HTML 超过 64 MiB，请简化导出")
    html = path.read_text(encoding="utf-8-sig")
    matches = list(EMBED.finditer(html))
    if len(matches) != 1:
        raise ValueError("找不到唯一的 InteractiveHtmlBomForAD 压缩 pcbdata，核对版本和文件")
    board = json.loads(decompress(matches[0][2]))
    if not isinstance(board, dict) or not isinstance(board.get("bom"), dict):
        raise ValueError("HTML 缺少 pcbdata.bom")
    return board
