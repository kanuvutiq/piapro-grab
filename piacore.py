"""piacore.py - archives one piapro.jp content page (music, illustration,
text, or 3D model): metadata, tags, creator info, and whatever bytes are
publicly reachable without an account.

piapro.jp (https://piapro.jp/) is Crypton Future Media's (the developers
of Vocaloid Hatsune Miku) official user-generated-content site for the
Vocaloid/Vocaloid-character community: music, illustrations, text
(mostly lyrics), and 3D models (confirmed live via the site's own four
top-level sections). Already tracked on the ArchiveTeam wiki, listed with
"Archiving status: Unknown" -- no evidence of an existing effort found.

Traced live, not guessed. Every content type lives at the same URL shape:

  GET  /t/<short-id>            a content page -- title (prefixed with its
                                 type: "オンガク「title」" for music,
                                 "イラスト「title」" for illustrations,
                                 "テキスト「title」" for text,
                                 "3Dモデル「title」" for 3D models),
                                 creator (username + avatar + display
                                 name), post date, view count, tags,
                                 category, and type-specific fields
                                 (illustration: pixel dimensions; music:
                                 duration; text: character count; 3D
                                 model: file type + file size).

What's publicly fetchable without an account, confirmed live by directly
testing the "ダウンロード" (download) action on a real example of each
type -- it is a `prompt_login_link` (gated) on every single one:

  * **Music**: the low-bitrate preview stream embedded in the page
    (`https://cdn.piapro.jp/mp3_a/...`) is a REAL, substantial, publicly
    fetchable file -- confirmed live, 4.5 MB for one real track, not a
    30-second snippet. The original/lossless download requires login.
  * **Illustrations**: only a downscaled preview image
    (`https://cdn.piapro.jp/thumb_i/...`, embedded as `og:image`) is
    public. The full-resolution original requires login.
  * **3D models**: only the rendered thumbnail image (`og:image`) is
    public. The model file itself (zip/mpo/x) requires login.
  * **Text**: only a short excerpt is server-rendered in the page HTML at
    all -- confirmed live against a real post whose own stated character
    count (3,087) is roughly 60x longer than the excerpt actually
    delivered (confirmed by searching the full raw HTML response for any
    trace of the remaining text: none found, and no AJAX/API endpoint for
    it either). The "もっと見る" ("see more") button has nothing further
    to reveal anonymously -- this is not a UI-only truncation this
    project failed to unfold, the data genuinely is not in the response.

A nonexistent content id returns a clean HTTP 404 with the real title
"piapro | 見つかりませんでした" -- no "always 200" anti-pattern to work
around here.

`og:image` (a downscaled preview/thumbnail) is fetched unconditionally for
every content type, since it's the one piece of visual preview every type
provides regardless of what else is gated.
"""
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import warcutil

BASE = "https://piapro.jp"
UA = "Mozilla/5.0 (X11; Linux i686; rv:124.0) Gecko/20100101 Firefox/124.0"
_INTERNAL_DOMAINS = ("piapro.jp",)   # also matches cdn./res./dl.piapro.jp
_OUTLINK_RE = re.compile(r'https?://[^\s<>"\')\]]+')

SECTION_PATHS = {"music": "/music/", "illust": "/illust/", "text": "/text/",
                 "3dm": "/3dm/"}
TYPE_LABELS = {"オンガク": "music", "イラスト": "illust", "テキスト": "text",
              "3Dモデル": "3dm"}

TITLE_RE = re.compile(r"<title>(オンガク|イラスト|テキスト|3Dモデル)「(.*?)」</title>")
NOT_FOUND_RE = re.compile(r"<title>piapro \| 見つかりませんでした</title>")
CREATOR_RE = re.compile(
    r'<div class="contents_creator">\s*<a href="(/[^"]+)">\s*'
    r'<p class="contents_creator_userimg[^"]*"><img src="([^"]*)"[^>]*>'
    r'</p>\s*<p class="contents_creator_txt">([^<]*)</p>', re.DOTALL)
OG_IMAGE_RE = re.compile(r'<meta property="og:image" content="([^"]*)"')
OG_DESCRIPTION_RE = re.compile(
    r'<meta property="og:description" content="([^"]*)"')
