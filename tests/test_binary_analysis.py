from __future__ import annotations

import pytest

from quickbench.docker_service.binary_analysis import parse_elf_breakdown

SECTIONS = """
  [ 1] .text             PROGBITS        0000000000001000 001000 00000020 00  AX  0   0 16
  [ 2] .rodata           PROGBITS        0000000000002000 002000 00000010 00   A  0   0  4
  [ 3] .bss              NOBITS          0000000000003000 003000 00000008 00  WA  0   0  4
  [ 4] .init_array       INIT_ARRAY      0000000000004000 004000 00000008 08  WA  0   0  8
"""

SYMBOLS = """
Symbol table '.symtab' contains 4 entries:
   Num:    Value          Size Type    Bind   Vis      Ndx Name
     1: 0000000000001000    16 FUNC    LOCAL  DEFAULT    1 demo()
     2: 0000000000001010     8 FUNC    GLOBAL DEFAULT    1 longer_function()
     3: 0000000000002000     4 OBJECT  GLOBAL DEFAULT    2 constant_value
     4: 0000000000003000     8 OBJECT  LOCAL  DEFAULT    3 state
"""


def test_parse_elf_sections_and_assign_symbols_by_section_index() -> None:
    result = parse_elf_breakdown(SECTIONS, SYMBOLS)

    assert result["total_size_bytes"] == 64
    assert result["symbol_count"] == 4
    text, rodata, bss, init_array = result["sections"]
    assert (text["name"], text["size_bytes"], text["size_percent"]) == (".text", 32, 50.0)
    assert text["flags"] == {"alloc": True, "exec": True, "write": False}
    assert text["category"] == "code"
    assert text["symbols"][0] == {
        "name": "demo()",
        "kind": "function",
        "size_bytes": 16,
        "address": "0x0000000000001000",
    }
    assert rodata["category"] == "rodata"
    assert rodata["symbols"][0]["kind"] == "object"
    assert bss["category"] == "bss"
    assert bss["symbols"][0]["name"] == "state"
    assert init_array["category"] == "data"


def test_symbol_limit_reports_omitted_count_and_bytes() -> None:
    rows = [f" {index}: {index:016x} {index} FUNC GLOBAL DEFAULT 1 function_{index}" for index in range(1, 103)]

    result = parse_elf_breakdown(SECTIONS, "\n".join(rows))
    text = result["sections"][0]

    assert len(text["symbols"]) == 100
    assert text["symbols_omitted"] == 2
    assert text["omitted_bytes"] == 3
    assert text["symbols"][0]["size_bytes"] == 102


def test_stripped_elf_sections_report_no_symbols() -> None:
    result = parse_elf_breakdown(SECTIONS, "There are no symbols in this file.")

    assert result["symbol_count"] == 0
    assert all(not section["symbols"] for section in result["sections"])
    assert all(section["symbols_omitted"] == 0 for section in result["sections"])


def test_section_percentages_use_section_total_and_keep_file_size() -> None:
    result = parse_elf_breakdown(SECTIONS, SYMBOLS, file_size_bytes=112)

    assert result["total_size_bytes"] == 64
    assert result["file_size_bytes"] == 112
    assert result["sections"][0]["size_percent"] == 50.0


def test_invalid_section_output_is_rejected() -> None:
    with pytest.raises(ValueError, match="No ELF sections"):
        parse_elf_breakdown("not readelf output", "")


def test_symbol_limit_must_be_positive() -> None:
    with pytest.raises(ValueError, match="at least one"):
        parse_elf_breakdown(SECTIONS, SYMBOLS, max_symbols_per_section=0)
