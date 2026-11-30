import tag_match as tm


def _s(data, ranges):
    return [data[a:b].decode() for a, b in ranges]


def test_pair_div_nested():
    d = b"<div><p>x</p></div>"
    a, b = tm.find_tag_pair(d, 2)
    assert _s(d, [a, b]) == ["div", "div"] and b[0] == 15
    a, b = tm.find_tag_pair(d, 7)
    assert _s(d, [a, b]) == ["p", "p"]


def test_click_on_closing_finds_opening():
    d = b"<footer id='x'>\n<?php if ($a < 3) { ?>\n</footer>"
    pos = d.index(b"</footer") + 3
    a, b = tm.find_tag_pair(d, pos)
    assert b[0] == 1 and _s(d, [a, b]) == ["footer", "footer"]


def test_php_and_comment_ignored():
    d = b"<div><!-- </div> --><?php echo '</div>'; ?></div>"
    a, b = tm.find_tag_pair(d, 2)
    assert b[0] == d.rindex(b"</div>") + 2


def test_script_body_ignored():
    d = b"<div><script>if (a<b) { x('</div>') }</script></div>"
    a, b = tm.find_tag_pair(d, 2)
    assert b[0] == d.rindex(b"</div>") + 2


def test_void_has_no_pair():
    assert tm.find_tag_pair(b"<br><div></div>", 2) is None


def test_unclosed_before():
    assert tm.unclosed_before(b"<div><p>text</p><span>", 22) == "span"
    assert tm.unclosed_before(b"<div><p>text</p>", 16) == "div"
    assert tm.unclosed_before(b"<br><img src=x>", 15) is None
    assert tm.unclosed_before(b"<ul><li>a</li><?php </li> ?>", 28) == "ul"
