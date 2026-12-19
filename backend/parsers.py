import csv
import io
import json
import re
from threading import Lock

import pymupdf

from .models import Reference

PDF_LOCK = Lock()
MIME = {".pdf": "application/pdf", ".txt": "text/plain",
        ".csv": "text/csv", ".json": "application/json"}


def decode(data):
    codec = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    text = data.decode(codec)
    if "\x00" in text:
        raise ValueError("Unexpected NUL in text; check encoding")
    return text


def lines(text, **location):
    return [Reference(location={**location, "line": i}, excerpt=line)
            for i, line in enumerate(text.splitlines(), 1) if line.strip()]


def pdf(data):
    with PDF_LOCK:
        try:
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                if not doc.is_pdf or doc.needs_pass:
                    raise ValueError("Invalid or password-protected PDF")
                groups = []
                for page in doc:
                    refs = lines(page.get_text(), page=page.number + 1)
                    if not refs:
                        raise ValueError(f"PDF page {page.number + 1} has no text; OCR may be required")
                    groups.append(refs)
                return groups
        except RuntimeError as exc:
            raise ValueError(f"Unreadable PDF: {exc}") from exc


def csv_records(text):
    physical = io.StringIO(text, newline="").readlines()
    reader = csv.reader(physical, strict=True)
    header = next(reader, [])
    if not header or not all(header) or len(set(header)) != len(header):
        raise ValueError("Missing or duplicate CSV column names")
    seen = set()
    start = reader.line_num
    for n, values in enumerate(reader, 1):
        raw = "".join(physical[start:reader.line_num]).rstrip("\r\n")
        start = reader.line_num
        if not values:
            continue
        if len(values) != len(header):
            raise ValueError(f"Invalid CSV width at line {start}")
        fields = dict(zip(header, values))
        key = fields.get("row_id", str(n))
        if not key.strip() or key in seen:
            raise ValueError(f"Missing or repeated CSV row ID at line {start}")
        seen.add(key)
        yield [Reference(location={"row_id": key}, excerpt=raw, columns=fields)]


def child(path, key):
    if re.fullmatch(r"[A-Za-z_]\w*", key):
        return path + "." + key
    return f"{path}[{json.dumps(key)}]"


def fields(value, path):
    if isinstance(value, dict) and value:
        for key, item in value.items():
            yield from fields(item, child(path, key))
    elif isinstance(value, list) and value:
        for i, item in enumerate(value):
            yield from fields(item, f"{path}[{i}]")
    else:
        raw = value if isinstance(value, str) else json.dumps(value)
        yield Reference(location={"json_path": path}, excerpt=raw)


def unique_object(items):
    obj = dict(items)
    if {"expected_answer", "question_id", "expected_contradiction_ids", "pair_id", "should_abstain"} & obj.keys():
        raise ValueError("Evaluation data rejected")
    if len(items) != len(obj):
        raise ValueError("Duplicate JSON key")
    return obj


def invalid_number(value):
    raise ValueError(f"Invalid JSON number {value}")


def json_records(text):
    obj = json.loads(text, object_pairs_hook=unique_object, parse_float=str,
                     parse_constant=invalid_number)
    json.dumps(obj, ensure_ascii=False).encode("utf8")  # Reject unpaired surrogate escapes.
    if not isinstance(obj, (dict, list)) or not obj:
        raise ValueError("Expected a nonempty JSON object or array")
    if isinstance(obj, list):
        for i, record in enumerate(obj):
            yield list(fields(record, f"$[{i}]"))
    elif isinstance(obj.get("events"), list):
        metadata = {k: v for k, v in obj.items() if k != "events"}
        if metadata:
            yield list(fields(metadata, "$"))
        for i, event in enumerate(obj["events"]):
            yield list(fields(event, f"$.events[{i}]"))
    else:
        yield list(fields(obj, "$"))


def parse(ext, data):
    if ext == ".pdf":
        groups = pdf(data)
    elif ext == ".txt":
        groups = [lines(decode(data))]
    elif ext == ".csv":
        groups = list(csv_records(decode(data)))
    elif ext == ".json":
        groups = list(json_records(decode(data)))
    else:
        raise ValueError(f"Unsupported format: {ext}")
    if not groups or not all(groups):
        raise ValueError("No readable evidence records")
    return groups