VIEW_COUNT_RE = re.compile(r"閲覧数：([^<]*)</p>")
POST_DATE_RE = re.compile(r"投稿日：([^<]*)</p>")
DIMENSIONS_RE = re.compile(r"大きさ：([^<]*)</p>")
DURATION_RE = re.compile(r"長さ：([^<]*)</p>")
CHAR_COUNT_RE = re.compile(r"文字数：([^<]*)</p>")
FILE_TYPE_RE = re.compile(r"ファイルの種類：([^<]*)</p>")
FILE_SIZE_RE = re.compile(r"ファイルサイズ：([^<]*)</p>")
CATEGORY_RE = re.compile(r'カテゴリ：<a href="[^"]*">([^<]*)</a>')
TAG_RE = re.compile(r'<a href="/content_tag/[^"]*">#([^<]*)</a>')
DESCRIPTION_RE = re.compile(
    r'<div class="contents_description">\s*<p>(.*?)</p>\s*</div>', re.DOTALL)
DOWNLOAD_GATED_RE = re.compile(r'data-no_login="作品のダウンロード"')
MP3_PREVIEW_RE = re.compile(r'(https://cdn\.piapro\.jp/mp3_a/[^"\s]+\.mp3)')
LAST_PAGE_RE = re.compile(r"page=(\d+)[^>]*>\d+</a>")
COMMENT_COUNT_RE = re.compile(r"コメント<span class=\"num_bg\">(\d+)</span>")
# The long content id (e.g. "7dmd2bhuamx9z5a2" for /t/v2aB) is never linked
# from a short-id page directly, but is embedded in every CDN media
# filename it serves -- confirmed live by extracting it this way and
# fetching https://piapro.jp/content/<that-id> directly, which resolves
# to the exact same content page. This is the only way found to recover
# it, needed because the real, public, anonymous comment-list endpoint
# (confirmed live, no login gate at all) is keyed by the long id, not the
# short one this project otherwise uses throughout.
LONG_ID_FROM_MEDIA_URL_RE = re.compile(r"/([a-z0-9]{16})_\d{14}")
COMMENT_ROW_RE = re.compile(
    r'<p class="comment_username"><a href="(/[^"]+)">([^<]*)</a></p>'
    r'<p class="comment_type">([^<]*)</p></div>'
    r'<p class="comment_txt">(.*?)</p>'
    r'<div class="comment_infoarea"><p class="comment_date">([^<]*)</p>',
    re.DOTALL)


def http_get(url, headers=None, retries=4, timeout=60, backoff=3.0):
    """GET returning (status, body_bytes, headers_dict). Never raises on a
    plain HTTP error status -- only on a genuine network failure after
    retries."""
    hdrs = {"User-Agent": UA, "Accept": "*/*",
           "Accept-Language": "ja,en-US;q=0.9"}
    if headers:
        hdrs.update(headers)
    parsed = urllib.parse.urlsplit(url)
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query
    request_line = "GET %s HTTP/1.1" % path
    request_headers = ([("Host", parsed.netloc)] + list(hdrs.items())
                       + [("Accept-Encoding", "identity"), ("Connection", "close")])

    last_exc = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            try:
                resp = urllib.request.urlopen(req, timeout=timeout)
            except urllib.error.HTTPError as exc:
                resp = exc
            with resp:
                body = resp.read()
                status = resp.code if hasattr(resp, "code") else resp.status
                hd = dict(resp.headers)
                reason = getattr(resp, "reason", "") or ""
                lines = ["HTTP/1.1 %s %s" % (status, reason)]
                for k, v in resp.headers.items():
                    lines.append("%s: %s" % (k, v))
                hd["__raw_head__"] = ("\r\n".join(lines) + "\r\n\r\n").encode(
                    "utf-8", "replace")
                hd["__request_line__"] = request_line
                hd["__request_headers__"] = request_headers
                try:
                    hd["__ip__"] = resp.fp.raw._sock.getpeername()[0]
                except Exception:
                    hd["__ip__"] = None
                return status, body, hd
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt + 1 < retries:
                time.sleep(backoff * (attempt + 1))
    raise last_exc


def _record(warc, rtype, url, body, hdrs, ctype):
    if warc is None:
        return None
    return warc.write_record(rtype, url, body, ctype,
                             http_head=hdrs.get("__raw_head__"),
                             ip=hdrs.get("__ip__"),
                             request_line=hdrs.get("__request_line__"),
                             request_headers=hdrs.get("__request_headers__"))


