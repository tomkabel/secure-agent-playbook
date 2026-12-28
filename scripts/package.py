#!/usr/bin/env python3
"""Build the release archives.

    package.py skills    one zip per skill in dist/skills/, for upload at
                         https://claude.ai/admin-settings/skills (at most 200
                         files per zip)
    package.py plugins   one zip per plugin in dist/plugins/, with the plugin
                         folder as the zip root

A skill zip holds SKILL.md, the skill's own files, every play, reference file
and template reachable from them, and the data sets they cite, at the same
paths relative to the plugin. Links are rewritten to match.
"""
import base64
import json
import posixpath
import re
import shutil
import sys
import zipfile
import zlib
from bisect import bisect_right
from hashlib import sha256
from html import escape
from pathlib import Path
from urllib.parse import quote, unquote

import refs

LIMIT = 200
LICENSES = ("LICENSE.md", "THIRD_PARTY_NOTICES.md")
SKIP_NAMES = {"CLAUDE.md", ".DS_Store"}
INLINE_COMMENT = b"sap-inline-paths-v1\n"
MASTG_SOURCE = re.compile(r"^upstream_path:\s*(\S+)", re.M)
MASTG_TEST_ID = re.compile(r"MASTG-TEST-\d+")
MASTG_UNBUNDLED_IMAGES = "Images/Chapters/"
MASTG_URL = "https://github.com/OWASP/mastg/blob/{tag}/{path}"
MASTG_RAW_URL = "https://raw.githubusercontent.com/OWASP/mastg/{tag}/{path}"


class PackagingError(Exception):
    pass


def write_zip(path, entries, *, comments=None):
    """Write {archive name: bytes} with fixed order, dates and modes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        if comments is not None:
            archive.comment = inline_path_index(comments)
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            if comments and name in comments:
                info.comment = comments[name]
            archive.writestr(info, entries[name])


def shipped_files(folder):
    for path in refs.walk_files(folder):
        if path.name not in SKIP_NAMES and "__pycache__" not in path.parts:
            yield path


def check_contained(plugin, skill=None):
    """No file that can be packaged may resolve outside its plugin."""
    folders = [plugin / n for n in ("templates", "data", "plays", "references")]
    for folder in folders + ([skill] if skill else []):
        for path in refs.walk_files(folder):
            if not refs.inside(path, plugin):
                raise PackagingError(f"{path} resolves outside {plugin}")


def zip_path(source, plugin, skill):
    """Where a file of the plugin goes in the skill's zip."""
    if source.is_relative_to(skill):
        return source.relative_to(skill).as_posix()
    relative = source.relative_to(plugin).as_posix()
    if relative.startswith("skills/"):
        raise PackagingError(f"{source} belongs to another skill; a zip cannot reach it")
    return relative


def document_relative(ref):
    return ref.target.startswith(("../", "./", refs.ROOT_VAR))


def data_path_is_implicit(ref):
    return ref.kind == "path" and not document_relative(ref)


