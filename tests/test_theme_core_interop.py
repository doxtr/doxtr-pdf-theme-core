"""Tests verifying doxtr-pdf-theme-core interoperability with doxtr-theme-core."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import re

from sphinx.application import Sphinx

from doxtr_theme_core import (
    ColorPalette,
    FontSpec,
    ThemeSpec,
    get_contrast_ratio,
    register_brand_theme,
)


def test_color_scheme_dark_and_brand_inheritance_in_pdf_core(tmp_path: Path) -> None:
    register_brand_theme(
        ThemeSpec(
            name="interoptst",
            light=ColorPalette(primary="#123456", page="#FFFFFF"),
            dark=ColorPalette(primary="#88CCFF", page="#1F1F24"),
            fonts=FontSpec(
                main_font="Ubuntu",
                sans_font="Ubuntu Sans",
                mono_font="Ubuntu Mono",
            ),
        )
    )

    srcdir = tmp_path / "src"
    outdir = tmp_path / "out"
    doctreedir = tmp_path / "doctrees"
    srcdir.mkdir()
    (srcdir / "conf.py").write_text(
        "\n".join(
            [
                "project = 'PdfCoreInterop'",
                "extensions = ['doxtr_theme_core', 'doxtr_pdf_theme_core']",
                "doxtr_theme_brand = 'interoptst'",
                "doxtr_color_scheme = 'dark'",
            ]
        ),
        encoding="utf-8",
    )
    (srcdir / "index.rst").write_text(
        "Interop\n=======\n\n.. stylebox:: note\n   :title: Hello\n\n   Body.\n",
        encoding="utf-8",
    )
    app = Sphinx(str(srcdir), str(srcdir), str(outdir), str(doctreedir), buildername="latex")
    app.build()

    assert app.config.doxtr_dark_mode is True
    assert app.config.doxtr_dark_semantic_palette["primary"] == "#88CCFF"
    tex = (outdir / "pdfcoreinterop.tex").read_text(encoding="utf-8")
    assert "Ubuntu Sans" in tex or "Ubuntu" in tex


def _assert_latex_pygments_wcag(sty_path: Path, code_bg: str, min_ratio: float = 4.5) -> None:
    sty = sty_path.read_text(encoding="utf-8")
    tokens = re.findall(r"PYG@tok@[^\n]+", sty)
    assert len(tokens) > 10
    for line in tokens:
        fbox_m = re.search(r"\\fcolorbox\[rgb\]\{[^}]+\}\{([0-9.]+),([0-9.]+),([0-9.]+)\}", line)
        cbox_m = None if fbox_m else re.search(r"\\colorbox\[rgb\]\{([0-9.]+),([0-9.]+),([0-9.]+)\}", line)
        m_bg = fbox_m or cbox_m
        bg = (
            "#{:02X}{:02X}{:02X}".format(*(int(round(float(x) * 255)) for x in m_bg.groups()))
            if m_bg
            else code_bg
        )
        for tc in re.finditer(r"\\textcolor\[rgb\]\{([0-9.]+),([0-9.]+),([0-9.]+)\}", line):
            fg = "#{:02X}{:02X}{:02X}".format(*(int(round(float(x) * 255)) for x in tc.groups()))
            assert get_contrast_ratio(fg, bg) >= min_ratio, f"{line} -> {fg} on {bg}"


def test_pdf_codeblock_and_pygments_wcag_light_and_dark(tmp_path: Path) -> None:
    for mode, bg in (("light", "#F8FAFF"), ("dark", "#2D2D2D")):
        srcdir = tmp_path / f"src_{mode}"
        outdir = tmp_path / f"out_{mode}"
        srcdir.mkdir()
        (srcdir / "conf.py").write_text(
            "\n".join(
                [
                    "project = 'WcagCodePdf'",
                    "extensions = ['doxtr_theme_core', 'doxtr_pdf_theme_core']",
                    f"doxtr_color_scheme = {mode!r}",
                    "doxtr_code = {'generic': {'title_background_color': '#FFFFFF', 'title_font_color': '#EEEEEE', 'content_font_color': '#D0D0D0'}}",
                ]
            ),
            encoding="utf-8",
        )
        (srcdir / "index.rst").write_text(
            "Code\n====\n\n.. code-block:: python\n\n   # comment\n   x = 123\n",
            encoding="utf-8",
        )
        app = Sphinx(str(srcdir), str(srcdir), str(outdir), str(tmp_path / f"dt_{mode}"), buildername="latex")
        app.build()
        _assert_latex_pygments_wcag(outdir / "sphinxhighlight.sty", app.config._doxtr_resolved_code_bg or bg)
        # Low-contrast code title/content font colors were adjusted away from near-white
        preamble = app.config.latex_elements.get("preamble", "")
        assert r"\definecolor{ddcodetitlefg_generic}{rgb}{0.933, 0.933, 0.933}" not in preamble
        assert r"\definecolor{ddcodefg_generic}{rgb}{0.816, 0.816, 0.816}" not in preamble


def _extract_tex_rgb_colors(tex: str) -> dict[str, str]:
    """Extract all \\definecolor{name}{rgb}{r, g, b} and Sphinx link colors as #RRGGBB."""
    colors: dict[str, str] = {}
    for name, r, g, b in re.findall(
        r"\\definecolor\{([^}]+)\}\{rgb\}\{\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\}",
        tex,
    ):
        colors[name] = "#{:02X}{:02X}{:02X}".format(
            int(round(float(r) * 255)),
            int(round(float(g) * 255)),
            int(round(float(b) * 255)),
        )
    for link_key in ("InnerLinkColor", "OuterLinkColor"):
        m = re.search(
            rf"{link_key}=\{{rgb\}}\{{\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\}}",
            tex,
        )
        if m:
            colors[link_key] = "#{:02X}{:02X}{:02X}".format(
                *(int(round(float(x) * 255)) for x in m.groups())
            )
    return colors


