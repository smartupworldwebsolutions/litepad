import os

import pytest

from linter import MAX_LINT_LINES, check_errors, lint_markup
from neural_engine import NeuralCodeBrain


@pytest.fixture()
def brain(tmp_path):
    return NeuralCodeBrain(brain_path=str(tmp_path / "brain.json"))


def lines_of(errors):
    return sorted({ln for ln, _ in errors})


PAGE_BROKEN = """<?php
get_header();
?>
<div id="primary">
<?php while ( have_posts() ) : the_post(); ?>
<main id="main" class="site-maid"
<article id="post-<?php the_ID(); ?>" <?php post_class(); ?>>
<h1><?php the_title(); ?></h1>
</article>
</main>
<?php endwhile; ?>
</div>
<?php get_footer(); ?>
"""


def test_missing_gt_reported_on_opening_line(brain):
    errs = check_errors(PAGE_BROKEN, "php", neural_brain=brain, file_path="page.php", editor_key=1)
    assert any(ln == 6 and "<main>" in msg and "missing its closing '>'" in msg for ln, msg in errs)
    # no cascade of mismatched-closing-tag noise
    assert not any("Mismatched closing tag" in msg for _, msg in errs)


def test_missing_gt_before_php_block():
    text = '<div>\n<main id="x"\n<?php get_header(); ?>\n<p>hi</p>\n</main>\n</div>\n'
    errs = lint_markup(text)
    assert any(ln == 2 and "<main>" in msg and "missing its closing '>'" in msg for ln, msg in errs)


def test_missing_gt_at_end_of_file():
    errs = lint_markup('<div>\n<span class="a"')
    assert any(ln == 2 and "<span>" in msg and "end of file" in msg for ln, msg in errs)


def test_mismatch_reports_opening_line_too():
    # </div> closes the outer div while <span> is still open
    text = "<div>\n<span>\ntext\n</div>\n"
    errs = lint_markup(text)
    assert any(ln == 4 and "Mismatched closing tag </div>, expected </span>" in msg for ln, msg in errs)
    assert any(ln == 2 and "Unclosed tag <span>" in msg for ln, msg in errs)


def test_stray_closing_tag_marks_innermost_open_tag():
    text = "<section>\n<div></div>\n</p>\n</section>\n"
    errs = lint_markup(text)
    assert any(ln == 3 and "Mismatched closing tag </p>" in msg for ln, msg in errs)
    assert any(ln == 1 and "<section>" in msg for ln, msg in errs)


def test_plain_unclosed_tag_still_reported_on_its_line():
    errs = lint_markup("<ul>\n<li>one</li>\n")
    assert (1, "Unclosed tag <ul>") in errs


VALID_TEMPLATES = [
    "<!DOCTYPE html>\n<html>\n<head><meta charset=\"utf-8\"><link rel=\"x\" href=\"y\"></head>\n<body><br><img src=\"a.png\"></body>\n</html>\n",
    '<div class="<?php echo $c; ?>" <?php post_class(); ?>>\n<?php if ($a): ?><p>x</p><?php endif; ?>\n</div>\n',
    '<select>\n<option <?php selected($a, 1); ?> value="1">One</option>\n<option\n<?php selected($a, 2); ?>\nvalue="2">Two</option>\n</select>\n',
    '<a href="x?a=1&b=2" title="a > b">link</a>\n',
    "<script>\nif (a<b && c>d) { x = '<div'; }\n</script>\n<style>\na > b { color: red; }\n</style>\n<p>ok</p>\n",
    "<!-- <div unclosed in a comment -->\n<p>fine</p>\n",
    "<div />\n<input disabled>\n<p>a < b and c <3</p>\n",
]


@pytest.mark.parametrize("text", VALID_TEMPLATES)
def test_valid_markup_has_no_tag_errors(text):
    assert lint_markup(text) == []


def test_line_numbers_preserved_with_multiline_php():
    text = "<div>\n<?php\n$a = 1;\n$b = 2;\n?>\n<main\n<p>x</p>\n</main>\n</div>\n"
    errs = lint_markup(text)
    assert any(ln == 6 and "<main>" in msg for ln, msg in errs)


def test_large_file_guard_returns_nothing(brain):
    text = "<div\n" * (MAX_LINT_LINES + 5)
    assert check_errors(text, "php", neural_brain=brain, file_path="big.php", editor_key=7) == []
    assert brain.get_editor_state(7)["cached_errors"] == []


def test_empty_text_clears_cached_errors(brain):
    key = 11
    assert check_errors(PAGE_BROKEN, "php", neural_brain=brain, file_path="p.php", editor_key=key)
    assert brain.get_editor_state(key)["cached_errors"]
    assert check_errors("   \n", "php", neural_brain=brain, file_path="p.php", editor_key=key) == []
    assert brain.get_editor_state(key)["cached_errors"] == []


def test_per_editor_state_is_separate(brain):
    check_errors(PAGE_BROKEN, "php", neural_brain=brain, file_path="a.php", editor_key=1)
    check_errors("<p>ok</p>\n", "php", neural_brain=brain, file_path="b.php", editor_key=2)
    assert brain.get_editor_state(1)["cached_errors"]
    assert brain.get_editor_state(2)["cached_errors"] == []
    brain.reset_editor_state(1)
    assert brain.get_editor_state(1)["cached_errors"] == []


def test_php_file_with_only_article_tags_gets_html_checks(brain):
    text = "<?php get_header(); ?>\n<article class=\"a\"\n<p>x</p>\n</article>\n"
    pk = brain.detect_active_error_packages(text, "php", file_path="x.php")
    assert "html" in pk
    errs = check_errors(text, "php", neural_brain=brain, file_path="x.php", editor_key=3)
    assert any(ln == 2 and "<article>" in msg for ln, msg in errs)


def test_other_languages_unaffected(brain):
    assert check_errors("def f(:\n  pass\n", "python", neural_brain=brain, file_path="a.py", editor_key=4)
    assert check_errors('{"a": 1,}', "json", neural_brain=brain, file_path="a.json", editor_key=5)
    assert check_errors("a { color: red; }\n", "css", neural_brain=brain, file_path="a.css", editor_key=6) == []
    assert check_errors("function f() { return (1; }\n", "javascript", neural_brain=brain, file_path="a.js", editor_key=8)


def test_php_template_fragment_has_no_unmatched_div_errors():
    src = "</div><!-- .col-full -->\n</div><!-- #content -->\n<?php do_action('x'); ?>\n<footer id=\"c\">\n</footer>\n</div>\n"
    from linter import check_errors
    errs = check_errors(src, "php", file_path="footer.php")
    assert not any("Unexpected closing" in m or "Unclosed" in m for _, m in errs)
