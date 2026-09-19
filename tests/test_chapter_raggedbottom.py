"""
Tests for the chapter-opening ragged-bottom guard in the preamble.

Verifies preamble.tex_t contains the expected \\raggedbottom/\\flushbottom
scoping block when doxtr_chapter_raggedbottom_guard is True, and that the
config value is registered and threaded into template_vars in __init__.py.
"""

from pathlib import Path

from jinja2 import Environment

_PKG_DIR = Path(__file__).resolve().parent.parent / "doxtr_pdf_theme_core"
_PREAMBLE_PATH = _PKG_DIR / "preamble.tex_t"
_INIT_PATH = _PKG_DIR / "__init__.py"


def _read_preamble() -> str:
    return _PREAMBLE_PATH.read_text(encoding="utf-8")


def _read_init() -> str:
    return _INIT_PATH.read_text(encoding="utf-8")


def _jinja_env() -> Environment:
    """Replicate the project's custom-delimiter Jinja2 environment.

    Mirrors the Environment built in doxtr_pdf_theme_core/__init__.py for the
    preamble template (``<% %>`` blocks, ``<< >>`` variables, ``<# #>``
    comments).
    """
    return Environment(
        block_start_string="<%",
        block_end_string="%>",
        variable_start_string="<<",
        variable_end_string=">>",
        comment_start_string="<#",
        comment_end_string="#>",
    )


def _extract_guard_fragment(preamble: str) -> str:
    """Return the chapter-raggedbottom guard block including its Jinja gate.

    Slices from the opening ``<% if doxtr_chapter_raggedbottom_guard %>`` to the
    first ``<% endif %>`` that follows it, so the fragment can be rendered in
    isolation (the full preamble requires dozens of unrelated template vars).
    """
    start = preamble.index("<% if doxtr_chapter_raggedbottom_guard %>")
    end = preamble.index("<% endif %>", start) + len("<% endif %>")
    return preamble[start:end]


class TestChapterRaggedBottomGuardPresent:
    """Verify the chapter-opening ragged-bottom guard block in preamble.tex_t."""

    def test_jinja_conditional_guard(self):
        """The block must be gated by the doxtr_chapter_raggedbottom_guard conditional."""
        preamble = _read_preamble()
        assert "<% if doxtr_chapter_raggedbottom_guard %>" in preamble

    def test_comment_header_present(self):
        """The block must include the identifying comment header."""
        preamble = _read_preamble()
        assert "CHAPTER-OPENING RAGGED BOTTOM GUARD" in preamble

    def test_newif_switch_defined(self):
        r"""The \newif switch and its initial false state must be defined."""
        preamble = _read_preamble()
        assert r"\newif\ifdoxtr@chapterragged" in preamble
        assert r"\doxtr@chapterraggedfalse" in preamble

    def test_restore_flushbottom_command_defined(self):
        r"""\doxtr@restoreflushbottom must be defined and restore \flushbottom."""
        preamble = _read_preamble()
        assert r"\newcommand*{\doxtr@restoreflushbottom}{%" in preamble
        # Restore command must switch back to flushbottom and reset the flag.
        idx = preamble.index(r"\newcommand*{\doxtr@restoreflushbottom}{%")
        block = preamble[idx:idx + 200]
        assert r"\ifdoxtr@chapterragged" in block
        assert r"\flushbottom" in block
        assert r"\doxtr@chapterraggedfalse" in block

    def test_chapter_enters_raggedbottom(self):
        r"""\chapter must be patched to run the redefinable enter seam."""
        preamble = _read_preamble()
        assert r"\xpretocmd{\chapter}{\doxtr@chapterragged@enter}{}{}" in preamble

    def test_enter_seam_defined(self):
        r"""The \doxtr@chapterragged@enter seam must be a redefinable macro."""
        preamble = _read_preamble()
        assert (
            r"\newcommand*{\doxtr@chapterragged@enter}{\raggedbottom\doxtr@chapterraggedtrue}"
            in preamble
        )

    def test_restore_trigger_set_defined(self):
        r"""The documented restore-trigger set macro must be defined."""
        preamble = _read_preamble()
        assert (
            r"\newcommand*{\doxtr@raggedbottom@restorecmds}{\section,\part}" in preamble
        )

    def test_restore_hooks_attached_by_iteration(self):
        r"""The restore hooks must be wired by iterating the trigger set via \docsvlist."""
        preamble = _read_preamble()
        assert r"\renewcommand*{\do}[1]{\xpretocmd{#1}{\doxtr@restoreflushbottom}{}{}}" in preamble
        assert r"\expandafter\docsvlist\expandafter{\doxtr@raggedbottom@restorecmds}" in preamble

    def test_block_wrapped_in_makeatletter(self):
        r"""The @-catcode commands must be wrapped in \makeatletter/\makeatother."""
        preamble = _read_preamble()
        idx_newif = preamble.index(r"\newif\ifdoxtr@chapterragged")
        before = preamble[:idx_newif]
        # The nearest preceding \makeatletter must not be closed before \newif.
        last_makeatletter = before.rindex(r"\makeatletter")
        between = preamble[last_makeatletter:idx_newif]
        assert r"\makeatother" not in between, (
            r"No \makeatother should appear between \makeatletter and \newif"
        )
        # A closing \makeatother must follow the block.
        after = preamble[idx_newif:]
        assert r"\makeatother" in after

    def test_comment_documents_disable(self):
        """The block must document how to disable the guard."""
        preamble = _read_preamble()
        assert "doxtr_chapter_raggedbottom_guard = False" in preamble

    def test_block_gated_by_endif(self):
        """The guard block's OWN endif must close it before the next Jinja block."""
        preamble = _read_preamble()
        idx_guard = preamble.index("<% if doxtr_chapter_raggedbottom_guard %>")
        # Bound the search: from this block's opening to the next Jinja block
        # opener, so we assert THIS block's endif closes it (not a later,
        # unrelated endif elsewhere in the preamble).
        next_if = preamble.find("<% if ", idx_guard + 1)
        window = preamble[idx_guard: next_if if next_if != -1 else len(preamble)]
        assert "<% endif %>" in window


