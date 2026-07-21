#!/usr/bin/env python3
"""
Rename files/folders replacing ':' with '-' and update wiki-links [[...]] accordingly.
Creates a new folder 'renamed_bible' alongside 'organized_bible' (does not modify original).
Generates index.md files inside each book folder in renamed_bible.
Writes a convert.log with a brief summary.

Run from repo root.
"""
import shutil
import os
import re
from pathlib import Path
from typing import Dict

ROOT = Path('.').resolve()
SRC = ROOT / 'organized_bible'
DST = ROOT / 'renamed_bible'
LOG = ROOT / 'scripts' / 'convert.log'
MD_EXT = '.md'

if not SRC.exists():
    raise SystemExit("organized_bible directory not found at expected path.")

# Helper: create safe name by replacing ':' with '-'
def safe_name(name: str) -> str:
    return name.replace(':', '-')

# Step 1: copy tree (preserve files) into renamed_bible but with sanitized names
if DST.exists():
    print("Removing existing renamed_bible...")
    shutil.rmtree(DST)
print("Copying and renaming files...")
for root, dirs, files in os.walk(SRC):
    rel_root = Path(root).relative_to(SRC)
    # transform each component of rel_root
    new_rel_parts = [safe_name(p) for p in rel_root.parts]
    new_dir = DST.joinpath(*new_rel_parts) if new_rel_parts else DST
    new_dir.mkdir(parents=True, exist_ok=True)
    # copy files into new_dir, renaming file names if needed
    for f in files:
        src_f = Path(root) / f
        new_fname = safe_name(f)
        dst_f = new_dir / new_fname
        shutil.copy2(src_f, dst_f)

# Step 2: Build mapping old_rel -> new_rel for files and folders (used for link updates)
print("Building rename mapping...")
mapping: Dict[str, str] = {}
for src_path in SRC.rglob('*'):
    rel = src_path.relative_to(SRC)
    new_rel = Path(*[safe_name(p) for p in rel.parts])
    mapping[str(rel).replace(os.sep, '/')] = str(new_rel).replace(os.sep, '/')

# Step 3: Update wiki-links inside .md files in renamed_bible
# Only update text inside [[...]]; preserve verse references like "Genesis 1:1" outside of [[...]]
wiki_link_re = re.compile(r'\[\[([^\]]+)\]\]')


def map_link_target(target: str) -> str:
    # handle alias: "target|alias"
    if '|' in target:
        t, a = target.split('|', 1)
        t_s = t.strip()
        # If t_s is a path that matches a mapping key, replace
        if t_s in mapping:
            return f"{mapping[t_s]}|{a}"
        # Also try filename-only matches (e.g., "Genesis ch-1.md")
        if t_s in mapping.values():
            return f"{t_s}|{a}"
        return target
    else:
        t_s = target.strip()
        if t_s in mapping:
            return mapping[t_s]
        if t_s in mapping.values():
            return t_s
        return target

print("Updating wiki-links inside Markdown files...")
updated_files = 0
for md in DST.rglob('*.md'):
    text = md.read_text(encoding='utf-8')
    new_text_parts = []
    last = 0
    for m in wiki_link_re.finditer(text):
        new_text_parts.append(text[last:m.start()])
        inner = m.group(1)
        new_inner = inner
        # Try to map by direct relative path key or by trimmed key
        candidate = inner.strip()
        # Many links in the source use format like: "Genesis ch: 1.md" or "Exodus ch: 1.md"
        # We'll attempt an exact match in mapping; if not found, also try decoding file-like matches:
        mapped = None
        # Try various matching strategies:
        if candidate in mapping:
            mapped = mapping[candidate]
        else:
            # Try matching basename-only
            cand_basename = Path(candidate).name
            for k, v in mapping.items():
                if Path(k).name == cand_basename:
                    mapped = v
                    break
        if mapped:
            # preserve alias if present
            if '|' in inner:
                # split earlier handled in map_link_target; reuse it
                new_inner = map_link_target(inner)
            else:
                new_inner = mapped
            new_text_parts.append(f'[[{new_inner}]]')
        else:
            new_text_parts.append(m.group(0))
        last = m.end()
    new_text_parts.append(text[last:])
    new_text = ''.join(new_text_parts)
    if new_text != text:
        md.write_text(new_text, encoding='utf-8')
        updated_files += 1

# Step 4: Generate index.md per book in renamed_bible (book folders are top-level children of renamed_bible)
print("Generating index.md per book...")
for book_dir in sorted([p for p in DST.iterdir() if p.is_dir()]):
    index_lines = [f"# {book_dir.name}", "", "Chapters:", ""]
    chapters = sorted([p for p in book_dir.iterdir() if p.is_file() and p.suffix == MD_EXT], key=lambda p: p.name)
    for ch in chapters:
        rel = ch.relative_to(DST)
        # Use relative link from the book folder
        link = f"./{ch.name}"
        index_lines.append(f"- [{ch.stem}]({link})")
    index_text = '\n'.join(index_lines) + '\n'
    (book_dir / 'index.md').write_text(index_text, encoding='utf-8')

# Step 5: Write log
os.makedirs(LOG.parent, exist_ok=True)
with LOG.open('w', encoding='utf-8') as f:
    f.write(f"Copied organized_bible -> renamed_bible (colons replaced with '-')\n")
    f.write(f"Total mapping entries: {len(mapping)}\n")
    f.write(f"Markdown files updated: {updated_files}\n")
print("Conversion complete. See scripts/convert.log for summary.")