def collect(plugin, skill, *, masvs_selectors=()):
    """Return {path in zip: source file} for everything the skill reaches."""
    staged, datasets, expanded = {}, {}, {}
    direct, provisional_docs, provisional_datasets = set(), set(), set()
    queue, enqueued, deferred = [], set(), []

    def stage(source, *, discover=True, provisional=False):
        try:
            name = zip_path(source, plugin, skill)
            if staged.setdefault(name, source) != source:
                raise PackagingError(f"{source} and {staged[name]} both map to {name}")
        except PackagingError as error:
            if not provisional:
                raise
            deferred.append(error)
            return
        if provisional:
            provisional_docs.add(source)
        if discover:
            enqueue(source)

    def enqueue(source):
        if source.suffix == ".md" and source not in enqueued:
            queue.append(source)
            enqueued.add(source)

    stage(skill / "SKILL.md")
    for path in shipped_files(skill):
        stage(path)

    index = 0
    selectors = set(masvs_selectors)
    selection_applies = False
    scanned_unselected_mastg = False
    while True:
        batch_end = len(queue)
        while index < batch_end:
            doc = queue[index]
            index += 1
            bundled_data = doc.is_relative_to(plugin / "data")
            unselected = not selection_applies and doc.is_relative_to(plugin / "data" / "mastg")
            scanned_unselected_mastg |= unselected
            provisional = unselected or doc in provisional_docs
            try:
                text = doc.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as cause:
                error = PackagingError(f"{doc}: {cause}")
                if not provisional:
                    raise error from cause
                deferred.append(error)
                continue
            for ref in refs.find_refs(text, doc=doc, plugin=plugin):
                if ref.target.startswith("#") or (bundled_data and data_path_is_implicit(ref)):
                    continue
                target = refs.resolve(doc, plugin, ref)
                if target == doc:
                    continue
                invalid = not refs.valid_path(target)
                outside = not target.is_relative_to(plugin) or not refs.inside(target, plugin)
                if invalid or outside or not target.exists():
                    if bundled_data and not invalid:
                        continue  # Vendored cross-repository links are handled during rewrite.
                    problem = "has an invalid destination" if invalid else f"is {'outside' if outside else 'not in'} {plugin}"
                    error = PackagingError(f"{doc}:{ref.line}: {ref.target} {problem}")
                    if not provisional:
                        raise error
                    deferred.append(error)
                    continue
                parts = target.relative_to(plugin).parts
                if parts[:1] == ("data",):
                    if len(parts) > 1:
                        datasets[parts[1]] = target.is_dir() or datasets.get(parts[1], False)
                        if provisional:
                            provisional_datasets.add(parts[1])
                    if target.is_file():
                        direct.add(target)
                        stage(target, discover=False, provisional=provisional)
                elif target.is_file():
                    stage(target, provisional=provisional)
                elif parts and parts[0] in ("plays", "templates", "references"):
                    for path in shipped_files(target):
                        stage(path, provisional=provisional)
        for name in sorted(datasets.keys() - expanded.keys()):
            folder = plugin / "data" / name
            provisional = name in provisional_datasets
            if folder.is_file():
                stage(folder, discover=False, provisional=provisional)
                expanded[name] = True
                continue
            found = [p for p in shipped_files(folder) if p.suffix == ".md" and p.name != "README.md"]
            expanded[name] = bool(found)
            for path in found:
                stage(path, discover=False, provisional=provisional)
        selectors.update(path for name, path in staged.items()
                         if name.startswith("data/masvs/") and path.suffix == ".md")
        selected, selection_applies = prune_mastg(staged, direct, selectors)
        if selection_applies and scanned_unselected_mastg and selectors != set(masvs_selectors):
            # Keep the selection inputs separate from the second reachability walk.
            return collect(plugin, skill, masvs_selectors=selectors)
        for path in selected.values():
            enqueue(path)
        if index == len(queue):
            for name, required in datasets.items():
                if required and not expanded[name]:
                    raise PackagingError(f"{skill.name}: data/{name} holds no files")
            if deferred:
                raise deferred[0]
            return selected


def prune_mastg(staged, keep, selectors):
    """Drop MASTG tests that no staged MASVS file lists.

    Tests are only loaded through the mastg_tests lists in the MASVS files, and
    the full set would exceed the 200-file limit. Revisit this if a skill loads
    MASTG files in another way.
    """
    if not selectors:
        return staged, False
    listed = set()
    for path in sorted(selectors):
        try:
            text = path.read_text("utf-8")
        except (OSError, UnicodeError):
            # Collection reports unreadable selectors only if the archive retains them.
            continue
        listed.update(MASTG_TEST_ID.findall(text))
    matched_tests = {name for name, path in staged.items()
                     if name.startswith("data/mastg/") and path.stem in listed}
    if not matched_tests:
        return staged, False  # An inapplicable selector cannot empty a requested catalogue.
    return ({name: path for name, path in staged.items()
             if not name.startswith("data/mastg/") or name in matched_tests or path in keep}, True)


