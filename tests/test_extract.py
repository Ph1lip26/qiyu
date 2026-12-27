import unittest

from extract import article


class ArticleTests(unittest.TestCase):
    def test_basic_paragraphs_entities_and_inline_spacing(self):
        html = """<html><head><title>  A &amp; B  </title>
        <style>p { color: red; }</style><script>alert("x")</script></head>
        <body><h1>Heading</h1><p>Hello <b>world</b> &amp; <i>friends</i>.</p>
        <p>Second&nbsp;para&mdash;ok.</p>tail<br>line</body></html>"""
        self.assertEqual(
            article(html),
            ("A & B", "Heading\nHello world & friends.\nSecond para—ok.\ntail\nline"),
        )

    def test_ignores_navigation_forms_hidden_elements_and_comments(self):
        html = """<body>
        <nav>Menu <a href="#">Home</a></nav>
        <form><label>Name</label><input value="x"><textarea>typed</textarea></form>
        <div hidden>secret</div>
        <p aria-hidden="true">aria secret</p>
        <p style="color: red; display: none !important">css secret</p>
        <p style="visibility : hidden">visibility secret</p>
        <div hidden><p>nested <b>secret</b></p></div>
        <!-- <p>comment secret</p> -->
        <p>Visible <span>text</span></p>
        </body>"""
        self.assertEqual(article(html), ("", "Visible text"))

    def test_title_falls_back_to_first_visible_h1(self):
        html = """<body><h1>Fallback <em>Title</em></h1><p>Body text</p>
        <h1>Second heading</h1></body>"""
        self.assertEqual(
            article(html),
            ("Fallback Title", "Fallback Title\nBody text\nSecond heading"),
        )

    def test_title_tag_takes_precedence_over_h1(self):
        html = """<head><title>Primary &amp; Title</title><style>x</style></head>
        <body><h1>Heading</h1><p>Body</p></body>"""
        self.assertEqual(article(html), ("Primary & Title", "Heading\nBody"))

    def test_lengths_are_capped_at_200_and_8000(self):
        title = "T" * 250
        body = "B" * 9000
        t, text = article(f"<title>{title}</title><body><p>{body}</p></body>")
        self.assertEqual(t, "T" * 200)
        self.assertEqual(text, "B" * 8000)
        self.assertEqual(len(t), 200)
        self.assertEqual(len(text), 8000)

    def test_empty_and_non_content_documents(self):
        self.assertEqual(article(""), ("", ""))
        self.assertEqual(
            article("<!-- only --><script>var x = 1;</script><nav>Menu</nav>"),
            ("", ""),
        )
        self.assertEqual(article("<title>Only Title</title>"), ("Only Title", ""))

    def test_block_elements_form_lines_and_whitespace_is_collapsed(self):
        html = """<body><div>one<span> two</span></div>
        <ul><li>three</li><li>four</li></ul>
        <pre>five
           six</pre><p>  seven\t eight  </p></body>"""
        self.assertEqual(article(html), ("", "one two\nthree\nfour\nfive six\nseven eight"))

    def test_numeric_and_named_entity_decoding(self):
        html = """<title>&lt;T&gt; &#20013;&#x6587;</title>
        <body><p>&lt;x&gt; &#20013;&#x6587; &quot;q&quot; &apos;a&apos; &copy;</p></body>"""
        self.assertEqual(article(html), ("<T> 中文", '<x> 中文 "q" \'a\' ©'))


if __name__ == "__main__":
    unittest.main()