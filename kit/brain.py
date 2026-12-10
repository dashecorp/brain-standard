# SPDX-License-Identifier: MIT
"""Generate and check a Brain Standard v0.1 map using only Python's standard library."""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import re
from stat import S_IMODE
import sys
from tempfile import NamedTemporaryFile
from urllib.parse import quote

__version__ = "0.1.1"


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate field {key!r}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"invalid JSON value {value!r}")


def parse_json(text):
    return json.loads(text, object_pairs_hook=unique_object, parse_constant=reject_constant)


# Frontmatter is read as a small, strict YAML subset: plain and quoted scalars, integers,
# null, true and false, flow lists, block lists and nested mappings. A value may also be
# written as one line of JSON. Everything else is rejected, including plain values that
# YAML readers disagree on, so an accepted record reads the same in other YAML tools.
# Dates and timestamps stay strings.
FIELD = re.compile(r"([A-Za-z_][A-Za-z0-9_-]*):(?: +(.*))?")
INTEGER = re.compile(r"-?(?:0|[1-9][0-9]*)")
NUMBER_LIKE = re.compile(
    r"[-+]?(?:[0-9][0-9_]*(?:\.[0-9_]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?"
    r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN)|0[xo][0-9a-fA-F]+|[-+]?[0-9]+(?::[0-5]?[0-9])+"
)
AMBIGUOUS_WORDS = {"null", "true", "false", "yes", "no", "on", "off"}
JSON_DECODER = json.JSONDecoder()


def fail(number, message):
    raise ValueError(f"line {number}: {message}")


def is_item(text):
    return text == "-" or text.startswith("- ")


def take_quoted(text, start, number):
    """Read the quoted string starting at text[start]; return it and the index after it."""
    if text[start] == '"':
        try:
            return JSON_DECODER.raw_decode(text, start)
        except ValueError as error:
            fail(number, f"invalid double-quoted string: {getattr(error, 'msg', error)}")
    parts, position = [], start + 1
    while True:
        end = text.find("'", position)
        if end < 0:
            fail(number, "unterminated single-quoted string")
        parts.append(text[position:end])
        if not text.startswith("''", end):
            return "".join(parts), end + 1
        parts.append("'")
        position = end + 2


def parse_plain(text, number, flow=False):
    if not text:
        fail(number, "expected a value")
    if text[0] in "&*!":
        fail(number, "anchors, aliases and tags are not supported")
    if text[0] in "|>":
        fail(number, "block scalars are not supported")
    if text.startswith("#") or " #" in text:
        fail(number, "comments are not supported")
    if (text[0] in "%@`?:,[]{}" or is_item(text) or ": " in text or text.endswith(":")
            or (flow and any(character in text for character in ",[]{}"))):
        fail(number, f"unsupported plain value {text!r}; quote it")
    if text in ("null", "~"):
        return None
    if text in ("true", "false"):
        return text == "true"
    if INTEGER.fullmatch(text):
        return int(text)
    if text.lower() in AMBIGUOUS_WORDS or NUMBER_LIKE.fullmatch(text):
        fail(number, f"ambiguous plain value {text!r}; quote it")
    return text


def parse_flow_list(text, number):
    items, position = [], 1
    while True:
        while text.startswith(" ", position):
            position += 1
        if position >= len(text):
            fail(number, "unterminated flow list")
        if text[position] == "]" and not items:
            break
        if text[position] in "\"'":
            item, position = take_quoted(text, position, number)
        else:
            end = position
            while end < len(text) and text[end] not in ",]":
                end += 1
            item, position = parse_plain(text[position:end].rstrip(" "), number, flow=True), end
        items.append(item)
        while text.startswith(" ", position):
            position += 1
        if position >= len(text):
            fail(number, "unterminated flow list")
        if text[position] == "]":
            break
        if not text.startswith(",", position):
            fail(number, "expected ',' or ']' in a flow list")
        position += 1
    if text[position + 1:].strip():
        fail(number, "unexpected text after a flow list")
    return items


def parse_value(text, number):
    if text[0] in "[{":
        try:
            return parse_json(text)
        except ValueError as error:
            if text[0] == "{" or any(character in text[1:] for character in "[{"):
                fail(number, f"invalid JSON value: {error}")
        return parse_flow_list(text, number)
    if text[0] in "\"'":
        value, end = take_quoted(text, 0, number)
        if text[end:].strip():
            fail(number, "unexpected text after a quoted string")
        return value
    return parse_plain(text, number)


