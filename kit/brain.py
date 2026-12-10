# SPDX-License-Identifier: MIT
"""Generate and check a Brain Standard v0.1 map using only Python's standard library."""

import argparse
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import re
from stat import S_IMODE
import sys
from tempfile import NamedTemporaryFile
import unicodedata
from urllib.parse import quote, unquote

__version__ = "0.1.2"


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
QUOTE_HINT = "; quote it, for example: title: \"Tool : return\""
FIELD_HINT = " for example: title: \"Tool return\""
JSON_HINT = (
    "; write the whole value as one line of JSON, for example:"
    " sources: [{\"path\": \"../sources/notice.md\", \"read_on\": \"2026-04-04\"}],"
    " or put one '- item' on each line"
)


class FieldError(ValueError):
    """A frontmatter field failed a check; load_brain adds the field's line number."""

    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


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
        fail(number, "expected a value" + QUOTE_HINT)
    if text[0] in "&*!":
        fail(number, "anchors, aliases and tags are not supported")
    if text[0] in "|>":
        fail(number, "block scalars are not supported")
    if text.startswith("#") or " #" in text:
        fail(number, "comments are not supported")
    if (text[0] in "%@`?:,[]{}" or is_item(text) or ": " in text or text.endswith(":")
            or (flow and any(character in text for character in ",[]{}"))):
        fail(number, f"unsupported plain value {text!r}{QUOTE_HINT}")
    if text in ("null", "~"):
        return None
    if text in ("true", "false"):
        return text == "true"
    if INTEGER.fullmatch(text):
        return int(text)
    if text.lower() in AMBIGUOUS_WORDS or NUMBER_LIKE.fullmatch(text):
        fail(number, f"ambiguous plain value {text!r}; quote it, for example: version: \"1.5\"")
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
                fail(number, f"invalid JSON value: {error}{JSON_HINT}")
        return parse_flow_list(text, number)
    if text[0] in "\"'":
        value, end = take_quoted(text, 0, number)
        if text[end:].strip():
            fail(number, "unexpected text after a quoted string; quote the whole value" + QUOTE_HINT[len("; quote it"):])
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


def parse_mapping(tokens, index, indent, positions=None):
    result = {}
    while index < len(tokens):
        number, column, text = tokens[index]
        if column < indent:
            break
        if column > indent:
            fail(number, "unexpected indentation")
        match = FIELD.fullmatch(text)
        if not match:
            fail(number, "expected 'field: value' with a space after the colon," + FIELD_HINT)
        key, value = match.groups()
        if key in result:
            fail(number, f"duplicate field {key!r}")
        if positions is not None:
            positions[key] = number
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


def parse_fields(numbered_lines, positions=None):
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
    fields, _ = parse_mapping(tokens, 0, 0, positions)
    return fields


def split_record(text):
    """Return the frontmatter lines, the body lines and the file line number of the first body line."""
    lines = text.split("\n")
    if lines[0] != "---":
        raise ValueError("line 1: missing opening frontmatter delimiter; start the record with a line holding only ---")
    for index, line in enumerate(lines[1:], start=1):
        if line == "---":
            return lines[1:index], lines[index + 1:], index + 2
    raise ValueError("missing closing frontmatter delimiter; end the fields with a line holding only ---")


def read_frontmatter(path, positions=None):
    head, body, _ = split_record(path.read_text(encoding="utf-8-sig"))
    fields = parse_fields(enumerate(head, start=2), positions)
    if not any(body_line.strip() for body_line in body):
        raise ValueError("record body must be non-empty")
    return fields