def test_pdf_universal_wcag_enforcement_light_and_dark(tmp_path: Path) -> None:
    """Every text/icon foreground-background pair is WCAG-enforced in light & dark mode."""
    _has_sphinx_needs = importlib.util.find_spec("sphinx_needs") is not None
    _exts = ["doxtr_theme_core", "doxtr_pdf_theme_core"]
    if _has_sphinx_needs:
        _exts.append("sphinx_needs")

    for mode in ("light", "dark"):
        srcdir = tmp_path / f"src_{mode}"
        outdir = tmp_path / f"out_{mode}"
        srcdir.mkdir()
        (srcdir / "conf.py").write_text(
            "\n".join(
                [
                    "project = 'UniversalWcagPdf'",
                    "author = 'Doxtr Doc'",
                    f"extensions = {_exts!r}",
                    f"doxtr_color_scheme = {mode!r}",
                    "doxtr_wcag_level = 4.5",
                    "latex_toplevel_sectioning = 'part'",
                    "doxtr_dark_text_color = '#282828'",
                    "doxtr_title_page = {"
                    "  'page_color': 'dd:#1A1120',"
                    "  'title_color': '#FFFFFF' if doxtr_color_scheme == 'dark' else '#211829',"
                    "  'author_color': '#FFFFFF' if doxtr_color_scheme == 'dark' else '#211829',"
                    "  'subtitle_color': '#201627',"
                    "  'date_color': '#201627',"
                    "  'release_version_color': '#201627',"
                    "}",
                    "doxtr_parts = {"
                    "  'color': '#F5F5F5' if doxtr_color_scheme == 'light' else '#FFFFFF',"
                    "  'number_color': '#EDEDED',"
                    "  'number_part_color': '#E8E8E8',"
                    "  'number_number_color': '#EEEEEE',"
                    "  1: {'background_color': 'dd:#2C001E', 'font_color': '#350826', 'number_color': '#3A0A2A', 'epigraph_color': '#300522', 'epigraph_author_color': '#320624'},"
                    "}",
                    "doxtr_headings = {"
                    "  'chapter': {'color': '#F0F0F0', 'number_color': '#EAEAEA'},"
                    "  'section': {'color': '#EDEDED', 'number_color': '#E5E5E5'},"
                    "  'subsection': {'color': '#E8E8E8', 'number_color': '#E2E2E2'},"
                    "  'subsubsection': {'color': '#EFEFEF', 'number_color': '#EBEBEB'},"
                    "}",
                    "doxtr_epigraphs = {"
                    "  'color': '#EFEFEF',"
                    "  'author_color': '#EBEBEB',"
                    "  'chapter': {'color': '#E7E7E7', 'author_color': '#E3E3E3'},"
                    "}",
                    "doxtr_admonitions = {"
                    "  'note': {'title_background_color': 'dd:#2060A0', 'title_icon_box_background_color': 'dd:#184878', 'title_font_color': 'dd:#2568A8', 'title_icon_color': 'dd:#1D5080', 'content_background_color': 'dd:#EEF5FC', 'content_background_color_nested': 'dd:#000000', 'content_font_color': 'dd:#E4EEF8'},"
                    "  'error': {'title_background_color': 'dd:#BA5555', 'title_icon_box_background_color': 'dd:#993D3D', 'title_font_color': 'dd:#C06060', 'title_icon_color': 'dd:#A04444', 'content_background_color': 'dd:#1A1721', 'content_background_color_nested': 'dd:#EEEEEE', 'content_font_color': 'dd:#221E2A'},"
                    "}",
                    "doxtr_needs = {"
                    "  'generic': {'title_background_color': 'dd:#184878', 'title_color': 'dd:#1E5286', 'title_icon_color': 'dd:#225588', 'metadata_background_color': 'dd:#E8F4FC', 'metadata_font_color': 'dd:#DDF0FA', 'metadata_key_color': 'dd:#D5ECFA', 'content_background_color': 'dd:#FFFFFF', 'content_font_color': 'dd:#F2F2F2'},"
                    "  'req': {'title_background_color': 'dd:#1D4ED8', 'title_color': 'dd:#2558E0', 'title_icon_color': 'dd:#2A5EE5', 'metadata_background_color': 'dd:#E7F2FE', 'metadata_font_color': 'dd:#D8E9FC', 'metadata_key_color': 'dd:#60A5FA', 'content_background_color': 'dd:#FAF8FC', 'content_font_color': 'dd:#EFEBF5'},"
                    "}",
                    "doxtr_tables = {"
                    "  'generic': {'header_background_color': 'dd:#183060', 'header_font_color': 'dd:#203B72', 'title_background_color': 'dd:#183060', 'title_font_color': 'dd:#24407A', 'row_color_odd': 'dd:#111111', 'row_color_even': 'dd:#222222'},"
                    "}",
                    "doxtr_figures = {"
                    "  'generic': {'caption_background_color': 'dd:#F0F8FF', 'caption_font_color': 'dd:#E0F0FF'},"
                    "}",
                    "doxtr_containers = {"
                    "  'default': {'title_color': 'dd:#183060', 'title_font_color': 'dd:#1F3A70', 'title_icon_color': 'dd:#22407A', 'content_background_color': 'dd:#FAF8FC', 'content_font_color': 'dd:#EEEAF5'},"
                    "}",
                    "doxtr_sidebar = {'title_background_color': 'dd:#184878', 'title_font_color': 'dd:#205488', 'title_icon_color': 'dd:#245A90', 'content_background_color': 'dd:#F0F8FF', 'content_font_color': 'dd:#E2F0FC', 'subtitle_font_color': 'dd:#DCECFB'}",
                    "doxtr_highlights = {'content_background_color': 'dd:#FFF8DC', 'title_font_color': 'dd:#F5ECC8', 'content_font_color': 'dd:#F0E6BE'}",
                    "doxtr_todo = {'title_background_color': 'dd:#C0392B', 'title_font_color': 'dd:#CC4435', 'content_background_color': 'dd:#FBE9E7', 'content_font_color': 'dd:#F2D8D5'}",
                    "doxtr_topic = {'title_background_color': 'dd:#1E3A6E', 'title_font_color': 'dd:#26457E', 'title_icon_color': 'dd:#2A4A84', 'content_background_color': 'dd:#F0F4FA', 'content_font_color': 'dd:#E0E8F2'}",
                    "doxtr_contents = {'title_background_color': 'dd:#1E3A6E', 'title_font_color': 'dd:#26457E', 'title_icon_color': 'dd:#2A4A84', 'content_background_color': 'dd:#F0F4FA', 'content_font_color': 'dd:#E0E8F2'}",
                    "doxtr_links = {'inner_color': '#F2F2F2', 'outer_color': '#EEEEEE'}",
                ]
            ),
            encoding="utf-8",
        )
        (srcdir / "index.rst").write_text("Title\n=====\n\nBody.\n", encoding="utf-8")

        app = Sphinx(
            str(srcdir),
            str(srcdir),
            str(outdir),
            str(tmp_path / f"dt_{mode}"),
            buildername="latex",
        )
        app.build()

        tex = (outdir / "universalwcagpdf.tex").read_text(encoding="utf-8")
        c = _extract_tex_rgb_colors(tex)
        page_bg = c["ddpagebackground"]
        title_bg = c["titlepagecolor"]
        body_fg = c["ddbodytextcolor"]

        pairs = [
            # Page body & links
            ("ddbodytextcolor", page_bg),
            ("InnerLinkColor", page_bg),
            ("OuterLinkColor", page_bg),
            # Title page
            ("ddtitlecolor", title_bg),
            ("ddsubtitlecolor", title_bg),
            ("ddauthorcolor", title_bg),
            ("dddatecolor", title_bg),
            ("ddreleaseversioncolor", title_bg),
            # Parts (global & part 1 override)
            ("ddpartcolor", page_bg),
            ("ddpartnumbercolor", page_bg),
            ("ddpartnumberpartcolor", page_bg),
            ("ddpartnumbernumbercolor", page_bg),
            ("ddpart1color", "ddpartbg1"),
            ("ddpart1numbercolor", "ddpartbg1"),
            ("ddpartepigraph1color", "ddpartbg1"),
            ("ddpartepigraphauthor1color", "ddpartbg1"),
            # Headings
            ("ddchaptercolor", page_bg),
            ("ddchapternumbercolor", page_bg),
            ("ddsectioncolor", page_bg),
            ("ddsectionnumbercolor", page_bg),
            ("ddsubsectioncolor", page_bg),
            ("ddsubsectionnumbercolor", page_bg),
            ("ddsubsubsectioncolor", page_bg),
            ("ddsubsubsectionnumbercolor", page_bg),
            # Epigraphs
            ("ddepigraphcolor", page_bg),
            ("ddepigraphauthorcolor", page_bg),
            ("ddchapterepigraphcolor", page_bg),
            ("ddchapterepigraphauthorcolor", page_bg),
            # Tables
            ("ddtableheaderfg", "ddtableheaderbg"),
            ("ddconttitletextfgtable", "ddconttitlefgtable"),
            (body_fg, "sphinxTableRowColorOdd"),
            (body_fg, "sphinxTableRowColorEven"),
            # Figures
            ("ddfigcaptionfg", "ddfigcaptionbg"),
            # Containers
            ("ddconttitletextfgdefault", "ddconttitlefgdefault"),
            ("ddconticonfgdefault", "ddconttitlefgdefault"),
            ("ddcontcontentfgdefault", "ddcontcontentbgdefault"),
            # Sidebar
            ("ddsidebartitlefg", "ddsidebartitlebg"),
            ("ddsidebariconfg", "ddsidebartitlebg"),
            ("ddsidebarsubtitlefg", "ddsidebarcontentbg"),
            ("ddsidebarcontentfg", "ddsidebarcontentbg"),
            # Highlights, Todo, Topic, Contents
            ("ddhighlightstitlefg", "ddhighlightscontentbg"),
            ("ddhighlightscontentfg", "ddhighlightscontentbg"),
            ("ddtodotitlefg", "ddtodotitlebg"),
            ("ddtodocontentfg", "ddtodocontentbg"),
            ("ddtopictitlefg", "ddtopictitlebg"),
            ("ddtopiccontentfg", "ddtopiccontentbg"),
            ("ddcontentstitlefg", "ddcontentstitlebg"),
            ("ddcontentscontentfg", "ddcontentscontentbg"),
        ]

        for adm in ("note", "error"):
            pairs.extend([
                (f"ddadmon@{adm}@titlefg", f"ddadmon@{adm}@titlebg"),
                (f"ddadmon@{adm}@iconfg", f"ddadmon@{adm}@iconboxbg"),
                (f"ddadmon@{adm}@contentfg", f"ddadmon@{adm}@contentbg"),
                (f"ddadmon@{adm}@contentfg", f"ddadmon@{adm}@contentbgnested"),
            ])

        if _has_sphinx_needs:
            assert "ddneed@req@metakeyfg" in c
            for need in ("generic", "req"):
                pairs.extend([
                    (f"ddneed@{need}@titlefg", f"ddneed@{need}@titlebg"),
                    (f"ddneed@{need}@iconfg", f"ddneed@{need}@titlebg"),
                    (f"ddneed@{need}@metafg", f"ddneed@{need}@metabg"),
                    (f"ddneed@{need}@metakeyfg", f"ddneed@{need}@metabg"),
                    (f"ddneed@{need}@contentfg", f"ddneed@{need}@contentbg"),
                ])

        for fg_ref, bg_ref in pairs:
            fg_hex = fg_ref if fg_ref.startswith("#") else c[fg_ref]
            bg_hex = bg_ref if bg_ref.startswith("#") else c[bg_ref]
            ratio = get_contrast_ratio(fg_hex, bg_hex)
            assert ratio >= 4.5, f"[{mode}] {fg_ref} ({fg_hex}) on {bg_ref} ({bg_hex}) = {ratio:.2f}:1 < 4.5"