def parse_nested(tokens, index, indent, list_may_align):
    """Parse the block under a field or item that has no inline value; empty means null."""
    if index < len(tokens):
        _, column, text = tokens[index]
        if column > indent or (list_may_align and column == indent and is_item(text)):
            return parse_block(tokens, index, column)
    return None, index


def parse_block(tokens, index, indent):
    if is_item(tokens[index][2]):
        return parse_list(tokens, index, indent)
    return parse_mapping(tokens, index, indent)


def parse_mapping(tokens, index, indent):
    result = {}
    while index < len(tokens):
        number, column, text = tokens[index]
        if column < indent:
            break
        if column > indent:
            fail(number, "unexpected indentation")
        match = FIELD.fullmatch(text)
        if not match:
            fail(number, "expected 'field: value'")
        key, value = match.groups()
        if key in result:
            fail(number, f"duplicate field {key!r}")
        if value is None:
            result[key], index = parse_nested(tokens, index + 1, indent, True)
        else:
            result[key], index = parse_value(value, number), index + 1
    return result, index


def parse_list(tokens, index, indent):
    items = []
    while index < len(tokens):
        number, column, text = tokens[index]
        if column < indent or (column == indent and not is_item(text)):
            break
        if column > indent:
            fail(number, "unexpected indentation")
        rest = text[1:].lstrip(" ")
        if not rest:
            item, index = parse_nested(tokens, index + 1, indent, False)
        elif is_item(rest) or FIELD.fullmatch(rest):
            tokens[index] = (number, column + len(text) - len(rest), rest)
            item, index = parse_block(tokens, index, tokens[index][1])
        else:
            item, index = parse_value(rest, number), index + 1
        items.append(item)
    return items, index


def parse_fields(numbered_lines):
    tokens = []
    for number, line in numbered_lines:
        if not line.strip():
            continue
        text = line.lstrip(" ")
        if text[0] == "\t":
            fail(number, "tabs are not allowed for indentation")
        if text.startswith("#"):
            fail(number, "comments are not supported")
        tokens.append((number, len(line) - len(text), text.rstrip()))
    if not tokens:
        return {}
    if tokens[0][1] != 0:
        fail(tokens[0][0], "unexpected indentation")
    if is_item(tokens[0][2]):
        fail(tokens[0][0], "frontmatter must be a mapping of fields")
    fields, _ = parse_mapping(tokens, 0, 0)
    return fields


def read_frontmatter(path):
    lines = path.read_text(encoding="utf-8-sig").split("\n")
    if not lines or lines[0] != "---":
        raise ValueError("missing opening frontmatter delimiter")
    for index, line in enumerate(lines[1:], start=1):
        if line == "---":
            fields = parse_fields(enumerate(lines[1:index], start=2))
            if not any(body_line.strip() for body_line in lines[index + 1:]):
                raise ValueError("record body must be non-empty")
            return fields
    raise ValueError("missing closing frontmatter delimiter")


def inside_root(root, path):
    resolved = path.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as error:
        raise ValueError(f"path escapes the brain root: {path}") from error
    return resolved


def require_text(fields, key):
    value = fields.get(key)
    if not isinstance(value, str) or not value.strip() or value.splitlines() != [value] or "\0" in value:
        raise ValueError(f"{key} must be a non-empty, single-line string")
    return value


def require_strings(fields, key):
    values = fields.get(key)
    if not isinstance(values, list) or not all(isinstance(value, str) and value.strip() for value in values):
        raise ValueError(f"{key} must be a list of non-empty strings")
    return values


def require_date(fields, key):
    value = fields.get(key)
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            date.fromisoformat(value)
            return
        except ValueError:
            pass
    raise ValueError(f"{key} must be a valid YYYY-MM-DD date")


def validate_record(root, path, record, types):
    for key in ("id", "type", "title", "summary", "status"):
        require_text(record, key)
    for key in ("aliases", "links", "unknowns"):
        require_strings(record, key)
    require_date(record, "observed_on")
    if ":" in record["id"]:
        raise ValueError("record id must be local and cannot contain ':'")
    if record["type"] not in types:
        raise ValueError(f"undeclared record type {record['type']!r}")

    status = record["status"]
    if status == "superseded":
        require_text(record, "successor")
    elif status != "current":
        raise ValueError("status must be current or superseded")
    elif "successor" in record:
        raise ValueError("only superseded records may have a successor")

    sources = record.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("sources must be a non-empty list")
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("each source must be an object")
        require_date(source, "read_on")
        location = require_text(source, "path")
        if Path(location).is_absolute() or "\\" in location or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", location):
            raise ValueError(f"source path must be relative and local: {location!r}")
        target = inside_root(root, path.parent / location)
        directory = path.parent
        for part in Path(location).parts:
            if part == "..":
                directory = inside_root(root, directory.parent)
            else:
                if not directory.is_dir() or part not in os.listdir(directory):
                    raise ValueError(f"source is not a file with that exact spelling: {location!r}")
                directory = inside_root(root, directory / part)
        if not target.is_file():
            raise ValueError(f"source is not a file: {location!r}")


