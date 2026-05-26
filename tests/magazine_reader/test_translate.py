from unittest.mock import patch, MagicMock
import pytest
from magazine_reader.translate import translate_markdown, _split_markdown_blocks, _translate_text_block


class TestSplitMarkdownBlocks:
    def test_heading_is_own_block(self):
        md = "# Hello World\n\nA paragraph."
        blocks = _split_markdown_blocks(md)
        assert any(b["text"] == "# Hello World" for b in blocks)

    def test_code_block_marked_skip(self):
        md = "Text\n\n```python\nprint('hi')\n```\n\nMore text"
        blocks = _split_markdown_blocks(md)
        code_blocks = [b for b in blocks if b["skip"]]
        assert len(code_blocks) == 1
        assert "print('hi')" in code_blocks[0]["text"]

    def test_image_line_marked_skip(self):
        md = "![caption](images/fig1.jpg)"
        blocks = _split_markdown_blocks(md)
        assert blocks[0]["skip"] is True

    def test_math_block_marked_skip(self):
        md = "$$\nE = mc^2\n$$"
        blocks = _split_markdown_blocks(md)
        assert all(b["skip"] for b in blocks if b["text"].strip())

    def test_empty_line_preserved(self):
        md = "Para one\n\nPara two"
        blocks = _split_markdown_blocks(md)
        texts = [b["text"] for b in blocks]
        assert "" in texts


class TestTranslateTextBlock:
    def test_translates_plain_text(self):
        mock_translator = MagicMock()
        mock_translator.translate.return_value = "你好世界"
        result = _translate_text_block(mock_translator, "Hello world")
        assert result == "你好世界"
        mock_translator.translate.assert_called_once_with("Hello world")

    def test_preserves_heading_prefix(self):
        mock_translator = MagicMock()
        mock_translator.translate.return_value = "简介"
        result = _translate_text_block(mock_translator, "# Introduction")
        assert result == "# 简介"

    def test_preserves_list_marker(self):
        mock_translator = MagicMock()
        mock_translator.translate.return_value = "第一项"
        result = _translate_text_block(mock_translator, "- First item")
        assert result == "- 第一项"

    def test_empty_string_returns_empty(self):
        mock_translator = MagicMock()
        result = _translate_text_block(mock_translator, "")
        mock_translator.translate.assert_not_called()
        assert result == ""


class TestTranslateMarkdown:
    def test_skips_code_blocks(self):
        md = "Text\n\n```\ncode here\n```"
        with patch("magazine_reader.translate.GoogleTranslator") as MockGT:
            instance = MockGT.return_value
            instance.translate.return_value = "翻译文本"
            result = translate_markdown(md)
        # code block content must be unchanged
        assert "code here" in result

    def test_skips_images(self):
        md = "![fig](images/fig.jpg)"
        with patch("magazine_reader.translate.GoogleTranslator") as MockGT:
            instance = MockGT.return_value
            instance.translate.return_value = "translated"
            result = translate_markdown(md)
        assert "images/fig.jpg" in result

    def test_translates_paragraph(self):
        md = "This is a paragraph."
        with patch("magazine_reader.translate.GoogleTranslator") as MockGT:
            instance = MockGT.return_value
            instance.translate.return_value = "这是一个段落。"
            result = translate_markdown(md)
        assert "这是一个段落。" in result