def test_pdf_core_honors_palette_text_pygments_and_spec_fonts(tmp_path: Path) -> None:
    font_dir = tmp_path / "spec_fonts"
    font_dir.mkdir()
    font_file = font_dir / "SpecSans-Regular.ttf"
    font_file.write_bytes(b"TTF0")

    for dark_mode in (False, True):
        src = tmp_path / f"src_{'dark' if dark_mode else 'light'}"
        out = tmp_path / f"out_{'dark' if dark_mode else 'light'}"
        src.mkdir()
        (src / "conf.py").write_text(
            f"""
from doxtr_theme_core import ColorPalette, FontSpec, ThemeSpec

project = "Palette Text PDF"
extensions = ["doxtr_pdf_theme_core"]
doxtr_dark_mode = {dark_mode!r}
doxtr_theme_spec = ThemeSpec(
    name="sol_mini",
    light=ColorPalette(
        primary="#268BD2",
        secondary="#2AA198",
        accent="#CB4B16",
        page="#FDF6E3",
        text="#586E75",
        surface="#EEE8D5",
    ),
    dark=ColorPalette(
        primary="#268BD2",
        secondary="#2AA198",
        accent="#CB4B16",
        page="#002B36",
        text="#839496",
        surface="#073642",
    ),
    fonts=FontSpec(
        main_font="SpecSans",
        sans_font="SpecSans",
        mono_font="SpecSans",
        registered_families={{
            "SpecSans": {{
                "dir": {str(font_dir)!r},
                "upright": "SpecSans-Regular.ttf",
            }}
        }},
    ),
    pygments_style="solarized-light",
    pygments_dark_style="solarized-dark",
)
doxtr_theme_defaults = {{
    "globals": {{"light": {{"wcag_level": 4.5}}}},
}}
""",
            encoding="utf-8",
        )
        (src / "index.rst").write_text("Test\n====\n\nParagraph.\n", encoding="utf-8")
        app = Sphinx(str(src), str(src), str(out), str(tmp_path / f"dt_{dark_mode}"), buildername="latex")
        app.build()
        tex = (out / "palettetextpdf.tex").read_text(encoding="utf-8")
        c = _extract_tex_rgb_colors(tex)

        expected_pyg = "solarized-dark" if dark_mode else "solarized-light"
        assert app.config.pygments_style == expected_pyg
        expected_text = "#839496" if dark_mode else "#586E75"
        assert c["ddbodytextcolor"].upper() == expected_text.upper()
        assert (out / "SpecSans-Regular.ttf").is_file()
        assert "\\defaultfontfeatures+[SpecSans]" in tex


