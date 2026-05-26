import re
import time
from deep_translator import GoogleTranslator
from loguru import logger

_HEADING_RE = re.compile(r'^(#{1,6}\s+)')
_LIST_RE = re.compile(r'^([-*+]\s+|\d+\.\s+|>\s+)')
_IMAGE_RE = re.compile(r'^!\[.*?\]\(.*?\)$')
_INLINE_MATH_RE = re.compile(r'\$[^$\n]+\$')
_INLINE_CODE_RE = re.compile(r'`[^`\n]+`')


def _split_markdown_blocks(text: str) -> list[dict]:
    """Split markdown into translatable and skip blocks.

    Returns list of {"text": str, "skip": bool}.
    """
    blocks = []
    lines = text.split("\n")
    in_code_fence = False
    i = 0

    while i < len(lines):
        line = lines[i]

        # Empty line — preserve as separator (not skip, just a passthrough)
        if not line.strip():
            blocks.append({"text": "", "skip": False})
            i += 1
            continue

        # Code fence toggle
        if line.strip().startswith("```"):
            in_code_fence = not in_code_fence
            fence_lines = [line]
            i += 1
            while i < len(lines) and not (in_code_fence and lines[i].strip().startswith("```")):
                fence_lines.append(lines[i])
                i += 1
            if i < len(lines):
                fence_lines.append(lines[i])
                i += 1
            in_code_fence = False
            blocks.append({"text": "\n".join(fence_lines), "skip": True})
            continue

        # Display math fence $$
        if line.strip() == "$$":
            math_lines = [line]
            i += 1
            while i < len(lines) and lines[i].strip() != "$$":
                math_lines.append(lines[i])
                i += 1
            if i < len(lines):
                math_lines.append(lines[i])
                i += 1
            blocks.append({"text": "\n".join(math_lines), "skip": True})
            continue

        # Image-only line
        if _IMAGE_RE.match(line.strip()):
            blocks.append({"text": line, "skip": True})
            i += 1
            continue

        # Normal translatable line
        blocks.append({"text": line, "skip": False})
        i += 1

    return blocks


def _translate_text_block(translator: GoogleTranslator, text: str) -> str:
    """Translate a single non-empty line, preserving markdown prefix."""
    if not text.strip():
        return text

    # Extract leading markdown prefix
    prefix = ""
    content = text
    for pattern in [_HEADING_RE, _LIST_RE]:
        m = pattern.match(text)
        if m:
            prefix = m.group(1)
            content = text[len(prefix):]
            break

    if not content.strip():
        return text

    # Replace inline math and code with placeholders before translating
    placeholders: dict[str, str] = {}
    ph_counter = [0]

    def _stash(m: re.Match) -> str:
        key = f"XPHX{ph_counter[0]}X"
        placeholders[key] = m.group(0)
        ph_counter[0] += 1
        return key

    protected = _INLINE_MATH_RE.sub(_stash, content)
    protected = _INLINE_CODE_RE.sub(_stash, protected)

    if len(protected) > 4500:
        translated = _translate_chunked(translator, protected)
    else:
        try:
            translated = translator.translate(protected) or protected
        except Exception as e:
            logger.warning(f"Translation error, keeping original: {e}")
            translated = protected

    for key, value in placeholders.items():
        translated = translated.replace(key, value)

    return prefix + translated


def _translate_chunked(translator: GoogleTranslator, text: str) -> str:
    """Translate text longer than 4500 chars by splitting on sentence boundaries."""
    parts = re.split(r'(?<=[.!?])\s+', text)
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for part in parts:
        if current_len + len(part) > 4000 and current:
            chunks.append(" ".join(current))
            current = [part]
            current_len = len(part)
        else:
            current.append(part)
            current_len += len(part)
    if current:
        chunks.append(" ".join(current))

    result_parts = []
    for chunk in chunks:
        try:
            result_parts.append(translator.translate(chunk) or chunk)
            time.sleep(0.3)
        except Exception as e:
            logger.warning(f"Chunk translation failed: {e}")
            result_parts.append(chunk)
    return " ".join(result_parts)


def translate_markdown(
    text: str,
    source: str = "en",
    target: str = "zh-CN",
    delay: float = 0.1,
) -> str:
    """Translate a full markdown document from source to target language.

    Preserves code fences, display math, image lines, and inline math/code.
    """
    translator = GoogleTranslator(source=source, target=target)
    blocks = _split_markdown_blocks(text)
    output: list[str] = []

    for block in blocks:
        if block["skip"]:
            output.append(block["text"])
        else:
            translated = _translate_text_block(translator, block["text"])
            output.append(translated)
            if delay > 0:
                time.sleep(delay)

    return "\n".join(output)