def upstream_url(source, text, target, *, embedded):
    """MASTG test files link to pages of their repository that are not bundled."""
    match = MASTG_SOURCE.search(text)
    if not match or "mastg" not in source.parts:
        return None
    tag = re.search(r"^upstream_tag:\s*['\"]?([\w.-]+)", text, re.M)
    path, mark, anchor = target.partition("#")
    path, query_mark, query = path.partition("?")
    path = posixpath.normpath(posixpath.join(posixpath.dirname(match[1]), path))
    if path.startswith(".."):
        return None
    template = MASTG_RAW_URL if embedded else MASTG_URL
    url = template.format(tag=tag[1] if tag else "master", path=quote(path, safe="/%&"))
    return url + query_mark + query + mark + anchor


def is_unbundled_mastg_image(ref):
    # The vendored snapshot intentionally leaves these HTML screenshots external to the archive.
    return ref.html_tag == "img" and ref.target.startswith(MASTG_UNBUNDLED_IMAGES)


def rewrite(name, source, plugin, skill, staged, redirects, rebased):
    """The file's content, with links that point at the right place in the zip."""
    if source.suffix != ".md":
        return source.read_bytes()
    text = source.read_bytes().decode("utf-8")
    replacements, paths = [], []
    here = posixpath.dirname(name) or "."
    by_source = {path: zipped for zipped, path in staged.items()}
    for ref in reversed(refs.find_refs(text)):
        relative = document_relative(ref)
        if (ref.kind == "path" and not relative) or (ref.kind == "link" and ref.target.startswith(("#", "?"))):
            continue
        target, (path, mark, anchor) = refs.resolve_reference(source, plugin, ref)
        query = ""
        if ref.kind == "link":
            path, separator, value = path.partition("?")
            query = separator + value
        new = None
        if target.exists() and target.is_relative_to(plugin):
            cut = refs.placeholder_start(path)
            if cut is not None and target == refs.resolve_path(source, plugin, ref, path, expand_placeholder=False):
                cut = None
            if cut is not None:
                root = skill if target.is_relative_to(skill) else plugin
                directory = target.relative_to(root).as_posix()
                prefix = posixpath.relpath(directory, here)
                if ref.kind == "link":
                    prefix = quote(prefix, safe="/&")
                new = posixpath.join(prefix, path[cut:])
                if here == ".":
                    new = new.removeprefix("./")
            elif target in by_source:
                zipped = by_source[target]
            elif target.is_dir():
                zipped = zip_path(target, plugin, skill)
            else:
                continue  # left as written; check_links reports a broken link
            if new is None:
                if ref.kind == "path" and posixpath.normpath(posixpath.join(here, path)) == zipped:
                    continue
                new = posixpath.relpath(zipped, here) + ("/" if ref.file_path(path).endswith("/") else "")
            if ref.kind == "path" and here != "." and not new.startswith(("../", "./")):
                # A bare ./ path can refer to the user's checkout. Keep generated
                # inline references in the form recognized by archive validation.
                new = "../" + posixpath.basename(here) + "/" + new
            if ref.kind == "link":
                if cut is None:
                    new = quote(new, safe="/&")
                new += query
            new += mark + anchor
        elif (source.is_relative_to(plugin / "data") and not ref.target.startswith(refs.ROOT_VAR)
              and not ref.literal_html and not is_unbundled_mastg_image(ref)):
            embedded = ref.image or ref.html_attr in ("src", "srcset", "poster", "data")
            new = upstream_url(source, text, ref.target, embedded=embedded)
        if new and new != ref.target:
            replacements.append((ref, new))
            if ref.kind == "path" and not refs.URI_SCHEME.match(new):
                paths.append(ref)
    paths.reverse()
    rewritten = replace_targets(text, replacements, paths)
    if rewritten != text:
        rewritten, changed = preserve_heading_anchors(text, rewritten, paths)
        if changed:
            redirects[name] = changed
    if paths:
        rebased[name] = paths
    return rewritten.encode("utf-8")