def test_process_needs_ast_skips_needtable_rows() -> None:
    from types import SimpleNamespace
    from docutils import nodes
    from doxtr_pdf_theme_core.ast_processors.needs import process_needs_ast

    doc = nodes.document("", None)
    tbl = nodes.table(classes=["NEEDS_DATATABLES", "docutils"])
    tg = nodes.tgroup(cols=2)
    tbody = nodes.tbody()
    row = nodes.row(classes=["need", "needs_open"])
    entry1 = nodes.entry()
    tgt = nodes.target(ids=["REQ_001"])
    entry1 += tgt
    entry1 += nodes.paragraph(text="REQ_001")
    entry2 = nodes.entry()
    entry2 += nodes.paragraph(text="Open")
    row += entry1
    row += entry2
    tbody += row
    tg += nodes.colspec(colwidth=1)
    tg += nodes.colspec(colwidth=1)
    tg += tbody
    tbl += tg
    doc += tbl

    app = SimpleNamespace(
        config=SimpleNamespace(doxtr_enable_needs_processor=True),
        builder=SimpleNamespace(format="latex"),
        env=SimpleNamespace(_needs_all_needs={"REQ_001": {"title": "First", "type": "req", "docname": "index"}}),
    )
    process_needs_ast(app, doc, "index")

    # Needtable row must remain intact (NOT converted to doxtrneedboxrouter)
    rows = list(doc.traverse(nodes.row))
    assert len(rows) == 1
    assert rows[0] is row
    assert not any(isinstance(n, nodes.container) and "doxtr-flat-need" in n.get("classes", ()) for n in doc.traverse(nodes.container))