def validate_references(records):
    for record_id, (_, record) in records.items():
        for target in record["links"]:
            if target not in records:
                raise ValueError(f"{record_id}: links references unknown local record {target!r}")
        successor = record.get("successor")
        if successor is not None and successor not in records:
            raise ValueError(f"{record_id}: successor references unknown local record {successor!r}")

    finished = set()
    for start in records:
        chain = set()
        record_id = start
        while record_id is not None and record_id not in finished:
            if record_id in chain:
                raise ValueError(f"successor cycle at {record_id!r}")
            chain.add(record_id)
            record_id = records[record_id][1].get("successor")
        finished.update(chain)


def raise_walk_error(error):
    raise error


def record_paths(root, records_dir):
    if inside_root(root, records_dir) != records_dir:
        raise ValueError(f"record directories cannot be symlinks: {records_dir}")
    for folder, directories, filenames in os.walk(records_dir, onerror=raise_walk_error):
        directory = Path(folder)
        directories.sort()
        for name in directories:
            child = directory / name
            if inside_root(root, child) != child:
                raise ValueError(f"record directories cannot be symlinks: {child}")
        for filename in sorted(filenames):
            yield directory / filename


def load_brain(root):
    config_path = inside_root(root, root / "brain.json")
    if not config_path.is_file():
        raise ValueError("brain.json must be a file")
    try:
        config = parse_json(config_path.read_text(encoding="utf-8-sig"))
        if not isinstance(config, dict):
            raise ValueError("expected a JSON object")
        brain_id = require_text(config, "id")
        types = require_strings(config, "types")
        if not types or len(set(types)) != len(types):
            raise ValueError("types must contain at least one type with no duplicates")
    except ValueError as error:
        raise ValueError(f"brain.json: {error}") from error

    records_dir = root / "records"
    if not inside_root(root, records_dir).is_dir():
        raise ValueError("records/ must be a directory")
    records = {}
    for path in record_paths(root, records_dir):
        relative = path.relative_to(root)
        try:
            resolved = inside_root(root, path)
            if path.suffix.lower() != ".md":
                continue
            if not resolved.is_file():
                raise ValueError("record must be a file")
            record = read_frontmatter(resolved)
            validate_record(root, path, record, types)
            record_id = record["id"]
            if record_id in records:
                raise ValueError(f"duplicate record id {record_id!r} (also in {records[record_id][0]})")
        except (OSError, ValueError, RuntimeError) as error:
            raise ValueError(f"{relative}: {error}") from error
        records[record_id] = (relative, record)

    validate_references(records)
    return brain_id, records


def escape_markdown(text):
    return re.sub(r"[\\\[\]*_`<>~&]", lambda match: "\\" + match.group(), text)


def render_map(brain_id, records):
    lines = [f"# {escape_markdown(brain_id)} map"]
    if records:
        lines.append("")
    for record_id in sorted(records):
        path, record = records[record_id]
        title = escape_markdown(record["title"])
        destination = quote(path.as_posix(), safe="/")
        lines.append(f"- [{title}]({destination}) — {record['status']}")
    return "\n".join(lines) + "\n"


def write_map(path, content, mode):
    temporary_path = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False) as output:
            temporary_path = Path(output.name)
            output.write(content)
        if mode is not None:
            temporary_path.chmod(mode)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("command", choices=("map", "check"))
    parser.add_argument("root", type=Path, help="directory containing brain.json and records/")
    args = parser.parse_args(argv)
    try:
        root = args.root.resolve()
        brain_id, records = load_brain(root)
        expected = render_map(brain_id, records)
        map_path = root / "MAP.md"
        resolved_map = inside_root(root, map_path)
        if args.command == "map":
            mode = S_IMODE(resolved_map.stat().st_mode) if resolved_map.is_file() else None
            write_map(map_path, expected, mode)
        elif not resolved_map.is_file() or resolved_map.read_text(encoding="utf-8-sig") != expected:
            raise ValueError("MAP.md is missing or stale. Regenerate it with the map command.")
    except (OSError, ValueError, RuntimeError) as error:
        print(f"brain: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
