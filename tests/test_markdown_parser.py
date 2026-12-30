from __future__ import annotations

from app.core.markdown import replace_images_with_placeholders
from scripts.parser import split_h2_sections, split_markdown_text


def test_split_h2_sections_ignores_code_fence_and_cleans_title() -> None:
    """H2 内代码围栏中的 ## 不算章节，标题锚点会被清理。"""
    text = (
        "导语\n\n"
        "## 两类知识库 {#choose}\n\n"
        "内容一\n\n"
        "```bash\n"
        "## 这行不是章节\n"
        "```\n\n"
        "## 第二节\n\n"
        "内容二\n"
    )
    preamble, sections = split_h2_sections(text)
    assert preamble == "导语"
    assert [item.title for item in sections] == ["两类知识库", "第二节"]
    assert "## 这行不是章节" in sections[0].raw
    assert sections[1].raw.startswith("## 第二节")


def test_replace_images_skips_code_and_inline_code() -> None:
    text = (
        '正文 ![示意图](../images/demo.png "图 1")\n\n'
        "`![行内](../images/inline.png)`\n\n"
        "```markdown\n"
        "![代码](../images/code.png)\n"
        "```\n"
    )
    processed, references = replace_images_with_placeholders(text)
    assert "[图片：示意图]" in processed
    assert "`![行内](../images/inline.png)`" in processed
    assert "![代码](../images/code.png)" in processed
    assert [item.raw_path for item in references] == ["../images/demo.png"]
    assert references[0].caption == "图 1"


def test_split_markdown_text_uses_langchain_splitter() -> None:
    code = "```python\n" + "\n".join(f"print({index})" for index in range(20)) + "\n```"
    text = f"## 配置\n\n{code}\n\n## 说明\n\n" + "很长的中文内容。" * 100
    chunks = split_markdown_text(text, max_chars=200, overlap_chars=20)
    assert len(chunks) > 1
    assert all(len(chunk) <= 200 for chunk in chunks)
    assert all(chunk and chunk == chunk.strip() for chunk in chunks)

    merged_chunks = split_markdown_text(text, max_chars=200, overlap_chars=20, min_chars=120)
    assert len(merged_chunks) < len(chunks)
    assert merged_chunks[0].startswith("## 配置")
    assert all(len(chunk) <= 200 for chunk in merged_chunks)