def test_pdf_core_needtable_wcag_borders_and_status_rows(tmp_path: Path) -> None:
    import shutil
    import subprocess

    for scheme in ("light", "dark"):
        src = tmp_path / f"nt_src_{scheme}"
        out = tmp_path / f"nt_out_{scheme}"
        src.mkdir()
        (src / "conf.py").write_text(
            f"""
project = "NeedsTableCorePDF"
extensions = ["doxtr_pdf_theme_core", "sphinx_needs"]
doxtr_color_scheme = {scheme!r}
""",
            encoding="utf-8",
        )
        (src / "index.rst").write_text(
            """
Needs Table PDF
===============

.. req:: First Requirement
   :id: CORE_001
   :status: implemented

   Cross link to :need:`CORE_002` and `Sphinx <https://www.sphinx-doc.org/>`_.

.. spec:: Second Spec
   :id: CORE_002
   :status: open
   :links: CORE_001

   Open specification.

.. req:: Progress Req
   :id: CORE_003
   :status: in_progress

   In progress item.

.. req:: Info Req
   :id: CORE_004
   :status: blue

   Info item.

.. req:: Gray Req
   :id: CORE_005
   :status: gray

   Gray item.

.. needtable:: Static Needs
   :columns: id, title, status, outgoing
   :style: table
   :style_row: needs_[[copy('status')]]

.. needtable:: Interactive Fallback Needs
   :columns: id, title, status
   :style: datatables
   :style_row: needs_[[copy('status')]]
""",
            encoding="utf-8",
        )
        app = Sphinx(str(src), str(src), str(out), str(tmp_path / f"nt_dt_{scheme}"), buildername="latex")
        app.build()

        tex = (out / "needstablecorepdf.tex").read_text(encoding="utf-8")
        c = _extract_tex_rgb_colors(tex)
        assert "ddtableborder" in c
        assert "black!30" not in tex
        for tone in ("green", "red", "yellow", "blue", "gray"):
            assert f"ddneedrow@{tone}" in c

        assert r"\rowcolor{ddneedrow@green}%" in tex
        assert r"\rowcolor{ddneedrow@red}%" in tex
        assert r"\rowcolor{ddneedrow@yellow}%" in tex
        assert r"\rowcolor{ddneedrow@blue}%" in tex
        assert r"\rowcolor{ddneedrow@gray}%" in tex
        assert r"\begin{doxtrneedboxrouter}" in tex

        page_bg = c["ddpagebackground"]
        body_fg = c["ddbodytextcolor"]
        inner_lnk = c["InnerLinkColor"]
        outer_lnk = c["OuterLinkColor"]
        for bg_key in (
            page_bg,
            "sphinxTableRowColorOdd",
            "sphinxTableRowColorEven",
            "ddneedrow@green",
            "ddneedrow@red",
            "ddneedrow@yellow",
            "ddneedrow@blue",
            "ddneedrow@gray",
            "ddcontcontentbgdefault",
            "ddadmon@generic@contentbg",
            "ddadmon@generic@contentbgnested",
            "ddneed@req@metabg",
        ):
            if not bg_key.startswith("#") and bg_key not in c:
                continue
            bg_hex = bg_key if bg_key.startswith("#") else c[bg_key]
            for fg_hex, lbl in ((body_fg, "body"), (inner_lnk, "InnerLink"), (outer_lnk, "OuterLink")):
                ratio = get_contrast_ratio(fg_hex, bg_hex)
                assert ratio >= 4.5, f"[{scheme}] {lbl} ({fg_hex}) on {bg_key} ({bg_hex}) = {ratio:.2f}"

        if scheme == "dark":
            from doxtr_theme_core.colors import _get_luminance

            assert _get_luminance(c["ddcontcontentbgdefault"]) < 0.15, c["ddcontcontentbgdefault"]
            assert _get_luminance(c["ddneed@req@metabg"]) < 0.15, c["ddneed@req@metabg"]

        lualatex = shutil.which("lualatex")
        if scheme == "dark" and lualatex:
            for _ in range(2):
                res = subprocess.run(
                    [lualatex, "-interaction=nonstopmode", "-halt-on-error", "needstablecorepdf.tex"],
                    cwd=out,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                assert res.returncode == 0, f"lualatex failed:\n{res.stdout[-2000:]}"
            assert (out / "needstablecorepdf.pdf").stat().st_size > 1000
