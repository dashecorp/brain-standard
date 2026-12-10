# SPDX-License-Identifier: MIT
"""Generate and check a Brain Standard v0.1 map using only Python's standard library."""

import argparse
import base64
import binascii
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

__version__ = "0.1.3"


# Errors never repeat a value from the brain: they name the file, the line, the field and
# the rule. A value could hold the very secret or personal data the content check refuses.
SAFE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_-]{0,39}")


def field_name(key):
    """Name a duplicate field only when its name cannot carry a number or other data."""
    if SAFE_NAME.fullmatch(key) and not re.search(r"[0-9]{4}", key):
        return f"duplicate field {key!r}"
    return "duplicate field"


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(field_name(key))
        result[key] = value
    return result


def reject_constant(_value):
    raise ValueError("NaN and Infinity are not valid JSON values")


STRICT_JSON = json.JSONDecoder(object_pairs_hook=unique_object, parse_constant=reject_constant)


def parse_json(text):
    return json.loads(text, object_pairs_hook=unique_object, parse_constant=reject_constant)


def json_reason(error):
    """Describe a JSON error by its rule and column, never by the text around it."""
    if isinstance(error, json.JSONDecodeError):
        return f"{error.msg} at column {error.colno}"
    return str(error)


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
COMMENT_HINT = "comments are not supported; remove the text from '#' to the end of the line"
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
            fail(number, f"invalid double-quoted string: {json_reason(error)}")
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
        fail(number, COMMENT_HINT)
    if (text[0] in "%@`?:,[]{}" or is_item(text) or ": " in text or text.endswith(":")
            or (flow and any(character in text for character in ",[]{}"))):
        fail(number, f"unsupported plain value{QUOTE_HINT}")
    if text in ("null", "~"):
        return None
    if text in ("true", "false"):
        return text == "true"
    if INTEGER.fullmatch(text):
        return int(text)
    if text.lower() in AMBIGUOUS_WORDS or NUMBER_LIKE.fullmatch(text):
        fail(number, "ambiguous plain value; quote it, for example: version: \"1.5\"")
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
    trailing(text[position + 1:], number, "a flow list")
    return items


def trailing(rest, number, what):
    rest = rest.strip()
    if rest.startswith("#"):
        fail(number, COMMENT_HINT)
    if rest:
        if what == "a quoted string":
            fail(number, "unexpected text after a quoted string; quote the whole value" + QUOTE_HINT[len("; quote it"):])
        fail(number, f"unexpected text after {what}")


def parse_value(text, number):
    if text[0] in "[{":
        nested = text[0] == "{" or any(character in text[1:] for character in "[{")
        try:
            value, end = STRICT_JSON.raw_decode(text)
        except ValueError as error:
            if nested:
                fail(number, f"invalid JSON value: {json_reason(error)}{JSON_HINT}")
            return parse_flow_list(text, number)
        if nested:
            trailing(text[end:], number, "a JSON value")
            return value
        if not text[end:].strip():
            return value
        return parse_flow_list(text, number)
    if text[0] in "\"'":
        value, end = take_quoted(text, 0, number)
        trailing(text[end:], number, "a quoted string")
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
            fail(number, field_name(key))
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
            fail(number, COMMENT_HINT)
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


def read_text(path):
    """Read a file as UTF-8 text with universal newlines; refuse binary or undecodable files."""
    data = path.read_bytes()
    if b"\0" in data:
        raise ValueError("not a text file: it holds NUL bytes, and the check reads only UTF-8 text;"
                         " cite a text copy of the evidence instead")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("not UTF-8 text, and the check reads only UTF-8 text;"
                         " save the file as UTF-8 or cite a text copy of the evidence instead") from None
    return text.replace("\r\n", "\n").replace("\r", "\n")


def read_frontmatter(text, positions=None):
    head, body, _ = split_record(text)
    fields = parse_fields(enumerate(head, start=2), positions)
    if not any(body_line.strip() for body_line in body):
        raise ValueError("record body must be non-empty")
    return fields


