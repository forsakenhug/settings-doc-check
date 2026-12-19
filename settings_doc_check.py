"""Read-only name comparison for simple Pydantic Settings declarations."""
import argparse
import ast
import json
import re
from pathlib import Path

NAME = r"[A-Za-z_][A-Za-z0-9_]*"


def settings_names(source, class_name):
    module = ast.parse(source)
    matches = [node for node in module.body
               if isinstance(node, ast.ClassDef) and node.name == class_name]
    if len(matches) != 1 or [ast.unparse(base) for base in matches[0].bases] != ["BaseSettings"]:
        raise ValueError("expected one top-level class inheriting directly from BaseSettings")
    body = matches[0].body
    config = [node.value for node in body if isinstance(node, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "model_config" for t in node.targets)]
    prefix = ""
    if config:
        if (len(config) != 1 or not isinstance(config[0], ast.Call) or
                ast.unparse(config[0].func) != "SettingsConfigDict" or config[0].args):
            raise ValueError("expected literal SettingsConfigDict keyword configuration")
        for kw in config[0].keywords:
            if kw.arg not in {"env_prefix", "env_file", "extra", "case_sensitive"}:
                raise ValueError("unsupported SettingsConfigDict keyword")
            value = ast.literal_eval(kw.value)
            if kw.arg == "env_prefix":
                if not isinstance(value, str) or (value and re.fullmatch(NAME, value) is None):
                    raise ValueError("invalid env_prefix")
                prefix = value
            if kw.arg == "case_sensitive" and value is not False:
                raise ValueError("case_sensitive settings are outside this check")
    fields = set()
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "settings_customise_sources":
            raise ValueError("custom settings sources are outside this check")
        if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
            continue
        name = node.target.id
        if name.startswith("_"):
            continue
        annotation = node.annotation
        head = annotation.value if isinstance(annotation, ast.Subscript) else annotation
        tail = ast.unparse(head).split(".")[-1]
        if tail == "ClassVar":
            continue
        if tail == "Annotated" or name == "model_config" or isinstance(annotation, ast.Constant):
            raise ValueError("use ordinary annotated fields and keyword model_config")
        if isinstance(node.value, ast.Call) and ast.unparse(node.value.func).split(".")[-1] == "Field":
            if any(kw.arg in {None, "alias", "validation_alias"} for kw in node.value.keywords):
                raise ValueError("field aliases are outside this check")
        fields.add(prefix + name.upper())
    if not fields:
        raise ValueError("no auditable settings fields")
    return prefix, fields


def table_names(markdown, heading):
    level = None
    sections = 0
    fence = None
    names = set()
    for line in markdown.splitlines():
        line = line.strip()
        marker = re.match(r"`{3,}|~{3,}", line)
        if fence:
            if marker and marker[0][0] == fence[0] and len(marker[0]) >= len(fence) and line == marker[0]:
                fence = None
            continue
        if marker:
            fence = marker[0]
            continue
        title = re.fullmatch(r"(#{1,6})\s+(.+?)\s*#*", line)
        if title:
            if level is not None and len(title[1]) <= level:
                level = None
            if title[2].casefold() == heading.casefold():
                level = len(title[1])
                sections += 1
            continue
        row = re.match(rf"^\|\s*(?:`({NAME})`|({NAME}))\s*\|", line)
        if level is not None and row:
            names.add(row[1] or row[2])
    if sections != 1:
        raise ValueError("expected exactly one selected Markdown heading")
    return names


def compare(source, sample, docs, class_name="Settings", heading="Configuration"):
    prefix, expected = settings_names(source, class_name)
    dotenv = set(re.findall(rf"^\s*(?:export[ \t]+)?({NAME})[ \t]*=", sample, re.M))
    from_readme = table_names(docs, heading)
    result = {}
    for label, observed in (("env_example", dotenv), ("readme", from_readme)):
        relevant = {name for name in observed if name == name.upper() and name.startswith(prefix)}
        result[label] = {"missing": sorted(expected - relevant), "extra": sorted(relevant - expected)}
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("sample", type=Path)
    cli.add_argument("readme", type=Path)
    cli.add_argument("--class-name", default="Settings")
    cli.add_argument("--heading", default="Configuration")
    args = cli.parse_args()
    try:
        files = [path.read_text(encoding="utf-8-sig") for path in (args.source, args.sample, args.readme)]
        result = compare(*files, args.class_name, args.heading)
    except SyntaxError:
        cli.exit(2, "Cannot parse the settings source as Python.\n")
    except (OSError, ValueError) as exc:
        cli.exit(2, f"Cannot check configuration: {exc}\n")
    print(json.dumps(result, indent=2))
    return int(any(names for group in result.values() for names in group.values()))


if __name__ == "__main__":
    raise SystemExit(main())