def replace_targets(text, replacements, paths):
    if not replacements:
        return text
    line_offsets = [0, *(match.end() for match in re.finditer("\n", text))]
    parts, cursor, shift = [], 0, 0
    located = []
    pending = iter(paths)
    path = next(pending, None)

    def keep_paths_before(end):
        nonlocal path
        while path is not None:
            offset = line_offsets[path.line - 1] + path.start
            if offset >= end:
                break
            located.append((offset + shift, path))
            path = next(pending, None)

    for ref, new in reversed(replacements):
        original = ref.source_target if ref.source_target is not None else ref.raw_target
        if original is None:
            original = ref.target
        first_line = ref.line - 1
        start = line_offsets[first_line] + ref.start
        if "\n" in original:
            end = line_offsets[first_line + original.count("\n")] + len(original.rsplit("\n", 1)[1])
        else:
            end = start + len(original)
        target = new
        if ref.raw_target is not None:
            new = escape(new).replace(" ", "&#32;").replace("\t", "&#9;")
        elif ref.html_text:
            new = escape(new, quote=False)
        elif ref.kind == "link":
            link_path, mark, fragment = new.partition("#")
            link_path, separator, query = link_path.partition("?")
            # Re-encode delimiters introduced by Markdown entity and escape decoding.
            suffix = separator + query + mark + fragment
            new = link_path + re.sub(r"[()<>\s\\]", lambda match: quote(match[0], safe=""), suffix)
            new = refs.MARKDOWN_TARGET_TOKEN.sub(
                lambda match: "&amp;" + match[2] + ";" if match[2] else match[0], new)
        if ref.yaml_quote == '"':
            new = json.dumps(new, ensure_ascii=False)[1:-1]
        elif ref.yaml_quote == "'":
            new = new.replace("'", "''")
        keep_paths_before(start)
        if end > start and path is not None and (path.line, path.start) == (ref.line, ref.start):
            spelling = new if path.source_target is not None else None
            located.append((start + shift, path._replace(target=target, source_target=spelling)))
            path = next(pending, None)
        parts.extend((text[cursor:start], new))
        cursor = end
        shift += len(new) - (end - start)
    keep_paths_before(len(text))
    parts.append(text[cursor:])
    rewritten = "".join(parts)
    if paths:
        offsets = [0, *(match.end() for match in re.finditer("\n", rewritten))]
        paths.clear()
        for offset, ref in located:
            line = bisect_right(offsets, offset)
            paths.append(ref._replace(line=line, start=offset - offsets[line - 1]))
    return rewritten


def preserve_heading_anchors(original, rewritten, paths):
    original_headings, original_ids = [], {}
    refs.anchors(original, original_headings, explicit_ids=original_ids)
    while True:
        rewritten_headings, explicit_ids = [], {}
        anchors = refs.anchors(rewritten, rewritten_headings, explicit_ids=explicit_ids)
        if len(original_headings) != len(rewritten_headings):
            return rewritten, {}
        qualifiers = []
        for (_, _, old, _), (number, column, new, base) in zip(original_headings, rewritten_headings):
            if old == new or new not in explicit_ids:
                continue
            # A distinct heading slug leaves authored ID references intact.
            label, counter = "bundled", 2
            prefix = base + "-" if base else ""
            while prefix + label.replace(" ", "-") in anchors:
                label = f"bundled {counter}"
                counter += 1
            anchors.add(prefix + label.replace(" ", "-"))
            qualifiers.append((refs.Ref(number, column, "", "path"), f" ({label})"))
        if not qualifiers:
            break
        rewritten = replace_targets(rewritten, list(reversed(qualifiers)), paths)

    redirects, insertions = {}, []
    for (old_line, old_column, old, _), (number, column, new, _) in zip(original_headings, rewritten_headings):
        authored = original_ids.get(old)
        if old == new or (authored is not None and authored < (old_line, old_column)):
            continue
        if old in anchors:
            redirects[old] = new
        else:
            insertions.append((refs.Ref(number, column, "", "path"), f' <a id="{escape(old)}"></a>'))
    return replace_targets(rewritten, list(reversed(insertions)), paths), redirects