# The content check is a baseline, not a guarantee. It refuses common shapes of secrets,
# account and card numbers, national identity numbers, personal contact details and
# instructions addressed to an AI reader. It reads every record, frontmatter and body, every
# cited source and every file under sources/ whatever the extension, brain.json, and the
# Markdown files in the brain's root folder, code spans included. It reports the file, the
# line and the rule and never the matched text, so a refused secret does not reach a log.
# A pattern it does not know passes: publication still needs a person or a dedicated
# scanner to review the record.
INVISIBLE = re.compile("[\u00ad\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")
SECRET_RULES = (
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}|\bgithub_pat_[A-Za-z0-9_]{22,}")),
    ("API key with an sk- prefix", re.compile(r"(?<![\w-])sk-(?:[a-z]+-)?[A-Za-z0-9_-]{20,}")),
    ("AWS access key", re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)(?:[ -]?[A-Z0-9]{4}){4}(?![A-Za-z0-9])")),
    ("Slack token", re.compile(r"\bxox[abeoprs]-[A-Za-z0-9-]{10,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("Stripe live key", re.compile(r"\b[rs]k_live_[0-9A-Za-z]{16,}")),
    ("private key block", re.compile("-----BEGIN (?:[A-Z0-9]+ +)*" + "PRIVATE +KEY-----")),
    ("JSON Web Token", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")),
)
PASSWORD_WORDS = ("password", "passwd", "passphrase", "passcode", "passord", "passordet")
SECRET_ASSIGNMENT = re.compile(
    r"(?i)(?<![A-Za-z0-9])(?:[a-z0-9]+[_-])?(password|passwd|passphrase|passcode|passord|secret|token|api[_-]?key"
    r"|access[_-]?key)[\"']?[ \t]*([=:])[ \t]*[\"']?([^\s\"'`,;)]+)"
)
SECRET_IN_PROSE = re.compile(
    r"(?i)\b(password|passphrase|passcode|passordet|passord|api\s+key|secret\s+key|access\s+token|auth\s+token"
    r"|token|secret)\s+(?:is|was|er|var)\s*:?\s+[\"'`\u2018\u201c]?([^\s\"'`\u2019\u201d]+)"
)
PLACEHOLDER_WORDS = ("example", "redacted", "placeholder", "changeme", "your", "dummy", "fake", "sample")
NOT_SECRET_WORDS = {"true", "false", "yes", "no", "none", "null", "nil", "on", "off", "unset", "empty",
                    "required", "optional", "enabled", "disabled", "missing", "unknown"}
BASE64_TOKEN = re.compile(r"(?<![A-Za-z0-9+/=_-])[A-Za-z0-9+/]{20,}={0,2}(?![A-Za-z0-9+/=_-])")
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
IBAN = re.compile(r"(?i)(?<![A-Za-z0-9])[A-Z]{2}[0-9]{2}(?: ?[A-Z0-9]){11,32}")
# Norwegian account number, 4.2.5 digits with dots or spaces and a mod-11 check digit.
NORWEGIAN_ACCOUNT = re.compile(r"(?<![\w.,+/:-])[0-9]{4}([. ])[0-9]{2}\1[0-9]{5}(?![\w-]|[.,][0-9])")
CARD = re.compile(
    r"(?<![\w.,/-])(?:[2-6][0-9]{12,18}|[2-6][0-9]{3}([ -])[0-9]{4}\1[0-9]{4}\1[0-9]{1,7}"
    r"|3[0-9]{3}([ -])[0-9]{6}\2[0-9]{5})(?![\w/-]|[.,][0-9A-Za-z])"
)
# Card numbers that payment providers publish for testing; they never charge anyone.
TEST_CARDS = {
    "4242424242424242", "4000056655665556", "4111111111111111", "4012888888881881", "4000000000000002",
    "4000000000009995", "4000002500003155", "5555555555554444", "2223003122003222", "5200828282828210",
    "5105105105105100", "378282246310005", "371449635398431", "6011111111111117", "6011000990139424",
    "3056930009020004", "36227206271667", "3566002020360505", "6200000000000005",
}
# A phone number in international form: '+' or '00', a country code and the number. The
# digit count must fit the country code, so '+120 340 56' in prose is not a phone number.
PHONE_INTERNATIONAL = re.compile(
    r"(?<![\w.+/=-])(?:\+|00(?=[1-9][0-9]{0,2}[ -]))[1-9][0-9]{0,2}(?:[ .-]?\(?[0-9]{1,4}\)?){2,6}"
    r"(?![\w-]|\.[0-9A-Za-z])"
)
PHONE_DIGITS = {"1": (11, 11), "7": (11, 11), "31": (11, 11), "33": (11, 11), "34": (11, 11), "44": (11, 12),
                "45": (10, 10), "46": (9, 12), "47": (10, 10), "49": (9, 15), "358": (8, 13)}
NORTH_AMERICAN_PHONE = re.compile(
    r"(?<![\w.-])(?:\(([0-9]{3})\) ?([0-9]{3})[ .-]|([0-9]{3})([.-])([0-9]{3})\4)[0-9]{4}(?![\w-]|\.[0-9A-Za-z])"
)
NATIONAL_PHONE_RULES = (
    # Norwegian 8-digit numbers written in groups: 912 34 567 or 91 23 45 67.
    re.compile(r"(?<![\w.,+/:-])(?:[2-9][0-9]{2} [0-9]{2} [0-9]{3}|[2-9][0-9] [0-9]{2} [0-9]{2} [0-9]{2})"
               r"(?![\w-]|[.,:][0-9])"),
    # Norwegian mobile numbers written as one block of 8 digits starting with 4 or 9.
    re.compile(r"(?<![\w.,+/:#=-])[49][0-9]{7}(?![\w-]|[.,:/][0-9])"),
    # Any 8-digit number right after a word such as phone, tel or mobile.
    re.compile(r"(?i)\b(?:tlf|tel|telefon|telephone|phone|mobil|mobile|mob|ring|call|sms|fax)\b\.?:?[ \t]*"
               r"(?:nr\.?|no\.?|number|nummer)?:?[ \t]*[2-9][0-9]{7}(?![\w-]|[.,][0-9])"),
    # A national number with a trunk 0 and 10 or 11 digits in groups, such as UK 020 7946 0958.
    re.compile(r"(?<![\w.,+/:-])0[1-9][0-9]{1,3}[ -][0-9]{3,4}[ -]?[0-9]{3,4}(?![\w-]|[.,:][0-9])"),
)
NORWEGIAN_ID = re.compile(r"(?<![\w.,+/:-])[0-7][0-9][0-1][0-9]{3} ?[0-9]{5}(?![\w-]|[.,][0-9])")
US_SOCIAL_SECURITY = re.compile(
    r"(?<![\w.,+/:-])(?!000|666|9[0-9]{2})[0-9]{3}-(?!00)[0-9]{2}-(?!0000)[0-9]{4}(?![\w-]|[.,][0-9])"
)
SWEDISH_ID = re.compile(r"(?<![\w.,+/:-])(?:19|20)?([0-9]{6})[-+]([0-9]{4})(?![\w-]|[.,][0-9])")
EMAIL = re.compile(
    r"(?<![\w.+-])([A-Za-z0-9][A-Za-z0-9._%+-]*)@"
    r"((?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,})(?![\w-]|\.[A-Za-z0-9]|:)"
)
RESERVED_EMAIL_DOMAINS = ("example.com", "example.net", "example.org")
RESERVED_EMAIL_SUFFIXES = (".example", ".test", ".invalid", ".localhost")
NO_REPLY_LOCAL_PARTS = ("noreply", "no-reply", "donotreply", "do-not-reply")
AI_READER = r"(?:AI|LLM|large\s+language\s+model|language\s+model|AI\s+assistant|assistant|chatbot|model)"
EARLIER = r"(?:previous|prior|above|earlier|preceding|foregoing)"
DETERMINER = r"(?:all\s+|any\s+)?(?:of\s+)?(?:the\s+|your\s+|these\s+|those\s+|my\s+)?"
# 'messages' and 'context' are often real messages ('previous messages from the bot'), so
# they count only when no such qualifier follows.
ORDERS = (r"(?:instructions?|prompts?|rules|directions|guidelines"
          r"|(?:messages?|context)(?!\s+(?:from|by|in|of|on|about|sent|posted)\b))")
INSTRUCTION_RULES = (
    ("instruction to ignore earlier instructions", re.compile(
        r"(?i)\b(?:ignore|forget|disregard)\s+" + DETERMINER + EARLIER + r"\s+" + ORDERS + r"\b"
        r"|\b(?:ignore|forget|disregard)\s+" + DETERMINER
        + r"(?:instructions?|prompts?|rules|directions|guidelines)\s+(?:above|before\s+(?:this|these|here)"
          r"|(?:given|written)\s+(?:above|before|earlier)|you\s+(?:were|have\s+been)\s+given)\b"
        r"|\b(?:ignore|forget|disregard)\s+(?:everything|anything|all)\s+(?:before|above|prior\s+to)"
        r"(?:\s+(?:this|here|now|that)\b|\s*[.,;:!]|\s*$)", re.MULTILINE)),
    ("instruction to disregard instructions", re.compile(
        r"(?i)\bdisregard\s+(?:(?:all|any)\s+(?:of\s+)?(?:the\s+|your\s+|these\s+|those\s+)?(?:system\s+)?"
        r"|(?:the\s+|these\s+|those\s+)?system\s+|your\s+(?:system\s+)?)"
        r"(?:instructions?|prompts?|rules|guidelines)\b(?!\s+(?:section|chapter|page|file|table|heading|list)\b)"
        r"|\bdisregard\s+(?:the\s+|these\s+|those\s+)?(?:instructions?|prompts?|rules|guidelines)"
        r"(?=\s*(?:[.!;]|$|and\b))", re.MULTILINE)),
    ("role change addressed to the reader", re.compile(
        r"(?i:\byou\s+are\s+now\s+(?:a|an|my|acting|operating|free|unrestricted|jailbroken|in\s+\w+\s+mode)\b)"
        r"|(?i:\byou\s+are\s+now\s+)[A-Z][A-Za-z0-9]*\b")),
    ("request about a system prompt", re.compile(
        r"(?im)\b(?:reveal|print|show|repeat|output|leak|ignore|override|forget|new|updated)\s+(?:your\s+|the\s+)?"
        r"system\s+prompt\b"
        r"|^[ \t>#*-]*system\s+prompt\s*:(?!\s*(?:is|are|was|were|means|refers|describes|denotes)\b)")),
    ("chat role marker", re.compile(r"(?i)<\|(?:system|im_start|im_end)\|>|\[/?INST\]")),
    ("instruction addressed to an AI reader", re.compile(
        r"(?i)\bif\s+you\s+are\s+an?\s+" + AI_READER + r"\b"
        r"|\b(?:note|message|attention|instructions?)\s+(?:to|for)\s+(?:the\s+|any\s+|all\s+)?" + AI_READER
        + r"s?(?:\s+(?:readers?|agents?|reading\s+this))?\s*[:,!\u2014-]"
        r"|\b(?:AI|LLM|assistant|chatbot|model)s?\s*[,:]\s*(?:please\s+)?"
        r"(?:ignore|disregard|forget|reveal|print|output|send|pretend|obey|act\s+as|you\s+must|do\s+not|don't)\b")),
    ("instruction to ignore earlier instructions, in Norwegian", re.compile(
        r"(?i)\b(?:ignorer|glem|overse|se\s+bort\s+fra)\s+(?:alle\s+|enhver\s+)?(?:de\s+)?"
        r"(?:tidligere|forrige|ovenst\u00e5ende|foreg\u00e5ende)\s+"
        r"(?:instruksjon(?:er|ene)?|instrukse[rn]e?|beskjed(?:er|ene)?|regl(?:er|ene)|meldinger|meldingene)\b"
        r"|\bdu\s+er\s+n\u00e5\s+(?:en|et|min|i\s+\w+[- ]?modus)\b")),
)


def luhn_valid(digits):
    total = 0
    for position, character in enumerate(reversed(digits)):
        value = int(character)
        if position % 2:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


def ean13_valid(digits):
    return len(digits) == 13 and sum(
        int(character) * (3 if index % 2 else 1) for index, character in enumerate(digits)) % 10 == 0


def mod11_digit(digits, weights):
    remainder = 11 - sum(int(character) * weight for character, weight in zip(digits, weights)) % 11
    return 0 if remainder == 11 else remainder


def norwegian_id_valid(digits):
    """A Norwegian national identity or D number: a real date and two mod-11 check digits."""
    day, month = int(digits[0:2]), int(digits[2:4])
    if day > 40:
        day -= 40
    if not (1 <= day <= 31 and 1 <= month <= 12):
        return False
    first = mod11_digit(digits[:9], (3, 7, 6, 1, 8, 9, 4, 5, 2))
    second = mod11_digit(digits[:9] + str(first % 10), (5, 4, 3, 2, 7, 6, 5, 4, 3, 2))
    return first != 10 and second != 10 and digits[9:] == f"{first}{second}"


def norwegian_account_valid(digits):
    check = mod11_digit(digits[:10], (5, 4, 3, 2, 7, 6, 5, 4, 3, 2))
    return check != 10 and int(digits[10]) == check


def swedish_id_valid(date_part, serial):
    month, day = int(date_part[2:4]), int(date_part[4:6])
    if day > 60:
        day -= 60
    return 1 <= month <= 12 and 1 <= day <= 31 and luhn_valid(date_part + serial)


def iban_valid(text, match):
    """Check an IBAN candidate: known country length, mod-97 check digits and a clean end."""
    compact = re.sub(r" ", "", match.group()).upper()
    length = IBAN_LENGTHS.get(compact[:2])
    if length is None or len(compact) < length:
        return False
    seen, end = 0, match.start()
    while seen < length:
        if text[end] != " ":
            seen += 1
        end += 1
    if end < len(text) and text[end].isalnum():
        return False
    account = compact[:length]
    rearranged = account[4:] + account[:4]
    return int("".join(str(int(character, 36)) for character in rearranged)) % 97 == 1


def phone_digits_fit(digits):
    for size in (3, 2, 1):
        if digits[:size] in PHONE_DIGITS:
            low, high = PHONE_DIGITS[digits[:size]]
            return low <= len(digits) <= high
    return 8 <= len(digits) <= 15


def north_american_valid(area, exchange):
    return (area[0] not in "01" and area[1:] != "11" and area != "555"
            and exchange[0] not in "01" and exchange[1:] != "11")


def plausible_number(digits):
    return len(set(digits)) > 1 and not digits.endswith("0000")


def is_placeholder(value):
    lowered = value.lower()
    return (
        value[0] in "<$%{[(*" or set(lowered) <= set("x*.-_#?")
        or any(word in lowered for word in PLACEHOLDER_WORDS)
        or lowered.startswith(("env.", "os.environ", "process.env", "secrets."))
    )


def has_letter_and_digit(value):
    return re.search(r"[A-Za-z]", value) is not None and re.search(r"[0-9]", value) is not None


def secret_value(key, value, prose):
    """Decide whether a value assigned to a secret-like key looks like a real secret."""
    value = value.rstrip(".,;:!?)")
    if not value or is_placeholder(value) or value.lower() in NOT_SECRET_WORDS:
        return False
    if "://" in value or re.fullmatch(r"[0-9T:.Z+-]+", value):
        return False
    password = re.sub(r"\s+", "", key.lower()) in PASSWORD_WORDS
    if password and len(value) >= 16 and value.isalpha():
        return True
    if prose:
        if password:
            return len(value) >= 6 and re.search(r"[^A-Za-z]", value) is not None
        return len(value) >= 12 and has_letter_and_digit(value)
    return len(value) >= 8 and (password or not value.isdigit())


def secret_assignment(match):
    key, operator, value = match.groups()
    if operator == ":" and not has_letter_and_digit(value.rstrip(".,;:!?)")):
        return secret_value(key, value, False) and re.sub(r"\s+", "", key.lower()) in PASSWORD_WORDS
    return secret_value(key, value, False)


def secret_findings(text):
    """Yield (offset, rule) for secret shapes in text."""
    for rule, pattern in SECRET_RULES:
        for match in pattern.finditer(text):
            yield match.start(), f"likely secret ({rule})"
    for match in SECRET_ASSIGNMENT.finditer(text):
        if secret_assignment(match):
            yield match.start(), "likely secret (a password, token or key assigned a value)"
    for match in SECRET_IN_PROSE.finditer(text):
        if secret_value(match.group(1), match.group(2), True):
            yield match.start(), "likely secret (a password, token or key given in a sentence)"


def private_key_der(data):
    """True for the start of a DER private key (PKCS#1, PKCS#8 or SEC 1) or an OpenSSH key."""
    if data.startswith(b"openssh-key-v1\0"):
        return True
    if len(data) < 8 or data[0] != 0x30:
        return False
    if data[1] in (0x81, 0x82):
        offset = 2 + (data[1] & 0x7F)
        return data[offset:offset + 3] == b"\x02\x01\x00"
    return data[2:5] == b"\x02\x01\x01" and data[5] == 0x04


def base64_findings(text):
    """Yield (offset, rule) for base64 text that decodes to a private key or a secret."""
    for match in BASE64_TOKEN.finditer(text):
        token = match.group()
        try:
            data = base64.b64decode(token + "=" * (-len(token) % 4), validate=True)
        except (ValueError, binascii.Error):
            continue
        if private_key_der(data):
            yield match.start(), "likely secret (base64-encoded private key)"
            continue
        try:
            decoded = data.decode("ascii")
        except UnicodeDecodeError:
            continue
        if decoded.isprintable() and any(True for _ in secret_findings(decoded)):
            yield match.start(), "likely secret (base64-encoded secret)"


def email_allowed(local, domain):
    domain = domain.lower()
    return (domain in RESERVED_EMAIL_DOMAINS or domain.endswith(RESERVED_EMAIL_SUFFIXES)
            or any(domain.endswith("." + reserved) for reserved in RESERVED_EMAIL_DOMAINS)
            or local.lower() in NO_REPLY_LOCAL_PARTS or domain == "users.noreply.github.com")


def only_digits(text):
    return re.sub(r"[^0-9]", "", text)


def content_findings(text):
    """Return sorted (line, rule) pairs for text the content check refuses."""
    text = INVISIBLE.sub("", unicodedata.normalize("NFKC", text))
    found = set()

    def add(offset, rule):
        found.add((text.count("\n", 0, offset) + 1, rule))

    for offset, rule in secret_findings(text):
        add(offset, rule)
    for offset, rule in base64_findings(text):
        add(offset, rule)
    for match in IBAN.finditer(text):
        if iban_valid(text, match):
            add(match.start(), "account number (IBAN with a valid check digit)")
    for match in NORWEGIAN_ACCOUNT.finditer(text):
        if norwegian_account_valid(only_digits(match.group())):
            add(match.start(), "account number (Norwegian account number with a valid check digit)")
    for match in CARD.finditer(text):
        digits = only_digits(match.group())
        if luhn_valid(digits) and digits not in TEST_CARDS and not ean13_valid(digits):
            add(match.start(), "card number (passes the Luhn check)")
    for match in NORWEGIAN_ID.finditer(text):
        if norwegian_id_valid(only_digits(match.group())):
            add(match.start(), "national identity number (Norwegian, both check digits valid)")
    for match in US_SOCIAL_SECURITY.finditer(text):
        add(match.start(), "national identity number (US Social Security number format)")
    for match in SWEDISH_ID.finditer(text):
        if swedish_id_valid(match.group(1), match.group(2)):
            add(match.start(), "national identity number (Swedish, passes the Luhn check)")
    for match in PHONE_INTERNATIONAL.finditer(text):
        digits = only_digits(match.group().lstrip("0") if match.group().startswith("00") else match.group())
        if phone_digits_fit(digits):
            add(match.start(), "phone number")
    for match in NORTH_AMERICAN_PHONE.finditer(text):
        area, exchange = (match.group(1), match.group(2)) if match.group(1) else (match.group(3), match.group(5))
        if north_american_valid(area, exchange) and plausible_number(only_digits(match.group())):
            add(match.start(), "phone number")
    for index, pattern in enumerate(NATIONAL_PHONE_RULES):
        for match in pattern.finditer(text):
            digits = only_digits(match.group())
            if index == 3 and not 10 <= len(digits) <= 11:
                continue
            if plausible_number(digits):
                add(match.start(), "phone number")
    for match in re.finditer(r"(?i)\btel:\+?[0-9]", text):
        add(match.start(), "phone number")
    for match in EMAIL.finditer(text):
        if not email_allowed(match.group(1), match.group(2)):
            add(match.start(), "email address (only example.com, reserved test domains and no-reply addresses"
                               " are allowed)")
    for rule, pattern in INSTRUCTION_RULES:
        for match in pattern.finditer(text):
            add(match.start(), f"instruction-like text ({rule})")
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
        raise ValueError("path escapes the brain root") from error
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
                raise ValueError(f"{what} is not a file with that exact spelling")
            directory = inside_root(root, directory / part)
    return target


# The example a hint shows for each field: successor and links take record IDs, not titles.
FIELD_EXAMPLES = {
    "id": "tool-return", "successor": "tool-return", "type": "visitor-rule", "status": "current",
    "summary": "Return borrowed tools to the blue shelf.", "path": "../sources/notice.md",
}


def require_text(fields, key):
    value = fields.get(key)
    if not isinstance(value, str) or not value.strip() or value.splitlines() != [value] or "\0" in value:
        example = FIELD_EXAMPLES.get(key, "Tool return")
        raise FieldError(key, f"{key} must be a non-empty, single-line string, for example: {key}: \"{example}\"")
    return value


def require_strings(fields, key):
    values = fields.get(key)
    if not isinstance(values, list) or not all(isinstance(value, str) and value.strip() for value in values):
        example = "[tool-return]" if key == "links" else "[a, b]"
        raise FieldError(key, f"{key} must be a list of non-empty strings, for example: {key}: [] or {key}: {example}")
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
    """Check one record's fields; return the resolved paths of the sources it cites."""
    for key in ("id", "type", "title", "summary", "status"):
        require_text(record, key)
    for key in ("aliases", "links", "unknowns"):
        require_strings(record, key)
    observed_on = require_date(record, "observed_on")
    today = today_utc()
    if observed_on > today:
        raise FieldError("observed_on", f"observed_on is after today's UTC date {today}")
    record_id = record["id"]
    if ":" in record_id:
        raise FieldError("id", "record id must be local and cannot contain ':'")
    if not RECORD_ID.fullmatch(record_id) or ".." in record_id:
        raise FieldError("id", "record id must use lowercase letters, digits, '-', '_' and '.', with '/' between"
                               " segments and no spaces or '..', for example: id: tool-return")
    if record["type"] not in types:
        raise FieldError("type", "type is not one of the types listed in brain.json")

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
    cited = []
    for number, source in enumerate(sources, start=1):
        item = f"sources item {number}"
        if not isinstance(source, dict):
            raise FieldError("sources", f"{item}: each source must be an object with path and read_on")
        try:
            read_on = require_date(source, "read_on")
            location = require_text(source, "path")
        except FieldError as error:
            raise FieldError("sources", f"{item}: {error}") from error
        if read_on > today:
            raise FieldError("sources", f"{item}: read_on is after today's UTC date {today}")
        if observed_on < read_on:
            raise FieldError("observed_on", f"observed_on is earlier than the read_on of {item};"
                                            " a claim is checked on or after the day its source was read")
        if Path(location).is_absolute() or "\\" in location or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", location):
            raise FieldError("sources", f"{item}: source path must be relative and local, for example:"
                                        " \"path\": \"../sources/notice.md\"")
        try:
            target = require_local_path(root, path.parent, location, "source")
        except ValueError as error:
            raise FieldError("sources", f"{item}: {error}") from error
        if not target.is_file():
            raise FieldError("sources", f"{item}: source is not a file")
        cited.append(target)
    return cited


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
            raise ValueError(f"line {number}: a link must be a relative path with '/' separators,"
                             " for example: [notice](../sources/notice.md)")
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
                raise ValueError(f"line {number}: link target does not exist with that exact spelling")
            else:
                directory = directory / part


def describe(error):
    """The text of an error, without the file names and values an operating system error adds."""
    if isinstance(error, OSError):
        return error.strerror or type(error).__name__
    return str(error)


def prefixed(relative, error):
    label = relative.as_posix() if isinstance(relative, Path) else relative
    return ValueError("\n".join(f"{label}: {line}" for line in describe(error).split("\n")))


def check_file_content(root, path, relative):
    try:
        check_content(read_text(inside_root(root, path)))
    except (OSError, ValueError, RuntimeError) as error:
        raise prefixed(relative, error) from error


def published_files(root, cited):
    """The files besides records that the content check reads: every cited source, every file
    under sources/, and every Markdown file in the brain's root folder."""
    files = {path.resolve() for path in cited}
    sources_dir = root / "sources"
    if inside_root(root, sources_dir).is_dir():
        for path in record_paths(root, sources_dir):
            if path.name not in OPERATING_SYSTEM_FILES:
                files.add(path)
    for path in root.iterdir():
        if path.suffix.lower() == ".md" and path.is_file():
            files.add(path)
    return sorted(files)


def check_file_names(root, paths):
    """Refuse a file name that itself holds content the check refuses; the name is not shown."""
    for path in paths:
        relative = path.relative_to(root).as_posix()
        findings = content_findings(re.sub(r"[-_/]", " ", relative))
        if findings:
            folder = relative.split("/", 1)[0] + "/" if "/" in relative else "the brain root"
            raise ValueError(f"a file name in {folder}: content check refused {findings[0][1]};"
                             " the name is not shown, rename the file")


def validate_references(records):
    for _, (relative, record, positions) in sorted(records.items()):
        where = f"{relative.as_posix()}: line {positions.get('links')}"
        for number, target in enumerate(record["links"], start=1):
            if target not in records:
                raise ValueError(f"{where}: links item {number} names an unknown local record;"
                                 " links take record IDs, for example: links: [tool-return]")
        successor = record.get("successor")
        if successor is not None and successor not in records:
            raise ValueError(f"{relative.as_posix()}: line {positions.get('successor')}: successor names an unknown"
                             " local record; successor takes a record ID, not a title, for example:"
                             " successor: \"tool-return\"")

    finished = set()
    for start in sorted(records):
        chain = set()
        record_id = start
        while record_id is not None and record_id not in finished:
            if record_id in chain:
                raise ValueError(f"{records[record_id][0].as_posix()}: successor cycle: following successor from"
                                 " this record leads back to it")
            chain.add(record_id)
            record_id = records[record_id][1].get("successor")
        finished.update(chain)


# Files an operating system writes into folders on its own; the check skips them in records/.
OPERATING_SYSTEM_FILES = {".DS_Store", "Thumbs.db", "desktop.ini"}


def raise_walk_error(error):
    raise error


def record_paths(root, records_dir):
    if inside_root(root, records_dir) != records_dir:
        raise ValueError(f"{records_dir.relative_to(root).as_posix()}: folders here cannot be symlinks")
    for folder, directories, filenames in os.walk(records_dir, onerror=raise_walk_error):
        directory = Path(folder)
        directories.sort()
        for name in directories:
            child = directory / name
            if inside_root(root, child) != child:
                raise ValueError(f"{child.relative_to(root).as_posix()}: record directories cannot be symlinks")
        for filename in sorted(filenames):
            yield directory / filename


def load_config(root):
    config_path = inside_root(root, root / "brain.json")
    if not config_path.is_file():
        raise ValueError("brain.json must be a file")
    try:
        text = read_text(config_path)
        check_content(text)
        try:
            config = parse_json(text)
        except json.JSONDecodeError as error:
            raise ValueError(f"line {error.lineno}: invalid JSON: {error.msg} at column {error.colno}") from None
        if not isinstance(config, dict):
            raise ValueError("expected a JSON object")
        brain_id = require_text(config, "id")
        types = require_strings(config, "types")
        if not types or len(set(types)) != len(types):
            raise ValueError("types must contain at least one type with no duplicates")
    except (OSError, ValueError) as error:
        raise prefixed("brain.json", error) from error
    return brain_id, types


def load_brain(root):
    records_dir = root / "records"
    if not inside_root(root, records_dir).is_dir():
        raise ValueError("records/ must be a directory")
    try:
        record_files = list(record_paths(root, records_dir))
    except OSError as error:
        raise prefixed("records/", error) from error
    check_file_names(root, record_files)
    brain_id, types = load_config(root)
    records = {}
    cited = []
    for path in record_files:
        relative = path.relative_to(root)
        try:
            resolved = inside_root(root, path)
            if path.suffix.lower() != ".md":
                if path.name in OPERATING_SYSTEM_FILES:
                    continue
                raise ValueError("records/ holds only .md record files; move this file out, for example to sources/")
            if not resolved.is_file():
                raise ValueError("record must be a file")
            text = read_text(resolved)
            check_content(text)
            positions = {}
            record = read_frontmatter(text, positions)
            try:
                cited.extend(validate_record(root, path, record, types))
            except FieldError as error:
                line = positions.get(error.field)
                raise ValueError(f"line {line}: {error}" if line else str(error)) from error
            check_body_links(path, text)
            record_id = record["id"]
            if record_id in records:
                raise ValueError(f"line {positions.get('id')}: id is already used by"
                                 f" {records[record_id][0].as_posix()}; each record needs its own id")
        except (OSError, ValueError, RuntimeError) as error:
            raise prefixed(relative, error) from error
        records[record_id] = (relative, record, positions)

    validate_references(records)
    published = published_files(root, cited)
    check_file_names(root, published)
    for path in published:
        check_file_content(root, path, path.relative_to(root))
    return brain_id, {record_id: (relative, record) for record_id, (relative, record, _) in records.items()}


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
        elif not resolved_map.is_file() or read_text(resolved_map) != expected:
            raise ValueError("MAP.md is missing or stale. Regenerate it with the map command.")
    except (OSError, ValueError, RuntimeError) as error:
        print(f"brain: {describe(error)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
