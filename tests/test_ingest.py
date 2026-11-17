import re

import pytest

from text_based.rag.ingest import LORE_PATH, MAX_CHARS, chunk_text


def test_one_chunk_per_section_for_world_md():
    text = LORE_PATH.read_text(encoding="utf-8")
    title_row_num = len(re.findall(r"(?m)^## ", text))
    chunks = chunk_text(text, MAX_CHARS)
    assert len(chunks) == title_row_num
    for i in chunks:
        assert i[0:3] == "## "
        body = i.split("\n", 1)[1]
        assert body.strip()
        assert len(i) <= MAX_CHARS


def test_long_section_is_split_and_keeps_title():
    text = "## title A" + "\n" + "ovo" * 200
    chunks = chunk_text(text, 300)
    assert len(chunks) > 1
    for c in chunks:
        assert c.startswith("## ")
        assert len(c) <= 300
    body = ""
    for c in chunks:
        body += c.split("\n", 1)[1]
    assert body == "ovo" * 200


def test_multiple_paragraphs_in_a_section_keep_blank_line():
    text = "## 标题B\n\n第一段内容。\n\n第二段内容。"
    chunks = chunk_text(text, MAX_CHARS)
    assert len(chunks) == 1
    assert "第一段内容。\n\n第二段内容。" in chunks[0]


def test_title_only_preamble_is_dropped():
    text = "# 文档标题\n\n## A\n\n正文A"
    chunks = chunk_text(text, MAX_CHARS)
    assert len(chunks) == 1
    assert "文档标题" not in chunks[0]


def test_text_without_section_headings_raises():
    with pytest.raises(ValueError):
        chunk_text("只有一段普通文字", 300)