def archive_path(name, target, rooted):
    if not target:
        return name
    target = target.replace(refs.ROOT_VAR, "/")
    base = "" if rooted or target.startswith("/") else posixpath.dirname(name)
    path = posixpath.normpath(posixpath.join(base, target.lstrip("/")))
    return "" if path == "." else path


def archive_refs(text, paths, *, vendored, **kwargs):
    # Rebased inline paths can look exactly like paths in the user's checkout.
    found = {}
    for ref in refs.find_refs(text, **kwargs):
        relative = document_relative(ref)
        if relative or ref.kind != "path" or not vendored:
            found[ref.line, ref.start] = (ref, relative)
    found.update({(ref.line, ref.start): (ref, relative) for ref, relative in paths})
    return [found[key] for key in sorted(found)]


def inline_path_comment(content, paths):
    records = []
    line, column = 0, 0
    for ref, relative in paths:
        spelling = ref.source_target if ref.source_target is not None else ref.target
        line_delta = ref.line - line
        column_delta = ref.start if line_delta else ref.start - column
        records.append((line_delta, column_delta, len(spelling), ref.target if spelling != ref.target else None, relative))
        line, column = ref.line, ref.start
    payload = [sha256(content).hexdigest(), records]
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    comment = INLINE_COMMENT + base64.b64encode(zlib.compress(encoded))
    if len(comment) > 65535:
        raise PackagingError("too many rebased inline paths for a ZIP member comment")
    return comment


def inline_path_index(comments):
    digest = sha256()
    for name, comment in sorted(comments.items()):
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(sha256(comment).digest())
    return b"sap-inline-index-v1:" + digest.hexdigest().encode("ascii")


def read_inline_paths(name, content, comment):
    if not comment.startswith(INLINE_COMMENT):
        raise PackagingError(f"{name}: unrecognized inline path metadata")
    text = content.decode("utf-8").replace("\r\n", "\n")
    offsets = [0, *(match.end() for match in re.finditer("\n", text))]
    paths = []
    try:
        decoder = zlib.decompressobj()
        compressed = base64.b64decode(comment[len(INLINE_COMMENT):], validate=True)
        encoded = decoder.decompress(compressed, 32 * len(content) + 1024)
        if not decoder.eof or decoder.unused_data:
            raise ValueError
        fingerprint, records = json.loads(encoded)
        if fingerprint != sha256(content).hexdigest():
            raise PackagingError(f"{name}: stale rebased inline paths in ZIP metadata")
        if not isinstance(records, list):
            raise ValueError
        line, column = 0, 0
        for line_delta, column_delta, length, target, relative in records:
            if (type(line_delta) is not int or line_delta < 0 or type(column_delta) is not int or column_delta < 0
                    or type(length) is not int or length <= 0 or type(relative) is not bool
                    or (target is not None and (not isinstance(target, str) or not target))):
                raise ValueError
            line += line_delta
            column = column_delta if line_delta else column + column_delta
            if not 1 <= line <= len(offsets):
                raise ValueError
            offset = offsets[line - 1] + column
            if (line < len(offsets) and offset >= offsets[line]) or offset + length > len(text):
                raise ValueError
            spelling = text[offset:offset + length]
            ref = refs.Ref(line, column, target or spelling, "path", source_target=spelling if target else None)
            paths.append((ref, relative))
    except (ValueError, TypeError, RecursionError, zlib.error) as error:
        raise PackagingError(f"{name}: invalid rebased inline paths in ZIP metadata") from error
    return paths


