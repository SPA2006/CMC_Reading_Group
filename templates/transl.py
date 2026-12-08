#!/usr/bin/env python3
"""Extract links from seminar YAML (or Markdown YAML frontmatter) into a plain-line .md file."""

import argparse
import re
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

URL_LINE_RE = re.compile(
    r"""^\s*(?:-\s*)?url:\s*['"]?(https?://[^\s'"#]+)['"]?\s*$""",
    re.MULTILINE,
)


def extract_yaml_block(raw_text: str) -> str:
    """Return YAML frontmatter if present in a Markdown file, otherwise the full text."""
    stripped = raw_text.lstrip()
    if stripped.startswith("---"):
        parts = stripped.split("---", 2)
        if len(parts) >= 3:
            return parts[1]
    return raw_text


def extract_links_from_text(raw_text: str, include_all_urls: bool = False) -> list[str]:
    """Extract ordered, deduplicated HTTP(S) links from primary_paper and sources."""
    yaml_text = extract_yaml_block(raw_text)
    urls: list[str] = []

    def add(value: object) -> None:
        if isinstance(value, str):
            cleaned = value.strip()
            if cleaned.startswith(("http://", "https://")):
                urls.append(cleaned)

    if yaml is not None:
        data = yaml.safe_load(yaml_text) or {}
        if not include_all_urls:
            primary = data.get("primary_paper")
            if isinstance(primary, dict):
                add(primary.get("url"))
            elif isinstance(primary, list):
                for item in primary:
                    if isinstance(item, dict):
                        add(item.get("url"))

            for src in data.get("sources") or []:
                if isinstance(src, dict):
                    add(src.get("url"))
        else:
            def walk(node: object) -> None:
                if isinstance(node, dict):
                    for val in node.values():
                        walk(val)
                elif isinstance(node, list):
                    for item in node:
                        walk(item)
                else:
                    add(node)

            walk(data)
    else:
        for match in URL_LINE_RE.finditer(yaml_text):
            add(match.group(1))

    return list(dict.fromkeys(urls))


def collect_files(target: Path) -> list[Path]:
    """Accept a single file or a seminar directory containing .yaml/.yml/.md files."""
    if target.is_file():
        return [target]
    if target.is_dir():
        return sorted(
            p for p in target.iterdir()
            if p.is_file() and p.suffix.lower() in {".yaml", ".yml", ".md"}
        )
    raise FileNotFoundError(f"Path not found: {target}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Write all links from seminar YAML into a newline-separated .md file."
    )
    parser.add_argument(
        "input",
        type=Path,
        help="Path to a .yaml/.md topic file or a seminar folder.",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="Output .md file path (defaults to <input-stem>-links.md).",
    )
    parser.add_argument(
        "--all-urls",
        action="store_true",
        help="Also include URLs outside primary_paper and sources (e.g., remote slides).",
    )
    args = parser.parse_args()

    files = collect_files(args.input)
    all_links: list[str] = []
    for file_path in files:
        raw = file_path.read_text(encoding="utf-8")
        all_links.extend(extract_links_from_text(raw, include_all_urls=args.all_urls))

    unique_links = list(dict.fromkeys(all_links))
    output_path = args.output or args.input.with_name(f"{args.input.stem}-links.md")
    output_path.write_text("\n".join(unique_links) + ("\n" if unique_links else ""), encoding="utf-8")
    print(f"Wrote {len(unique_links)} links to {output_path}")


if __name__ == "__main__":
    main()

