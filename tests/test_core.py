#!/usr/bin/env python3
"""Unit tests for piacore.py (no network needed)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
import piacore
import warcutil
from warcutil import WarcWriter

# Trimmed but structurally real HTML, matching what piapro.jp's own content
# pages actually render for each of the 4 content types -- see piacore.py's
# module docstring for where this was confirmed live.
FAKE_3DM_PAGE = (
    '<html><head><title>3Dモデル「Test Model」</title>'
    '<meta property="og:image" content="https://cdn.piapro.jp/thumb_m/xx/test_0860_0600.png"/>'
    '</head><body>'
    '<div class="contents_creator"><a href="/testcreator">'
    '<p class="contents_creator_userimg userimg"><img src="//cdn.piapro.jp/icon_u/1/1_test.jpg"></p>'
    '<p class="contents_creator_txt">TestCreator</p></a></div>'
    '<div class="contents_description"><p>A test 3D model.</p></div>'
    '<ul class="contents_taglist">'
    '<li class="tag tag_s"><a href="/content_tag/3dm/x/1">#初音ミク</a></li>'
    '</ul>'
    '<p class="contents_info_item">閲覧数：42</p>'
    '<p class="contents_info_item">投稿日：2026/01/01 00:00:00</p>'
    '<p class="contents_info_item">ファイルの種類：zip</p>'
    '<p class="contents_info_item">ファイルサイズ：1.0MB</p>'
    '<p class="contents_info_item">カテゴリ：<a href="/illust/?3dm=1">ピアプロキャラクターズ</a></p>'
    '<a class="prompt_login_link" href="#modal_prompt_login" '
    'data-no_login="作品のダウンロード">dl</a>'
    '</body></html>'
)

FAKE_MUSIC_PAGE = (
    '<html><head><title>オンガク「Test Song」</title>'
    '<meta property="og:image" content="https://res.piapro.jp/r/images/card/250/miku.png"/>'
    '</head><body>'
    '<div class="contents_creator"><a href="/musiccreator">'
    '<p class="contents_creator_userimg userimg"><img src="//cdn.piapro.jp/icon_u/2/2_test.jpg"></p>'
    '<p class="contents_creator_txt">MusicCreator</p></a></div>'
    '<div class="contents_description"><p>A test song.</p></div>'
    '<p class="contents_info_item">閲覧数：(計測中)</p>'
    '<p class="contents_info_item">投稿日：2026/01/01 00:00:00</p>'
    '<p class="contents_info_item">長さ：03:00</p>'
    '<p class="contents_info_item">ファイルサイズ：2.0MB</p>'
    'https://cdn.piapro.jp/mp3_a/ab/testsong_20260101000000_audition.mp3'
    '<a class="prompt_login_link" href="#modal_prompt_login" '
    'data-no_login="作品のダウンロード">dl</a>'
    '</body></html>'
)

FAKE_NOT_FOUND_PAGE = '<html><head><title>piapro | 見つかりませんでした</title></head><body></body></html>'

FAKE_ILLUST_WITH_COMMENTS_PAGE = (
    '<html><head><title>イラスト「Commented Work」</title>'
    '<meta property="og:image" content="https://cdn.piapro.jp/thumb_i/xx/'
    'abcd1234abcd5678_20260101000000_0860_0600.jpg"/>'
    '</head><body>'
    '<div class="contents_creator"><a href="/illustcreator">'
    '<p class="contents_creator_userimg userimg"><img src="//cdn.piapro.jp/icon_u/3/3_test.jpg"></p>'
    '<p class="contents_creator_txt">IllustCreator</p></a></div>'
    '<div class="contents_description"><p>A commented illustration.</p></div>'
    '<p class="contents_info_item">閲覧数：10</p>'
    '<p class="contents_info_item">投稿日：2026/01/01 00:00:00</p>'
    '<li><p class="tab_normal_btn tab-selected">コメント<span class="num_bg">2</span></p></li>'
    '<a class="prompt_login_link" href="#modal_prompt_login" '
    'data-no_login="作品のダウンロード">dl</a>'
    '</body></html>'
)

FAKE_COMMENT_PAGE_1 = (
    '<html><body>'
    '<p class="comment_username"><a href="/usera">UserA</a></p>'
    '<p class="comment_type">使わせてもらいました</p></div>'
    '<p class="comment_txt">Great work!<br />\nThanks.</p>'
    '<div class="comment_infoarea"><p class="comment_date">2026/01/02 00:00:00</p></div>'
    '<p class="comment_username"><a href="/userb">UserB</a></p>'
    '<p class="comment_type">ご意見・ご感想</p></div>'
    '<p class="comment_txt">Nice!</p>'
    '<div class="comment_infoarea"><p class="comment_date">2026/01/03 00:00:00</p></div>'
    '</body></html>'
)

FAKE_COMMENT_PAGE_EMPTY = '<html><body>no more comments here</body></html>'

FAKE_COMMENT_PAGE_WITH_LINK = (
    '<html><body>'
    '<p class="comment_username"><a href="/userc">UserC</a></p>'
    '<p class="comment_type">ご意見・ご感想</p></div>'
    '<p class="comment_txt">Check out my cover: https://example.com/my-cover</p>'
    '<div class="comment_infoarea"><p class="comment_date">2026/01/04 00:00:00</p></div>'
    '</body></html>'
)

FAKE_IMAGE_BYTES = b"\xff\xd8\xff-fake-jpeg-bytes"
FAKE_MP3_BYTES = b"FAKEMP3BYTES" * 1000


def _fake_response(status, body, extra_headers=None):
    if isinstance(body, str):
        body = body.encode("utf-8")
    hdrs = {"__raw_head__": b"HTTP/1.1 %d X\r\n\r\n" % status,
           "__request_line__": "GET / HTTP/1.1",
           "__request_headers__": [("Host", "piapro.jp")],
           "__ip__": "127.0.0.1"}
    if extra_headers:
        hdrs.update(extra_headers)
    return status, body, hdrs


def test_parse_content_page_3dm():
    meta = piacore.parse_content_page(FAKE_3DM_PAGE)
    assert meta["kind"] == "3dm"
    assert meta["title"] == "Test Model"
    assert meta["creator_username"] == "testcreator"
    assert meta["creator_display_name"] == "TestCreator"
    assert meta["file_type"] == "zip"
    assert meta["file_size_display"] == "1.0MB"
    assert meta["category"] == "ピアプロキャラクターズ"
    assert meta["tags"] == ["初音ミク"]
    assert meta["download_gated"] is True
    print("test_core: parse_content_page reads a 3D model page's "
          "title/creator/tags/file-type/size/category and detects the "
          "download gate")


def test_parse_content_page_music():
    meta = piacore.parse_content_page(FAKE_MUSIC_PAGE)
    assert meta["kind"] == "music"
    assert meta["duration"] == "03:00"
    assert meta["mp3_preview_url"] == (
        "https://cdn.piapro.jp/mp3_a/ab/testsong_20260101000000_audition.mp3")
    print("test_core: parse_content_page reads a music page's duration "
          "and finds its embedded preview mp3 url")


def test_archive_content_3dm_fetches_preview_image_only():
    calls = []

    def fake_http_get(url, **kw):
        calls.append(url)
        if url == "https://piapro.jp/t/abcd":
            return _fake_response(200, FAKE_3DM_PAGE)
        if url == "https://cdn.piapro.jp/thumb_m/xx/test_0860_0600.png":
            return _fake_response(200, FAKE_IMAGE_BYTES,
                                  {"Content-Type": "image/png"})
        raise AssertionError("3D model's gated download must never be "
                             "attempted: %s" % url)

    real = piacore.http_get
    piacore.http_get = fake_http_get
    try:
        rec = piacore.archive_content("abcd", tempfile.mkdtemp(), warc=None,
                                      delay=0, log=lambda *_: None)
    finally:
        piacore.http_get = real
    assert rec["status"] == "archived"
    assert rec["kind"] == "3dm"
    assert rec["preview_image_path"] == (
        "https://cdn.piapro.jp/thumb_m/xx/test_0860_0600.png")
    assert rec["mp3_preview_path"] is None
    print("test_core: archive_content fetches a 3D model's public preview "
          "image and never attempts its gated file download")


def test_archive_content_music_fetches_preview_mp3_too():
    def fake_http_get(url, **kw):
        if url == "https://piapro.jp/t/song1":
            return _fake_response(200, FAKE_MUSIC_PAGE)
        if url == "https://res.piapro.jp/r/images/card/250/miku.png":
            return _fake_response(200, FAKE_IMAGE_BYTES,
                                  {"Content-Type": "image/png"})
        if url == ("https://cdn.piapro.jp/mp3_a/ab/"
                  "testsong_20260101000000_audition.mp3"):
            return _fake_response(200, FAKE_MP3_BYTES,
                                  {"Content-Type": "audio/mpeg"})
        raise AssertionError("unexpected request: %s" % url)

    real = piacore.http_get
    piacore.http_get = fake_http_get
    try:
        rec = piacore.archive_content("song1", tempfile.mkdtemp(), warc=None,
                                      delay=0, log=lambda *_: None)
    finally:
        piacore.http_get = real
    assert rec["status"] == "archived"
    assert rec["kind"] == "music"
    assert rec["mp3_preview_bytes"] == len(FAKE_MP3_BYTES)
    print("test_core: archive_content fetches a music item's full public "
          "preview mp3 stream in addition to its preview image")


def test_archive_content_not_found():
    def fake_http_get(url, **kw):
        return _fake_response(404, FAKE_NOT_FOUND_PAGE)

    real = piacore.http_get
    piacore.http_get = fake_http_get
    try:
        rec = piacore.archive_content("nosuch", tempfile.mkdtemp(), warc=None,
                                      log=lambda *_: None)
    finally:
        piacore.http_get = real
    assert rec["status"] == "not_found"
    print("test_core: archive_content recognizes a real HTTP 404 as "
          "not_found")


def test_parse_content_page_finds_comment_count_and_long_id():
    meta = piacore.parse_content_page(FAKE_ILLUST_WITH_COMMENTS_PAGE)
    assert meta["comment_count"] == 2
    assert meta["long_id"] == "abcd1234abcd5678"
    print("test_core: parse_content_page reads the real comment count and "
          "derives the long content id from its own media url, since the "
          "comment-list endpoint needs the long id, not the short one")


def test_parse_comment_page():
    comments = piacore.parse_comment_page(FAKE_COMMENT_PAGE_1)
    assert len(comments) == 2
    assert comments[0]["author_username"] == "usera"
    assert comments[0]["author_display_name"] == "UserA"
    assert comments[0]["body"] == "Great work!\n\nThanks."
    assert comments[0]["date"] == "2026/01/02 00:00:00"
    print("test_core: parse_comment_page reads author/type/body/date for "
          "every real comment on a comment-list page")


def test_fetch_comments_all_paginates_until_empty():
    calls = []

    def fake_http_get(url, **kw):
        calls.append(url)
        if url.endswith("/1"):
            return _fake_response(200, FAKE_COMMENT_PAGE_1)
        if url.endswith("/2"):
            return _fake_response(200, FAKE_COMMENT_PAGE_EMPTY)
        raise AssertionError("should have stopped after the empty page: %s" % url)

    real = piacore.http_get
    piacore.http_get = fake_http_get
    try:
        comments = piacore.fetch_comments_all("abcd1234abcd5678", warc=None,
                                              delay=0, log=lambda *_: None)
    finally:
        piacore.http_get = real
    assert len(comments) == 2
    assert len(calls) == 2   # page 1 (2 comments), page 2 (empty, stops)
    print("test_core: fetch_comments_all pages through the real, "
          "anonymously-viewable comment-list endpoint until an empty page")


def test_archive_content_fetches_comments_when_present():
    """A real, confirmed-live gap this project's own research found: the
    comment-list endpoint carries no login gate at all, unlike every
    content type's own 'download' action -- so comments are fetched
    whenever a content page reports any."""
    def fake_http_get(url, **kw):
        if url == "https://piapro.jp/t/commented1":
            return _fake_response(200, FAKE_ILLUST_WITH_COMMENTS_PAGE)
        if url == ("https://cdn.piapro.jp/thumb_i/xx/"
                  "abcd1234abcd5678_20260101000000_0860_0600.jpg"):
            return _fake_response(200, FAKE_IMAGE_BYTES,
                                  {"Content-Type": "image/jpeg"})
        if url == "https://piapro.jp/content/comment_list/abcd1234abcd5678/1":
            return _fake_response(200, FAKE_COMMENT_PAGE_1)
        if url == "https://piapro.jp/content/comment_list/abcd1234abcd5678/2":
            return _fake_response(200, FAKE_COMMENT_PAGE_EMPTY)
        raise AssertionError("unexpected request: %s" % url)

    real = piacore.http_get
    piacore.http_get = fake_http_get
    try:
        rec = piacore.archive_content("commented1", tempfile.mkdtemp(),
                                      warc=None, delay=0, log=lambda *_: None)
    finally:
        piacore.http_get = real
    assert rec["status"] == "archived"
    assert len(rec["comments"]) == 2
    assert rec["comments"][0]["author_username"] == "usera"
    print("test_core: archive_content fetches a content item's real "
          "comments when it reports any, via the long id recovered from "
          "its own media url")


def test_extract_outlinks():
    outlinks = piacore.extract_outlinks([
        "check this out https://example.com/cool-thing",
        "nothing here", None,
        "my own page https://piapro.jp/t/other and cdn "
        "https://cdn.piapro.jp/thumb_i/x.jpg shouldn't count",
        "duplicate https://example.com/cool-thing again",
    ])
    assert outlinks == ["https://example.com/cool-thing"]
    print("test_core: extract_outlinks keeps real external links, drops "
          "piapro.jp/its cdn subdomains, and dedupes")


def test_extract_outlinks_survives_an_unparseable_url_shaped_string():
    """A real, confirmed live crash found on this warrior family's
    newsmth-grab sibling: urlsplit() can raise ValueError ('Invalid IPv6
    URL') on some URL-shaped substring instead of just finding no
    hostname. One bad match must not swallow the good match right after
    it either."""
    outlinks = piacore.extract_outlinks([
        "bad http://example.com·[FROM: 1.2.3.4] but good "
        "https://real.example/x",
    ])
    assert outlinks == ["https://real.example/x"]
    print("test_core: extract_outlinks skips an unparseable URL-shaped "
          "string instead of crashing, and still finds the good link "
          "after it")


def test_archive_content_collects_and_writes_outlinks():
    def fake_http_get(url, **kw):
        if url == "https://piapro.jp/t/commented1":
            return _fake_response(200, FAKE_ILLUST_WITH_COMMENTS_PAGE)
        if url == ("https://cdn.piapro.jp/thumb_i/xx/"
                  "abcd1234abcd5678_20260101000000_0860_0600.jpg"):
            return _fake_response(200, FAKE_IMAGE_BYTES,
                                  {"Content-Type": "image/jpeg"})
        if url == "https://piapro.jp/content/comment_list/abcd1234abcd5678/1":
            return _fake_response(200, FAKE_COMMENT_PAGE_1)
        if url == "https://piapro.jp/content/comment_list/abcd1234abcd5678/2":
            return _fake_response(200, FAKE_COMMENT_PAGE_EMPTY)
        raise AssertionError("unexpected request: %s" % url)

    real = piacore.http_get
    piacore.http_get = fake_http_get
    tmp = tempfile.mkdtemp()
    try:
        rec = piacore.archive_content("commented1", tmp, warc=None, delay=0,
                                      log=lambda *_: None)
    finally:
        piacore.http_get = real
    assert rec["status"] == "archived"
    assert rec["outlinks"] == []   # this fixture's text has no real links
    sidecar = os.path.join(tmp, "content_commented1.outlinks.txt")
    assert not os.path.exists(sidecar)   # no sidecar written when empty
    print("test_core: archive_content collects outlinks from description, "
          "tags and comments (none in this fixture, so no sidecar)")


def test_archive_content_writes_outlinks_sidecar_when_found():
    def fake_http_get(url, **kw):
        if url == "https://piapro.jp/t/commented1":
            return _fake_response(200, FAKE_ILLUST_WITH_COMMENTS_PAGE)
        if url == ("https://cdn.piapro.jp/thumb_i/xx/"
                  "abcd1234abcd5678_20260101000000_0860_0600.jpg"):
            return _fake_response(200, FAKE_IMAGE_BYTES,
                                  {"Content-Type": "image/jpeg"})
        if url == "https://piapro.jp/content/comment_list/abcd1234abcd5678/1":
            return _fake_response(200, FAKE_COMMENT_PAGE_WITH_LINK)
        if url == "https://piapro.jp/content/comment_list/abcd1234abcd5678/2":
            return _fake_response(200, FAKE_COMMENT_PAGE_EMPTY)
        raise AssertionError("unexpected request: %s" % url)

    real = piacore.http_get
    piacore.http_get = fake_http_get
    tmp = tempfile.mkdtemp()
    try:
        rec = piacore.archive_content("commented1", tmp, warc=None, delay=0,
                                      log=lambda *_: None)
    finally:
        piacore.http_get = real
    assert rec["outlinks"] == ["https://example.com/my-cover"]
    sidecar = os.path.join(tmp, "content_commented1.outlinks.txt")
    assert open(sidecar).read() == "https://example.com/my-cover\n"
    print("test_core: archive_content writes a real outlinks sidecar file "
          "when a comment's text actually contains an external link")


def test_parse_section_page():
    html = ('<a href="/t/aaaa">x</a><a href="/t/bbbb">y</a>'
           '<div class="pager_list">'
           '<li class="now"><p>1</p></li>'
           '<li><a href="/3dm/?page=2">2</a></li>'
           '<li><a href="/3dm/?page=11">11</a></li>'
           '</div>')
    ids, last_page = piacore.parse_section_page(html)
    assert ids == ["aaaa", "bbbb"]
    assert last_page == 11
    print("test_core: parse_section_page reads content ids and the real "
          "last page number off a section listing page")


def test_warc_output_shape():
    tmp = tempfile.mkdtemp()
    warc_path = os.path.join(tmp, "test.warc.gz")
    warc = WarcWriter(warc_path, compress="gzip")

    def fake_http_get(url, **kw):
        if url == "https://piapro.jp/t/song1":
            return _fake_response(200, FAKE_MUSIC_PAGE)
        if url == "https://res.piapro.jp/r/images/card/250/miku.png":
            return _fake_response(200, FAKE_IMAGE_BYTES,
                                  {"Content-Type": "image/png"})
        if url == ("https://cdn.piapro.jp/mp3_a/ab/"
                  "testsong_20260101000000_audition.mp3"):
            return _fake_response(200, FAKE_MP3_BYTES,
                                  {"Content-Type": "audio/mpeg"})
        raise AssertionError("unexpected request: %s" % url)

    real = piacore.http_get
    piacore.http_get = fake_http_get
    try:
        piacore.archive_content("song1", tmp, warc=warc, delay=0,
                                log=lambda *_: None)
    finally:
        piacore.http_get = real
        warc.close()

    import re as _re
    records = list(warcutil.read_records(warc_path))
    types = [_re.search(r"WARC-Type:\s*(\S+)", r[0]).group(1)
            for r in records]
    assert types == (["warcinfo"] + ["response", "request"] * 3), types
    print("test_core: archive_content's real HTTP transactions (page, "
          "preview image, preview mp3) are written as proper WARC "
          "response/request pairs")


def main():
    test_parse_content_page_3dm()
    test_parse_content_page_music()
    test_archive_content_3dm_fetches_preview_image_only()
    test_archive_content_music_fetches_preview_mp3_too()
    test_archive_content_not_found()
    test_parse_content_page_finds_comment_count_and_long_id()
    test_parse_comment_page()
    test_fetch_comments_all_paginates_until_empty()
    test_archive_content_fetches_comments_when_present()
    test_extract_outlinks()
    test_extract_outlinks_survives_an_unparseable_url_shaped_string()
    test_archive_content_collects_and_writes_outlinks()
    test_archive_content_writes_outlinks_sidecar_when_found()
    test_parse_section_page()
    test_warc_output_shape()
    print("test_core: all assertions passed")


if __name__ == "__main__":
    main()
