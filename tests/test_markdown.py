import unittest

from build import render_markdown


class TestMarkdownSeam(unittest.TestCase):
    def test_renders_headings_paragraphs_lists_and_inline_markup(self) -> None:
        md = """
## 架构原则

第一段包含 **加粗** 与 `umask 027` 代码。

- 无序项一
- 无序项二
1. 有序项一
2. 有序项二
"""
        expected = "\n".join(
            [
                "<h2>架构原则</h2>",
                "<p>第一段包含 <strong>加粗</strong> 与 <code>umask 027</code> 代码。</p>",
                "<ul>",
                "<li>无序项一</li>",
                "<li>无序项二</li>",
                "</ul>",
                "<ol>",
                "<li>有序项一</li>",
                "<li>有序项二</li>",
                "</ol>",
            ]
        )
        self.assertEqual(render_markdown(md), expected)

    def test_escapes_html_and_preserves_literal_asterisks_inside_inline_code(self) -> None:
        md = "安全测试：<script>alert(1)</script> & `**literal**` 与 **真实加粗**"
        self.assertEqual(
            render_markdown(md),
            "<p>安全测试：&lt;script&gt;alert(1)&lt;/script&gt; &amp; <code>**literal**</code> 与 <strong>真实加粗</strong></p>",
        )


if __name__ == "__main__":
    unittest.main()
