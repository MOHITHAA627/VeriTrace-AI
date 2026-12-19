import hashlib
import re
import unicodedata

from .models import Chunk


def windows(refs, size=450, overlap=60):
    if not 0 <= overlap < size:
        raise ValueError("Expected 0 <= overlap < size")
    words = []
    ends = {}
    for i, ref in enumerate(refs):
        for match in re.finditer(r"\S+", ref.excerpt):
            words.append((i, match.start(), match.end()))
            if match.group().endswith((".", "?", "!")):
                ends[len(words)] = 1
        paragraph = i+1 == len(refs) or refs[i+1].location["line"] > ref.location["line"] + 1
        ends[len(words)] = 3 if paragraph else 2
    start = 0
    while start < len(words):
        end = min(len(words), start + size)
        if end < len(words):
            minimum = start + max(overlap+1, int(size * 0.8))
            end = max(range(minimum, end+1), key=lambda pos: (ends.get(pos, 0), pos))
        group = []
        pos = start
        while pos < end:
            index, left, _ = words[pos]
            ref = refs[index]
            if not pos or words[pos-1][0] != index:
                left = 0
            while pos < end and words[pos][0] == index:
                pos += 1
            right = words[pos-1][2] if pos < len(words) and words[pos][0] == index else len(ref.excerpt)
            if left or right < len(ref.excerpt):
                ref = ref.model_copy(update=dict(excerpt=ref.excerpt[left:right], start_char=left, end_char=right))
            group.append(ref)
        yield group
        if end == len(words):
            break
        start = end - overlap


def searchable(ref):
    if ref.columns:
        return " ".join(f"{k}: {v}" for k, v in ref.columns.items())
    if "json_path" in ref.location:
        return f"{ref.location['json_path']}: {ref.excerpt}"
    return ref.excerpt


def chunkify(source, filename, digest, groups, size=450, overlap=60):
    narrative = filename.lower().endswith((".pdf", ".txt"))
    records = (part for group in groups for part in windows(group, size, overlap)) if narrative else groups
    for index, refs in enumerate(records):
        raw = " ".join(map(searchable, refs))
        normalized = " ".join(unicodedata.normalize("NFC", raw).split())
        key = f"{source.case_id}/{source.document_id}/{digest}/{index}/{size}/{overlap}"
        yield Chunk(chunk_id=hashlib.sha256(key.encode()).hexdigest(), chunk_index=index,
                    case_id=source.case_id, document_id=source.document_id,
                    original_filename=filename, document_type=source.document_type,
                    sha256=digest, references=refs, normalized_text=normalized)

