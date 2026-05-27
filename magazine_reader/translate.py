import re
import time
import uuid
import signal
from deep_translator import GoogleTranslator
from loguru import logger

_TRANSLATE_TIMEOUT = 15  # seconds per request


def _translate_with_timeout(translator, text):
    """Call translator.translate with a hard timeout via threading."""
    import threading
    result = [None]
    error = [None]

    def _run():
        try:
            result[0] = translator.translate(text)
        except Exception as e:
            error[0] = e

    t = threading.Thread(target=_run, daemon=True)
    t.start()
    t.join(timeout=_TRANSLATE_TIMEOUT)
    if t.is_alive():
        raise TimeoutError(f"Google Translate timed out after {_TRANSLATE_TIMEOUT}s")
    if error[0]:
        raise error[0]
    return result[0]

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
            fence_lines = [line]
            i += 1
            # Collect until closing fence or end of document
            while i < len(lines) and not lines[i].strip().startswith("```"):
                fence_lines.append(lines[i])
                i += 1
            if i < len(lines):
                fence_lines.append(lines[i])  # closing fence line
                i += 1
            blocks.append({"text": "\n".join(fence_lines), "skip": True})
            continue

        # Display math fence $$
        if line.strip().startswith("$$"):
            math_content = line.strip()[2:].strip()
            math_lines = [line]
            i += 1
            # If $$ was on its own line, collect until next $$
            if not math_content:
                while i < len(lines) and not lines[i].strip().startswith("$$"):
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


def _translate_text_block(translate_fn, text: str) -> str:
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

    def _stash(m: re.Match) -> str:
        key = f"\x00PH{uuid.uuid4().hex}\x00"
        placeholders[key] = m.group(0)
        return key

    protected = _INLINE_MATH_RE.sub(_stash, content)
    protected = _INLINE_CODE_RE.sub(_stash, protected)

    if len(protected) > 4500 and not placeholders:
        translated = _translate_chunked(translate_fn, protected)
    else:
        try:
            translated = translate_fn(protected) or protected
        except Exception as e:
            logger.warning(f"Translation error (keeping original): {e}")
            translated = protected

    for key, value in placeholders.items():
        translated = translated.replace(key, value)

    return prefix + translated


def _translate_chunked(translate_fn, text: str) -> str:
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
            result_parts.append(translate_fn(chunk) or chunk)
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
    on_progress=None,
    provider=None,
) -> str:
    """Translate a full markdown document from source to target language.

    Preserves code fences, display math, image lines, and inline math/code.
    on_progress(pct, done, total) is called whenever completion crosses a new 1% boundary.
    provider: optional ProviderChain or provider with .translate(text, source, target); None = GoogleTranslator default.
    """
    if provider is None:
        _gt = GoogleTranslator(source=source, target=target)
        def _do_translate(t):
            return _translate_with_timeout(_gt, t)
    else:
        def _do_translate(t):
            return provider.translate(t, source=source, target=target)

    blocks = _split_markdown_blocks(text)
    output: list[str] = []

    translatable = [b for b in blocks if not b["skip"] and b["text"].strip()]
    total = len(translatable)
    done = 0
    last_pct = -1

    for block in blocks:
        if block["skip"]:
            output.append(block["text"])
        else:
            translated = _translate_text_block(_do_translate, block["text"])
            output.append(translated)
            if block["text"].strip():
                done += 1
                if on_progress and total > 0:
                    pct = int(done / total * 100)
                    if pct > last_pct:
                        on_progress(pct, done, total)
                        last_pct = pct
            if delay > 0 and block["text"].strip():
                time.sleep(delay)

    return "\n".join(output)