def parse_content_page(html_text):
    """Metadata dict parsed from one content page's HTML, or None if
    nothing recognizable was found (should not happen for a real,
    existing content id)."""
    m = TITLE_RE.search(html_text)
    if not m:
        return None
    kind, title = TYPE_LABELS.get(m.group(1), "unknown"), m.group(2)

    out = {"kind": kind, "title": title, "creator_username": None,
          "creator_display_name": None, "creator_avatar": None,
          "og_image": None, "description": None, "tags": [],
          "view_count": None, "post_date": None, "category": None,
          "dimensions": None, "duration": None, "char_count": None,
          "file_type": None, "file_size_display": None,
          "download_gated": bool(DOWNLOAD_GATED_RE.search(html_text))}

    m = CREATOR_RE.search(html_text)
    if m:
        out["creator_username"] = m.group(1).lstrip("/")
        out["creator_avatar"] = ("https:" + m.group(2) if m.group(2).startswith("//")
                                 else m.group(2))
        out["creator_display_name"] = m.group(3).strip()

    m = OG_IMAGE_RE.search(html_text)
    out["og_image"] = m.group(1) if m else None
    m = DESCRIPTION_RE.search(html_text)
    if m:
        out["description"] = re.sub(r"<br\s*/?>", "\n", m.group(1)).strip()
    elif OG_DESCRIPTION_RE.search(html_text):
        out["description"] = OG_DESCRIPTION_RE.search(html_text).group(1)

    out["tags"] = TAG_RE.findall(html_text)
    m = VIEW_COUNT_RE.search(html_text)
    out["view_count"] = m.group(1).strip() if m else None
    m = POST_DATE_RE.search(html_text)
    out["post_date"] = m.group(1).strip() if m else None
    m = CATEGORY_RE.search(html_text)
    out["category"] = m.group(1).strip() if m else None
    m = DIMENSIONS_RE.search(html_text)
    out["dimensions"] = m.group(1).strip() if m else None
    m = DURATION_RE.search(html_text)
    out["duration"] = m.group(1).strip() if m else None
    m = CHAR_COUNT_RE.search(html_text)
    out["char_count"] = m.group(1).strip() if m else None
    m = FILE_TYPE_RE.search(html_text)
    out["file_type"] = m.group(1).strip() if m else None
    m = FILE_SIZE_RE.search(html_text)
    out["file_size_display"] = m.group(1).strip() if m else None
    m = MP3_PREVIEW_RE.search(html_text)
    out["mp3_preview_url"] = m.group(1) if m else None
    m = COMMENT_COUNT_RE.search(html_text)
    out["comment_count"] = int(m.group(1)) if m else 0
    long_id_source = out["og_image"] or out["mp3_preview_url"] or ""
    m = LONG_ID_FROM_MEDIA_URL_RE.search(long_id_source)
    out["long_id"] = m.group(1) if m else None
    return out


def parse_comment_page(html_text):
    """Every real comment on one comment-list page: author username,
    display name, comment "type" (a canned reason/category the UI offers,
    e.g. "使わせてもらいました" / "I used this"), body text, and date."""
    out = []
    for username_path, display_name, ctype, body, date in COMMENT_ROW_RE.findall(html_text):
        out.append({
            "author_username": username_path.lstrip("/"),
            "author_display_name": display_name.strip(),
            "type": ctype.strip(),
            "body": re.sub(r"<br\s*/?>", "\n", body).strip(),
            "date": date.strip(),
        })
    return out


def fetch_comments_all(long_id, warc=None, delay=0.0, log=print, max_pages=50):
    """Every real comment across every page -- confirmed live, this
    endpoint carries no login gate at all, unlike every content type's own
    "download" action. Paginated the same way a section listing is, via a
    plain page number; stops when a page has no comment rows (confirmed
    live to be the real end-of-list signal, not a self-referential-link
    risk, since there is no content-comparison heuristic involved)."""
    comments = []
    page = 1
    while page <= max_pages:
        url = "%s/content/comment_list/%s/%d" % (BASE, long_id, page)
        status, body, hdrs = http_get(url)
        text = body.decode("utf-8", "replace")
        _record(warc, "response", url, body, hdrs, "text/html")
        if status != 200:
            break
        page_comments = parse_comment_page(text)
        if not page_comments:
            break
        comments.extend(page_comments)
        page += 1
        if delay:
            time.sleep(delay)
    return comments