def archive_folders(entries):
    folders = {""}
    for name in entries:
        parent = posixpath.dirname(name)
        while parent:
            folders.add(parent)
            parent = posixpath.dirname(parent)
    return folders


def redirect_heading_links(entries, redirects, rebased=None, *, vendored=None):
    rebased = {} if rebased is None else rebased
    if not redirects:
        return
    documents = {name: content.decode("utf-8") for name, content in entries.items() if name.endswith(".md")}
    members = entries.keys() | archive_folders(entries)
    vendored = {name for name in entries if name.startswith("data/")} if vendored is None else vendored
    seen = set()
    while redirects:
        state = sha256(json.dumps([documents, redirects], sort_keys=True).encode("utf-8")).digest()
        if state in seen:
            raise PackagingError("heading redirects did not stabilize")
        seen.add(state)
        pending = {}
        for name, text in documents.items():
            replacements = []
            paths = rebased.get(name, [])
            for ref, relative in reversed(archive_refs(text, ((ref, True) for ref in paths), vendored=name in vendored)):
                rooted = ref.kind == "path" and not relative
                path, separator, fragment = ref.partition_target(lambda literal: archive_path(name, literal, rooted) in members)
                if not fragment:
                    continue
                target = archive_path(name, ref.file_path(path), rooted)
                redirect = redirects.get(target, {}).get(unquote(fragment))
                if redirect is not None:
                    replacements.append((ref, path + separator + quote(redirect)))
            if replacements:
                rewritten = replace_targets(text, replacements, paths)
                rewritten, changed = preserve_heading_anchors(text, rewritten, paths)
                if changed:
                    pending[name] = changed
                documents[name] = rewritten
                entries[name] = rewritten.encode("utf-8")
        redirects = pending


def check_links(entries, *, staged=None, plugin=None, recorded=None):
    """Every relative link in the staged tree must reach a staged file."""
    folders = archive_folders(entries)
    members = entries.keys() | folders
    broken = []
    validated_paths = {}
    for name, content in sorted(entries.items()):
        if not name.endswith(".md"):
            continue
        def archive_has_path(ref):
            if not staged or name not in staged:
                return False
            rooted = not document_relative(ref)
            target, _, _ = ref.partition_target(lambda path: archive_path(name, path, rooted) in members)
            archived_source = staged.get(archive_path(name, target, rooted))
            return archived_source == refs.resolve(staged[name], plugin, ref)


        text = content.decode("utf-8")
        upstream_mastg = name.startswith("data/mastg/") and MASTG_SOURCE.search(text)
        paths = recorded.get(name, []) if recorded is not None else []
        retained = {ref for ref, _ in paths}
        vendored = (staged[name].is_relative_to(plugin / "data") if staged and name in staged
                    else name.startswith("data/"))
        for ref, relative in archive_refs(text, paths, vendored=vendored, archive_has_path=archive_has_path):
            rooted = ref.kind == "path" and not relative
            target, _, fragment = ref.partition_target(lambda path: archive_path(name, path, rooted) in members)
            filename = ref.file_path(target)
            if not refs.valid_path(filename):
                broken.append(f"{name}:{ref.line}: {ref.target} (invalid destination)")
                continue
            path = archive_path(name, filename, rooted)
            template = refs.placeholder_start(ref.path_component(target))
            if template is not None and path in members:
                template = None
            if (rooted and template is None and not fragment
                    and ref not in retained and not ref.repeated_label):
                continue
            if ref in retained or ref.repeated_label or (rooted and not vendored and name.startswith("data/")):
                validated_paths.setdefault(name, []).append((ref, relative))
            if template is not None:
                path, fragment = archive_path(name, ref.file_path(target[:template] or "."), rooted), ""
            if path not in members:
                if ref.literal_html and not ref.target.startswith(refs.ROOT_VAR):
                    continue  # An unresolved relative URL can be part of a preformatted example.
                if upstream_mastg and is_unbundled_mastg_image(ref):
                    # These upstream HTML screenshot paths were already absent before packaging.
                    # The snapshot preserves their source spelling without fetching the images.
                    continue
                broken.append(f"{name}:{ref.line}: {ref.target}")
            elif (fragment and path in entries
                  and path.lower().endswith(".md")
                  and not refs.has_anchor(entries[path].decode("utf-8"), fragment)):
                broken.append(f"{name}:{ref.line}: {ref.target} (no heading)")
    if broken:
        raise PackagingError("links that do not resolve in the zip:\n  " + "\n  ".join(broken))
    return validated_paths


