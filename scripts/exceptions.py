"""RAG 入库与解析自定义异常。"""


class ImageValidationError(ValueError):
    """图片引用路径非法、文件缺失或与 manifest 不一致。"""


class DocumentLoadError(ValueError):
    """Markdown 文件或 YAML frontmatter 不符合入库约定。"""
