"""Regression tests ensuring raw LaTeX nodes inside table cells are ignored during width measurement."""

from __future__ import annotations

from types import SimpleNamespace

from docutils import nodes
from docutils.frontend import get_default_settings
from docutils.parsers.rst import Parser
from docutils.utils import new_document

from doxtr_pdf_theme_core.ast_processors.landscape import process_landscape_ast
from doxtr_pdf_theme_core.ast_processors.tables import process_tables_ast


def _make_latex_app() -> SimpleNamespace:
    return SimpleNamespace(
        builder=SimpleNamespace(format="latex"),
        config=SimpleNamespace(
            doxtr_enable_table_processor=True,
            doxtr_enable_landscape_processor=True,
            doxtr_table_auto_landscape=True,
            doxtr_landscape_min_columns=4,
            doxtr_landscape_skip_table_classes=[],
            doxtr_table_break_chars="/._-:",
            doxtr_table_nobreak_patterns=[],
        ),
    )


def _build_four_col_table(*, with_raw: bool) -> nodes.document:
    doc = new_document("", get_default_settings(Parser()))
    table = nodes.table()
    tgroup = nodes.tgroup(cols=4)
    for _ in range(4):
        tgroup += nodes.colspec(colwidth=25)

    thead = nodes.thead()
    hrow = nodes.row()
    for heading in ("Total", "Open", "Closed", "Mean TTF"):
        entry = nodes.entry()
        if with_raw:
            entry += nodes.raw(
                "",
                r"\doxtrSecopsCellColor{ddSecopsSummaryBg}",
                format="latex",
            )
        entry += nodes.paragraph("", heading)
        hrow += entry
    thead += hrow
    tgroup += thead

    tbody = nodes.tbody()
    brow = nodes.row()
    for col_idx, val in enumerate(("8", "4", "4", "11.5d")):
        entry = nodes.entry()
        if with_raw and col_idx == 1:
            entry += nodes.raw(
                "",
                r"\doxtrSmartTableCellColor{ddSmartTableToneDanger}",
                format="latex",
            )
        entry += nodes.paragraph("", val)
        brow += entry
    tbody += brow
    tgroup += tbody

    table += tgroup
    doc += table
    return doc


def test_raw_cell_color_nodes_do_not_inflate_table_width_or_get_mangled() -> None:
    app = _make_latex_app()
    doc_plain = _build_four_col_table(with_raw=False)
    doc_raw = _build_four_col_table(with_raw=True)

    process_tables_ast(app, doc_plain, "index")
    process_tables_ast(app, doc_raw, "index")

    plain_table = next(doc_plain.findall(nodes.table))
    raw_table = next(doc_raw.findall(nodes.table))

    # Width computed from visible text only: identical with and without nodes.raw
    # and strictly within portrait width (not inflated past 160mm to ~550mm).
    assert raw_table["doxtr_min_table_width_mm"] == plain_table["doxtr_min_table_width_mm"]
    assert raw_table["doxtr_min_table_width_mm"] < 160.0

    # Verify Phase 1 did not inject \allowbreak{} or \mbox{} inside raw LaTeX nodes.
    raw_payloads = [node.astext() for node in raw_table.findall(nodes.raw)]
    assert raw_payloads == [
        r"\doxtrSecopsCellColor{ddSecopsSummaryBg}",
        r"\doxtrSecopsCellColor{ddSecopsSummaryBg}",
        r"\doxtrSecopsCellColor{ddSecopsSummaryBg}",
        r"\doxtrSecopsCellColor{ddSecopsSummaryBg}",
        r"\doxtrSmartTableCellColor{ddSmartTableToneDanger}",
    ]
    for payload in raw_payloads:
        assert r"\allowbreak" not in payload
        assert r"\mbox" not in payload

    # Adaptive landscape effective column count matches plain table (not inflated to [25]).
    process_landscape_ast(app, doc_plain, "index")
    process_landscape_ast(app, doc_raw, "index")
    plain_wrappers = [
        n.astext() for n in doc_plain.findall(nodes.raw) if "doxtradaptivelandscape" in n.astext()
    ]
    raw_wrappers = [
        n.astext() for n in doc_raw.findall(nodes.raw) if "doxtradaptivelandscape" in n.astext()
    ]
    assert raw_wrappers == plain_wrappers
    assert any(r"\begin{doxtradaptivelandscape}[5]" in w for w in raw_wrappers)