def license_text(root):
    return b"\n".join((root / name).read_bytes() for name in LICENSES)


def build_skill(root, plugin, skill, out):
    check_contained(plugin, skill)
    staged = collect(plugin, skill)
    redirects, rebased = {}, {}
    entries = {n: rewrite(n, p, plugin, skill, staged, redirects, rebased) for n, p in staged.items()}
    vendored = {name for name, source in staged.items() if source.is_relative_to(plugin / "data")}
    redirect_heading_links(entries, redirects, rebased, vendored=vendored)
    if "LICENSE.md" in entries:
        raise PackagingError(f"{skill}: LICENSE.md is reserved for the repository license")
    entries["LICENSE.md"] = license_text(root)
    recorded = {name: [(ref, True) for ref in paths] for name, paths in rebased.items()}
    recorded = check_links(entries, staged=staged, plugin=plugin, recorded=recorded)
    if len(entries) > LIMIT:
        raise PackagingError(
            f"{skill.name} stages {len(entries)} files, over the {LIMIT}-file upload limit"
        )
    comments = {f"{skill.name}/{name}": inline_path_comment(entries[name], paths) for name, paths in recorded.items()}
    write_zip(out / f"{skill.name}.zip", {f"{skill.name}/{n}": c for n, c in entries.items()}, comments=comments)
    return len(entries)


def build_plugin(root, plugin, out):
    check_contained(plugin)
    entries = {}
    for path in shipped_files(plugin):
        if not refs.inside(path, plugin):
            raise PackagingError(f"{path} resolves outside {plugin}")
        entries[path.relative_to(plugin).as_posix()] = path.read_bytes()
    for name in LICENSES:
        entries[name] = (root / name).read_bytes()
    write_zip(out / f"{plugin.name}.zip", entries)
    return len(entries)


def main(argv, root=Path(__file__).resolve().parents[1]):
    if argv not in (["skills"], ["plugins"]):
        print(__doc__, file=sys.stderr)
        return 2
    kind = argv[0]
    out = root / "dist" / kind
    shutil.rmtree(out, ignore_errors=True)
    plugins = sorted(p for p in (root / "plugins").iterdir() if p.is_dir())
    failed = 0
    if kind == "plugins":
        jobs = [(p.name, build_plugin, (root, p, out)) for p in plugins]
    else:
        skills = [(p, s.parent) for p in plugins for s in sorted(p.glob("skills/*/SKILL.md"))]
        names = [s.name for _, s in skills]
        if len(names) != len(set(names)):
            print("ERROR: two plugins hold a skill with the same name", file=sys.stderr)
            return 1
        jobs = [(s.name, build_skill, (root, p, s, out)) for p, s in skills]
    for name, build, args in jobs:
        try:
            print(f"{name}.zip ({build(*args)} files)")
        except PackagingError as error:
            print(f"ERROR: {name}: {error}", file=sys.stderr)
            failed += 1
    if not jobs:
        print("ERROR: nothing to package", file=sys.stderr)
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
