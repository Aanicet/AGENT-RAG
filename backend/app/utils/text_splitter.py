import re

_SEPARATORS = ["\n\n", "\n", ". ", " "]


def _split_on_separator(text: str, separator: str) -> list[str]:
    if separator == "":
        return list(text)
    return text.split(separator)


def _recursive_split(text: str, chunk_size: int, separators: list[str]) -> list[str]:
    if len(text) <= chunk_size:
        return [text] if text.strip() else []

    if not separators:
        # Hard cut as a last resort.
        return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

    separator, *remaining_separators = separators
    parts = _split_on_separator(text, separator)

    chunks: list[str] = []
    buffer = ""
    for part in parts:
        candidate = f"{buffer}{separator}{part}" if buffer else part
        if len(candidate) <= chunk_size:
            buffer = candidate
        else:
            if buffer:
                chunks.append(buffer)
            if len(part) > chunk_size:
                chunks.extend(_recursive_split(part, chunk_size, remaining_separators))
                buffer = ""
            else:
                buffer = part
    if buffer:
        chunks.append(buffer)

    return chunks


def split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Split text into overlapping chunks, preferring paragraph/sentence boundaries."""
    text = re.sub(r"\r\n?", "\n", text).strip()
    if not text:
        return []

    raw_chunks = _recursive_split(text, chunk_size, list(_SEPARATORS))

    if chunk_overlap <= 0 or len(raw_chunks) <= 1:
        return [c.strip() for c in raw_chunks if c.strip()]

    overlapped: list[str] = []
    for i, chunk in enumerate(raw_chunks):
        if i == 0:
            overlapped.append(chunk)
            continue
        previous_tail = raw_chunks[i - 1][-chunk_overlap:]
        overlapped.append(f"{previous_tail}{chunk}")

    return [c.strip() for c in overlapped if c.strip()]