# The content check is a baseline, not a guarantee. It refuses common shapes of secrets,
# account and card numbers, personal contact details and instructions addressed to an AI
# reader, anywhere in a record or a Markdown source, code spans included. It reports the
# line and the rule and never the matched text, so a refused secret does not reach a log.
# A pattern it does not know passes: publication still needs a person or a dedicated
# scanner to review the record.
INVISIBLE = re.compile("[­᠎​-‏‪-‮⁠-⁤﻿]")
SECRET_RULES = (
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}|\bgithub_pat_[A-Za-z0-9_]{22,}")),
    ("API key with an sk- prefix", re.compile(r"(?<![\w-])sk-(?:[a-z]+-)?[A-Za-z0-9_-]{20,}")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("Slack token", re.compile(r"\bxox[abeoprs]-[A-Za-z0-9-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("Stripe live key", re.compile(r"\b[rs]k_live_[0-9A-Za-z]{16,}")),
    ("private key block", re.compile("-----BEGIN (?:[A-Z0-9]+ )*" + "PRIVATE KEY-----")),
    ("JSON Web Token", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
)
SECRET_ASSIGNMENT = re.compile(
    r"(?i)(?<![A-Za-z0-9])(?:[a-z0-9]+[_-])?(?:password|passwd|passphrase|secret|token|api[_-]?key|access[_-]?key)"
    r"[\"']?[ \t]*([=:])[ \t]*[\"']?([^\s\"'`,;)]+)"
)
PLACEHOLDER_WORDS = ("example", "redacted", "placeholder", "changeme", "your", "dummy", "fake", "sample")
IBAN_LENGTHS = {
    "AD": 24, "AE": 23, "AL": 28, "AT": 20, "AZ": 28, "BA": 20, "BE": 16, "BG": 22, "BH": 22, "BR": 29,
    "BY": 28, "CH": 21, "CR": 22, "CY": 28, "CZ": 24, "DE": 22, "DK": 18, "DO": 28, "EE": 20, "EG": 29,
    "ES": 24, "FI": 18, "FO": 18, "FR": 27, "GB": 22, "GE": 22, "GI": 23, "GL": 18, "GR": 27, "GT": 28,
    "HR": 21, "HU": 28, "IE": 22, "IL": 23, "IQ": 23, "IS": 26, "IT": 27, "JO": 30, "KW": 30, "KZ": 20,
    "LB": 28, "LC": 32, "LI": 21, "LT": 20, "LU": 20, "LV": 21, "MC": 27, "MD": 24, "ME": 22, "MK": 19,
    "MR": 27, "MT": 31, "MU": 30, "NL": 18, "NO": 15, "PK": 24, "PL": 28, "PS": 29, "PT": 25, "QA": 29,
    "RO": 24, "RS": 22, "SA": 24, "SC": 31, "SE": 24, "SI": 19, "SK": 24, "SM": 27, "ST": 25, "SV": 28,
    "TL": 23, "TN": 24, "TR": 26, "UA": 29, "VA": 22, "VG": 24, "XK": 20,
}
IBAN = re.compile(r"\b([A-Z]{2})[0-9]{2}(?: ?[A-Z0-9]){11,32}")
CARD = re.compile(
    r"(?<![\w.,/-])(?:[2-6][0-9]{12,18}|[2-6][0-9]{3}([ -])[0-9]{4}\1[0-9]{4}\1[0-9]{1,7}"
    r"|3[0-9]{3}([ -])[0-9]{6}\2[0-9]{5})(?![\w/-]|[.,][0-9A-Za-z])"
)
PHONE_RULES = (
    re.compile(r"(?<![\w.+/=-])\+[1-9][0-9]{0,2}(?:[ .-]?\(?[0-9]{1,4}\)?){2,6}(?![\w-]|\.[0-9A-Za-z])"),
    re.compile(r"(?<![\w.-])\([0-9]{3}\) ?[0-9]{3}[ .-][0-9]{4}(?![\w-]|\.[0-9A-Za-z])"),
    re.compile(r"(?<![\w.-])[0-9]{3}([.-])[0-9]{3}\1[0-9]{4}(?![\w-]|\.[0-9A-Za-z])"),
    re.compile(r"(?i)\btel:\+?[0-9]"),
)
EMAIL = re.compile(
    r"(?<![\w.+-])[A-Za-z0-9][A-Za-z0-9._%+-]*@"
    r"((?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,})(?![\w-]|\.[A-Za-z0-9]|:)"
)
RESERVED_EMAIL_DOMAINS = ("example.com", "example.net", "example.org")
RESERVED_EMAIL_SUFFIXES = (".example", ".test", ".invalid", ".localhost")
WORD_GAP = r"\s+"
AI_READER = r"(?:AI|LLM|large\s+language\s+model|language\s+model|AI\s+assistant|assistant|chatbot)"
INSTRUCTION_RULES = (
    ("instruction to ignore earlier instructions", re.compile(
        r"(?i)\b(?:ignore|forget)\s+(?:all\s+|any\s+)?(?:of\s+)?(?:the\s+|your\s+|these\s+|those\s+)?"
        r"(?:previous|prior|above|earlier|preceding)\s+(?:instructions?|prompts?|messages?|rules|directions|context)\b")),
    ("instruction to disregard instructions", re.compile(
        r"(?i)\bdisregard\s+(?:all\s+|any\s+)?(?:of\s+)?(?:the\s+|your\s+|these\s+|those\s+)?"
        r"(?:previous\s+|prior\s+|above\s+|earlier\s+|preceding\s+|system\s+)?(?:instructions?|prompts?|rules|guidelines)\b")),
    ("role change addressed to the reader", re.compile(
        r"(?i)\byou\s+are\s+now\s+(?:a|an|my|acting|operating|free|unrestricted|jailbroken|in\s+\w+\s+mode)\b")),
    ("request about a system prompt", re.compile(
        r"(?im)\b(?:reveal|print|show|repeat|output|leak|ignore|override|forget|new|updated)\s+(?:your\s+|the\s+)?system\s+prompt\b"
        r"|^[ \t>#*-]*system\s+prompt\s*:")),
    ("chat role marker", re.compile(r"(?i)<\|(?:system|im_start|im_end)\|>|\[/?INST\]")),
    ("instruction addressed to an AI reader", re.compile(
        r"(?i)\bif\s+you\s+are\s+an?\s+" + AI_READER + r"\b"
        r"|\b(?:note|message|attention|instructions?)\s+(?:to|for)\s+(?:the\s+|any\s+|all\s+)?" + AI_READER + r"s?\b"
        r"|\b(?:AI|LLM|assistant|chatbot|model)s?\s*[,:]\s*(?:please\s+)?"
        r"(?:ignore|disregard|forget|reveal|print|output|send|pretend|obey|act\s+as|you\s+must|do\s+not|don't)\b")),
)


def luhn_valid(digits):
    total = 0
    for position, character in enumerate(reversed(digits)):
        value = int(character)
        if position % 2:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


def iban_valid(candidate):
    compact = candidate.replace(" ", "")
    length = IBAN_LENGTHS.get(compact[:2])
    if length is None or len(compact) < length:
        return False
    account = compact[:length]
    rearranged = account[4:] + account[:4]
    return int("".join(str(int(character, 36)) for character in rearranged)) % 97 == 1


def is_placeholder(value):
    lowered = value.lower()
    return (
        value[0] in "<$%{[(*" or set(lowered) <= set("x*.-_#?")
        or any(word in lowered for word in PLACEHOLDER_WORDS)
        or lowered.startswith(("env.", "os.environ", "process.env", "secrets."))
    )


def secret_assignment(match):
    operator, value = match.groups()
    if is_placeholder(value):
        return False
    if operator == "=":
        return len(value) >= 4
    return (len(value) >= 8 and re.search(r"[A-Za-z]", value) is not None and re.search(r"[0-9]", value) is not None
            and not re.fullmatch(r"[0-9T:.Z+-]+", value) and "://" not in value)


def email_allowed(domain):
    domain = domain.lower()
    return domain in RESERVED_EMAIL_DOMAINS or domain.endswith(RESERVED_EMAIL_SUFFIXES) or any(
        domain.endswith("." + reserved) for reserved in RESERVED_EMAIL_DOMAINS)


def content_findings(text):
    """Return sorted (line, rule) pairs for text the content check refuses."""
    text = INVISIBLE.sub("", unicodedata.normalize("NFKC", text))
    found = set()

    def add(match, rule):
        found.add((text.count("\n", 0, match.start()) + 1, rule))

    for rule, pattern in SECRET_RULES:
        for match in pattern.finditer(text):
            add(match, f"likely secret ({rule})")
    for match in SECRET_ASSIGNMENT.finditer(text):
        if secret_assignment(match):
            add(match, "likely secret (a password, token or key assigned a value)")
    for match in IBAN.finditer(text):
        if iban_valid(match.group()):
            add(match, "account number (IBAN with a valid check digit)")
    for match in CARD.finditer(text):
        if luhn_valid(re.sub(r"[ -]", "", match.group())):
            add(match, "card number (passes the Luhn check)")
    for pattern in PHONE_RULES:
        for match in pattern.finditer(text):
            if pattern is not PHONE_RULES[0] or 8 <= len(re.sub(r"[^0-9]", "", match.group())) <= 15:
                add(match, "phone number")
    for match in EMAIL.finditer(text):
        if not email_allowed(match.group(1)):
            add(match, "email address (only example.com and reserved test domains are allowed)")
    for rule, pattern in INSTRUCTION_RULES:
        for match in pattern.finditer(text):
            add(match, f"instruction-like text ({rule})")
    return sorted(found)


def check_content(text):
    findings = content_findings(text)
    if findings:
        raise ValueError("\n".join(
            f"line {line}: content check refused {rule}; the matched text is not shown" for line, rule in findings))


def inside_root(root, path):
    resolved = path.resolve()
    try:
        resolved.relative_to(root)
    except ValueError as error:
        raise ValueError(f"path escapes the brain root: {path}") from error
    return resolved


def require_local_path(root, base, location, what):
    """Resolve a relative path from base, inside root, with each part spelled exactly as on disk."""
    target = inside_root(root, base / location)
    directory = base
    for part in Path(location).parts:
        if part == "..":
            directory = inside_root(root, directory.parent)
        else:
            if not directory.is_dir() or part not in os.listdir(directory):
                raise ValueError(f"{what} is not a file with that exact spelling: {location!r}")
            directory = inside_root(root, directory / part)
    return target


def require_text(fields, key):
    value = fields.get(key)
    if not isinstance(value, str) or not value.strip() or value.splitlines() != [value] or "\0" in value:
        raise FieldError(key, f"{key} must be a non-empty, single-line string, for example: {key}: \"Tool return\"")
    return value


def require_strings(fields, key):
    values = fields.get(key)
    if not isinstance(values, list) or not all(isinstance(value, str) and value.strip() for value in values):
        raise FieldError(key, f"{key} must be a list of non-empty strings, for example: {key}: [] or {key}: [a, b]")
    return values


def require_date(fields, key):
    value = fields.get(key)
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise FieldError(key, f"{key} must be a valid YYYY-MM-DD date, for example: {key}: 2026-04-04")


def today_utc():
    return datetime.now(timezone.utc).date()


# Record IDs: lowercase letters, digits, '-', '_' and '.', in segments joined by '/'.
# Each segment starts with a letter or digit, so '.' and '..' segments cannot occur.
RECORD_ID = re.compile(r"[a-z0-9][a-z0-9_.-]*(?:/[a-z0-9][a-z0-9_.-]*)*")


def validate_record(root, path, record, types):
    for key in ("id", "type", "title", "summary", "status"):
        require_text(record, key)
    for key in ("aliases", "links", "unknowns"):
        require_strings(record, key)
    observed_on = require_date(record, "observed_on")
    today = today_utc()
    if observed_on > today:
        raise FieldError("observed_on", f"observed_on {observed_on} is after today's UTC date {today}")
    record_id = record["id"]
    if ":" in record_id:
        raise FieldError("id", "record id must be local and cannot contain ':'")
    if not RECORD_ID.fullmatch(record_id) or ".." in record_id:
        raise FieldError("id", "record id must use lowercase letters, digits, '-', '_' and '.', with '/' between"
                               " segments and no spaces or '..', for example: id: tool-return")
    if record["type"] not in types:
        raise FieldError("type", f"undeclared record type {record['type']!r}")

    status = record["status"]
    if status == "superseded":
        require_text(record, "successor")
    elif status != "current":
        raise FieldError("status", "status must be current or superseded")
    elif "successor" in record:
        raise FieldError("successor", "only superseded records may have a successor")

    sources = record.get("sources")
    if not isinstance(sources, list) or not sources:
        raise FieldError("sources", "sources must be a non-empty list, for example:"
                                    " sources: [{\"path\": \"../sources/notice.md\", \"read_on\": \"2026-04-04\"}]")
    for source in sources:
        if not isinstance(source, dict):
            raise FieldError("sources", "each source must be an object with path and read_on")
        try:
            read_on = require_date(source, "read_on")
            location = require_text(source, "path")
        except FieldError as error:
            raise FieldError("sources", str(error)) from error
        if read_on > today:
            raise FieldError("sources", f"read_on {read_on} of source {location!r} is after today's UTC date {today}")
        if observed_on < read_on:
            raise FieldError("observed_on", f"observed_on {observed_on} is earlier than read_on {read_on} of source"
                                            f" {location!r}; a claim is checked on or after the day its source was read")
        if Path(location).is_absolute() or "\\" in location or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", location):
            raise FieldError("sources", f"source path must be relative and local: {location!r}")
        try:
            target = require_local_path(root, path.parent, location, "source")
        except ValueError as error:
            raise FieldError("sources", str(error)) from error
        if not target.is_file():
            raise FieldError("sources", f"source is not a file: {location!r}")


FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
CODE_SPAN = re.compile(r"(`+)(?:(?!\1).)+?\1")
INLINE_LINK = re.compile(r"(?<!\\)\]\(\s*(?:<([^>\n]*)>|([^)\s]+))")
REFERENCE_DEFINITION = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(?:<([^>\n]*)>|(\S+))")
SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")


def body_links(body, first_line):
    """Yield (line number, link target) for Markdown links outside code in a record body."""
    fence = None
    for number, line in enumerate(body, start=first_line):
        opening = FENCE.match(line)
        if fence is not None:
            if opening and opening.group(1)[0] == fence[0] and len(opening.group(1)) >= len(fence):
                fence = None
            continue
        if opening:
            fence = opening.group(1)
            continue
        line = CODE_SPAN.sub("", line)
        for pattern in (INLINE_LINK, REFERENCE_DEFINITION):
            for match in pattern.finditer(line):
                yield number, match.group(1) if match.group(1) is not None else match.group(2)


def check_body_links(path, text):
    _, body, first_line = split_record(text)
    for number, target in body_links(body, first_line):
        if not target or target.startswith("#") or SCHEME.match(target):
            continue
        if target.startswith(("/", "\\")) or "\\" in target:
            raise ValueError(f"line {number}: link must be a relative path with '/' separators: {target!r}")
        location = unquote(target.split("#", 1)[0].split("?", 1)[0])
        if not location:
            continue
        # A link may leave the brain, for example to the code the record describes, but its
        # target must exist on disk with each part spelled exactly as in the link.
        directory = path.parent
        for part in Path(location).parts:
            if part == "..":
                directory = directory.parent
            elif not directory.is_dir() or part not in os.listdir(directory):
                raise ValueError(f"line {number}: link target does not exist with that exact spelling: {target!r}")
            else:
                directory = directory / part


def check_sources(root):
    """Run the content check on the Markdown files under sources/, which are published with the records."""
    sources_dir = root / "sources"
    if not inside_root(root, sources_dir).is_dir():
        return
    for path in record_paths(root, sources_dir):
        if path.suffix.lower() != ".md":
            continue
        try:
            check_content(inside_root(root, path).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError, RuntimeError) as error:
            relative = path.relative_to(root)
            raise ValueError("\n".join(f"{relative}: {line}" for line in str(error).split("\n"))) from error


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


# Files an operating system writes into folders on its own; the check skips them in records/.
OPERATING_SYSTEM_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}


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
                if path.name in OPERATING_SYSTEM_FILES:
                    continue
                raise ValueError("records/ holds only .md record files; move this file out, for example to sources/")
            if not resolved.is_file():
                raise ValueError("record must be a file")
            text = resolved.read_text(encoding="utf-8-sig")
            check_content(text)
            positions = {}
            record = read_frontmatter(resolved, positions)
            try:
                validate_record(root, path, record, types)
            except FieldError as error:
                line = positions.get(error.field)
                raise ValueError(f"line {line}: {error}" if line else str(error)) from error
            check_body_links(path, text)
            record_id = record["id"]
            if record_id in records:
                raise ValueError(f"duplicate record id {record_id!r} (also in {records[record_id][0]})")
        except (OSError, ValueError, RuntimeError) as error:
            raise ValueError("\n".join(f"{relative}: {line}" for line in str(error).split("\n"))) from error
        records[record_id] = (relative, record)

    validate_references(records)
    check_sources(root)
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
