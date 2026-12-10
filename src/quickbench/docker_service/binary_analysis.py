from __future__ import annotations

import re
from typing import Any

MAX_SYMBOLS_PER_SECTION = 100

_SECTION_PATTERN = re.compile(
    r"^\s*\[\s*(\d+)\]\s+(\S+)\s+(\S+)\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+"
    r"([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s*([A-Za-z]*)\s+(\d+)\s+(\d+)\s+(\d+)\s*$"
)


def _category(name: str, flags: str) -> str:
    if name.startswith((".debug", ".zdebug")):
        return "debug"
    if "X" in flags or name.startswith((".text", ".plt")) or name in {".init", ".fini"}:
        return "code"
    if name.startswith((".rodata", ".srodata", ".eh_frame", ".gcc_except_table")):
        return "rodata"
    if name.startswith((".bss", ".sbss", ".tbss")):
        return "bss"
    if name.startswith((".data", ".sdata", ".tdata", ".got", ".init_array", ".fini_array")):
        return "data"
    return "other"


def parse_elf_breakdown(
    section_output: str,
    symbol_output: str,
    max_symbols_per_section: int = MAX_SYMBOLS_PER_SECTION,
    file_size_bytes: int | None = None,
) -> dict[str, Any]:
    if max_symbols_per_section < 1:
        raise ValueError("Symbol limit must be at least one")
    if file_size_bytes is not None and file_size_bytes < 0:
        raise ValueError("File size must not be negative")

    sections: dict[int, dict[str, Any]] = {}
    for line in section_output.splitlines():
        match = _SECTION_PATTERN.match(line)
        if match is None:
            continue
        index, name, section_type, address, _offset, size, _entry_size, flags, _link, _info, _alignment = match.groups()
        sections[int(index)] = {
            "index": int(index),
            "name": name,
            "type": section_type,
            "address": f"0x{address.lower()}",
            "size_bytes": int(size, 16),
            "flags": {
                "alloc": "A" in flags,
                "exec": "X" in flags,
                "write": "W" in flags,
            },
            "category": _category(name, flags),
            "symbols": [],
            "symbols_omitted": 0,
            "omitted_bytes": 0,
        }
    if not sections:
        raise ValueError("No ELF sections could be parsed")

    symbols: dict[int, dict[tuple[int, int, str, str], dict[str, Any]]] = {index: {} for index in sections}
    for line in symbol_output.splitlines():
        fields = line.split(None, 7)
        if len(fields) < 7 or not re.fullmatch(r"\d+:", fields[0]):
            continue
        symbol_type = fields[3]
        kind = {"FUNC": "function", "IFUNC": "function", "OBJECT": "object", "TLS": "object"}.get(symbol_type)
        section_index = fields[6]
        if kind is None or not section_index.isdigit() or int(section_index) not in sections:
            continue
        name = fields[7].strip() if len(fields) > 7 else ""
        if not name:
            continue
        try:
            address = int(fields[1], 16)
            size = int(fields[2])
        except ValueError as exc:
            raise ValueError(f"Invalid ELF symbol row: {line}") from exc
        index = int(section_index)
        key = (address, size, kind, name)
        symbols[index].setdefault(
            key,
            {
                "name": name,
                "kind": kind,
                "size_bytes": size,
                "address": f"0x{fields[1].lower()}",
            },
        )

    total_size = sum(section["size_bytes"] for section in sections.values())
    symbol_count = 0
    for index, section in sections.items():
        all_symbols = sorted(symbols[index].values(), key=lambda symbol: (-symbol["size_bytes"], symbol["name"].casefold()))
        symbol_count += len(all_symbols)
        section["symbols"] = all_symbols[:max_symbols_per_section]
        omitted = all_symbols[max_symbols_per_section:]
        section["symbols_omitted"] = len(omitted)
        section["omitted_bytes"] = sum(symbol["size_bytes"] for symbol in omitted)
        section["size_percent"] = round(section["size_bytes"] * 100 / total_size, 4) if total_size else 0.0

    return {
        "total_size_bytes": total_size,
        "file_size_bytes": file_size_bytes if file_size_bytes is not None else total_size,
        "symbol_count": symbol_count,
        "sections": list(sections.values()),
    }