class TestChapterRaggedBottomConfigRegistration:
    """Verify the new config value is registered and threaded in __init__.py."""

    def test_config_value_registered(self):
        """doxtr_chapter_raggedbottom_guard must be registered as a config value."""
        source = _read_init()
        assert "app.add_config_value('doxtr_chapter_raggedbottom_guard', True, 'env')" in source

    def test_template_var_populated(self):
        """The template variable must be set from the config value."""
        source = _read_init()
        assert "template_vars['doxtr_chapter_raggedbottom_guard']" in source
        assert (
            "getattr(config, 'doxtr_chapter_raggedbottom_guard', True)" in source
        )

    def test_module_imports(self):
        """Importing the package must succeed (catches import-time breakage).

        The other assertions in this file grep raw source text, which would
        pass even if __init__.py failed to import. This smoke check ensures a
        module-level error is caught by THIS file too.
        """
        import doxtr_pdf_theme_core  # noqa: F401

        assert doxtr_pdf_theme_core.__version__ == "1.1.11"


class TestChapterRaggedBottomGuardRendered:
    """Render the guard fragment through the project's Jinja2 env to prove the
    ``<% if %>``/``<% endif %>`` gate actually includes/excludes the block."""

    def _render(self, enabled: bool) -> str:
        fragment = _extract_guard_fragment(_read_preamble())
        template = _jinja_env().from_string(fragment)
        return template.render(doxtr_chapter_raggedbottom_guard=enabled)

    def test_enabled_emits_block(self):
        r"""With the guard True, the \newif switch must be rendered."""
        rendered = self._render(True)
        assert r"\newif\ifdoxtr@chapterragged" in rendered
        assert r"\doxtr@chapterragged@enter" in rendered

    def test_disabled_omits_block(self):
        r"""With the guard False, the block (and \newif) must be excluded."""
        rendered = self._render(False)
        assert r"\newif\ifdoxtr@chapterragged" not in rendered
        assert r"\doxtr@chapterragged@enter" not in rendered
        assert r"\xpretocmd{\chapter}" not in rendered