def extract_outlinks(texts):
    """Same convention as this warrior family's tstorage.info/bowlroll.net/
    deviantart.com siblings: external links found in whatever free text a
    page exposes -- candidates for ArchiveTeam's URLs project (tracker
    `urls`; NOT the unrelated URLTeam project). Collected only; getting
    them INTO that project automatically needs a project-specific backfeed
    key this project doesn't have -- see warcutil.submit_backfeed's
    docstring and pipeline.py's PIA_URLS_BACKFEED_KEY."""
    seen, out = set(), []
    for text in texts:
        if not text:
            continue
        for url in _OUTLINK_RE.findall(text):
            url = url.rstrip(").,;:!?’'\"")
            # A real, confirmed live crash found on this warrior family's
            # newsmth-grab sibling: some real free text produces a
            # URL-shaped substring urlsplit() raises ValueError on
            # ("Invalid IPv6 URL") rather than just finding no hostname.
            # Never let failing to extract one outlink abort the whole
            # archive.
            try:
                host = (urllib.parse.urlsplit(url).hostname or "").lower()
            except ValueError:
                continue
            if not host or any(host == d or host.endswith("." + d)
                              for d in _INTERNAL_DOMAINS):
                continue
            if url not in seen:
                seen.add(url)
                out.append(url)
    return out


def write_outlinks_sidecar(page_url, outlinks, out_dir, name_prefix, warc):
    if not outlinks:
        return
    import os
    path = os.path.join(out_dir, name_prefix + ".outlinks.txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(outlinks) + "\n")
    if warc:
        body = ("\n".join(outlinks) + "\n").encode("utf-8")
        warc.write_record("resource", page_url + "#outlinks.txt", body,
                          "text/plain")


def archive_content(content_id, out_dir, warc=None, delay=0.0, log=print):
    """Archive one content page (any of the 4 types): metadata always;
    the preview image always (if present); a music item's full preview
    mp3 stream too (confirmed publicly fetchable, unlike every type's own
    gated "download" action, which this project never attempts)."""
    rec = {"id": content_id, "status": None, "page_url": None, "kind": None,
          "meta": None, "preview_image_path": None, "mp3_preview_path": None,
          "mp3_preview_bytes": None, "comments": [], "outlinks": []}
    page_url = "%s/t/%s" % (BASE, content_id)
    rec["page_url"] = page_url
    status, body, hdrs = http_get(page_url)
    text = body.decode("utf-8", "replace")
    _record(warc, "response", page_url, body, hdrs, "text/html")
    if status == 404 or NOT_FOUND_RE.search(text):
        rec["status"] = "not_found"
        return rec
    if status != 200:
        rec["status"] = "http_%d" % status
        return rec

    meta = parse_content_page(text)
    if not meta:
        rec["status"] = "unparseable"
        return rec
    rec["meta"] = meta
    rec["kind"] = meta["kind"]
    log("%s %s: %s" % (meta["kind"], content_id, meta["title"]))

    if delay:
        time.sleep(delay)

    if meta["og_image"]:
        istatus, ibody, ihdrs = http_get(meta["og_image"])
        if istatus == 200:
            ctype = ihdrs.get("Content-Type", "image/jpeg")
            _record(warc, "response", meta["og_image"], ibody, ihdrs, ctype)
            rec["preview_image_path"] = meta["og_image"]
        if delay:
            time.sleep(delay)

    if meta["kind"] == "music" and meta.get("mp3_preview_url"):
        mstatus, mbody, mhdrs = http_get(meta["mp3_preview_url"])
        if mstatus == 200:
            ctype = mhdrs.get("Content-Type", "audio/mpeg")
            _record(warc, "response", meta["mp3_preview_url"], mbody, mhdrs, ctype)
            rec["mp3_preview_path"] = meta["mp3_preview_url"]
            rec["mp3_preview_bytes"] = len(mbody)

    if meta.get("comment_count") and meta.get("long_id"):
        rec["comments"] = fetch_comments_all(meta["long_id"], warc=warc,
                                             delay=delay, log=log)

    texts = [meta.get("description")] + meta.get("tags", []) + \
        [c["body"] for c in rec["comments"]]
    rec["outlinks"] = extract_outlinks(texts)
    if out_dir:
        write_outlinks_sidecar(page_url, rec["outlinks"], out_dir,
                              "content_%s" % content_id, warc)

    rec["status"] = "archived"
    return rec


def fetch_section_page(kind, page, retries=4, log=print):
    url = "%s%s?page=%d" % (BASE, SECTION_PATHS[kind], page)
    status, body, hdrs = http_get(url, retries=retries)
    return status, body.decode("utf-8", "replace")


def parse_section_page(html_text):
    """(content_ids_in_display_order, last_page_number_or_None)."""
    ids = re.findall(r'href="/t/([A-Za-z0-9_\-]+)"', html_text)
    pages = [int(p) for p in LAST_PAGE_RE.findall(html_text)]
    last_page = max(pages) if pages else None
    return ids, last_page
