"""Read declarations and references in .proto sources, without invoking protoc."""

import re
from dataclasses import dataclass, field

_TOKEN = re.compile(
    r"""\s+|//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[.\w]+|.""",
    re.DOTALL,
)
SCALARS = {
    "double",
    "float",
    "int32",
    "int64",
    "uint32",
    "uint64",
    "sint32",
    "sint64",
    "fixed32",
    "fixed64",
    "sfixed32",
    "sfixed64",
    "bool",
    "string",
    "bytes",
}


@dataclass
class Declaration:
    kind: str
    name: str
    line: int
    owner: str = ""
    types: tuple[str, ...] = ()
    number: int | None = None


@dataclass
class File:
    package: str = ""
    imports: list[tuple[str, int, bool]] = field(default_factory=list)
    declarations: list[Declaration] = field(default_factory=list)
    gaps: list[int] = field(default_factory=list)


def parse(text: str) -> File:
    """Scan statements by scope so comments, options and nested blocks cannot declare fields."""
    result = File()
    tokens = []
    line = 1
    for match in _TOKEN.finditer(text):
        token = match[0]
        if not token.isspace() and not token.startswith(("//", "/*")):
            tokens.append((token, line))
        line += token.count("\n")
    for i, (token, _) in enumerate(tokens[:-1]):
        if token == "package":
            result.package = tokens[i + 1][0]
            break

    stack = [("file", result.package)]
    words = []
    depth = 0
    for token, line in tokens:
        if depth:
            depth += (token == "{") - (token == "}")
            continue
        if token == "}":
            if words or len(stack) == 1:
                result.gaps.append(line)
            words = []
            if len(stack) > 1:
                stack.pop()
            continue
        if token not in (";", "{"):
            if not words:
                start = line
            words.append(token)
            continue
        if not words:
            if token == "{":
                result.gaps.append(line)
                depth = 1
            continue
        statement = " ".join(words)
        head = words[0]
        scope, owner = stack[-1]
        words = []
        prefix = owner + "." if owner else ""
        if token == "{":
            if re.fullmatch(r"(message|enum|service) \w+", statement):
                name = prefix + statement.split()[1]
                parent = owner if scope == "message" else ""
                result.declarations.append(Declaration(head, name, start, parent))
                stack.append((head, name))
                continue
            if head == "oneof":
                stack.append(("message", owner))
                continue
            depth = 1
        if (
            head in ("syntax", "edition", "package", "reserved", "option")
            or scope == "enum"
        ):
            continue
        if head == "import":
            match = re.fullmatch(
                r"""import (?:(public|weak) )?["']([^"']+)["']""", statement
            )
            if match:
                result.imports.append((match[2], start, match[1] == "public"))
                continue
        if scope == "service":
            match = re.fullmatch(
                r"rpc (\w+) \( (?:stream )?([.\w]+) \) returns \( (?:stream )?([.\w]+) \)",
                statement,
            )
            if match:
                result.declarations.append(
                    Declaration(
                        "rpc", prefix + match[1], start, owner, (match[2], match[3])
                    )
                )
                continue
        if scope == "message":
            match = re.fullmatch(
                r"(?:(?:repeated|optional|required) )?(?:map < \w+ , ([.\w]+) >|([.\w]+)) (\w+) = (\d+)(?: \[ .* \])?",
                statement,
            )
            if match:
                result.declarations.append(
                    Declaration(
                        "field",
                        prefix + match[3],
                        start,
                        owner,
                        (match[1] or match[2],),
                        int(match[4]),
                    )
                )
                continue
        result.gaps.append(start)
    if words or len(stack) != 1 or depth:
        result.gaps.append(line)
    return result
