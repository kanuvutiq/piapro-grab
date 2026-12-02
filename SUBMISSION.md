# piapro-grab — submission brief

## 0. Why this, why now

piapro.jp is Crypton Future Media's official Vocaloid/Hatsune Miku
community site -- music, illustrations, text, and 3D models, the same
general "community uploads that could vanish anytime" shape as this
warrior family's bowlroll.net/tstorage.info siblings, and structurally
the closest match among the sites surveyed for this family (ogauploader.com
and uploader.jp are generic file lockers; piapro.jp is a dedicated
creative-work community site). Already tracked on the ArchiveTeam wiki,
listed with "Archiving status: Unknown" -- no evidence of an existing
effort was found. One real, confirmed, unrecoverable data-loss precedent
exists for this exact site: reupload history on `/ex_content/*` was
deleted at some point in 2023 (per the ArchiveTeam wiki page, judging from
Wayback Machine capture gaps), so content here is not hypothetically at
risk -- it has already happened once.

## 1. What this project is, in brief

Two repos, mirroring this warrior family's other `*-grab` projects:

* **`piapro-grab`** (this repo) -- the warrior pipeline. `piacore.py`
  archives one content page (any of the 4 types) plus whatever bytes are
  publicly reachable; `pipeline.py` wires that into a seesaw pipeline
  producing `.warc.zst`/`.warc.gz`.
* **`piapro-items`** -- the seeder. Walks each of the site's four
  content-type sections (`/music/`, `/illust/`, `/text/`, `/3dm/`), each
  paginated by a plain page number with a clean HTTP 404 past the end.

## 2. Access model, confirmed per content type

The "download" action is a `prompt_login_link` (gated) on every single
content type -- confirmed live against a real example of each:

| type | public without login | gated (never attempted) |
|---|---|---|
| music | full low-bitrate preview stream (3.9-4.5 MB, real tracks) | lossless/original download |
| illustration | downscaled preview image | full-resolution original |
| 3D model | rendered thumbnail image | the model file itself (zip/mpo/x) |
| text | title, tags, a short excerpt | the full body text (see §3) |

Checked specifically for a DeviantArt-style bypass (that project's own
`image.operations` CDN token permits arbitrary crop windows up to the
real native resolution even for an anonymous request, letting this
warrior family's deviantart-grab sibling reconstruct full images without
a download permission) -- **no equivalent exists here, confirmed live**:
`cdn.piapro.jp` (the public preview host) is a plain Amazon S3 bucket
behind CloudFront serving fixed, individually pre-generated derivative
files at exact, non-guessable paths -- every probed variant (a different
resolution suffix, no suffix, `thumb_l`/`orig`/`original`/`full` path
prefixes) returned a flat S3 `AccessDenied` for "no such object", not a
dynamic resize. The real download host, `dl.piapro.jp` (named in the
ArchiveTeam wiki's own existing notes on this site), is a **CloudFront
signed-URL/signed-cookie distribution**: a probed real audio path
returned `MissingKey: Missing Key-Pair-Id query parameter or cookie
value` -- AWS's standard signature-based access control, cryptographically
unforgeable without the server's own private key, minted only for an
authenticated session. There is no capped-but-usable token handed to
anonymous requests here the way DeviantArt's is -- an anonymous request
gets no token at all, and the preview/original files are architecturally
unrelated (different host, no shared signing scheme), not a smaller
window of the same resource.

## 2a. Comments: the one thing that is NOT login-gated

Unlike every content type's own "download" action, the comment-list
endpoint (`/content/comment_list/<long-id>/<page>`) carries no login gate
at all -- confirmed live against a real example with 49 real comments,
fetched completely and anonymously across all its pages, with zero
prompt-login responses anywhere in the process. The endpoint is keyed by
the content's LONG id (e.g. `7dmd2bhuamx9z5a2`), not the short one
(`v2aB`) used everywhere else on this project and never itself linked
from a short-id content page -- recovered instead from the content page's
own media filename (confirmed live: the long id is embedded in the
preview image/mp3 CDN URL). `piacore.archive_content()` fetches every
comment whenever a content page reports a nonzero count.

## 3. A real, confirmed content-availability gap: "text" excerpts

A real post's own stated character count (3,087) is roughly 60x longer
than what an anonymous request actually receives: the excerpt shown is
real but partial, and a direct search of the full raw HTML response for
any trace of the remaining text found none, with no AJAX/API endpoint
found for it either. This is not this project failing to unfold a
client-side "see more" toggle -- the remaining text is not present
anywhere in what gets sent to an anonymous request. Recorded here plainly
as a real, confirmed gap rather than silently treating the excerpt as if
it were the complete work.

## 4. Discovery: four independent, cleanly-bounded page walks

Confirmed live, 2026-12-02, each section's own pager states a real last
page number, 30 items/page:

| content type | pages | estimated items |
|---|---:|---:|
| music | 8,546 | ≈ 256,000 |
| illustration | 15,362 | ≈ 461,000 |
| text | 8,511 | ≈ 255,000 |
| 3D model | 11 | ≈ 330 |
| **total** | | **≈ 973,000** |

A page past the real last one returns a clean HTTP 404 (confirmed live
for every section) -- a numbered-page stop condition, not a
content-comparison heuristic, so it carries none of the self-referential-
link risk this warrior family's gaia-grab sibling found and fixed in its
own HTML-scraped pagination.

One real quirk, confirmed live and documented in `piapro_items.py`'s own
module docstring so it isn't rediscovered the hard way: `/illust/`'s own
pager links carry a query string that silently drops any other filter
param that was present when the pager itself is clicked through (a
mistaken `?3dm=1`, which looked like a content-type filter from a 3D
model page's own "category" link, but is actually an unrelated
character-category filter). This seeder never follows a pager's own
href -- it always constructs `?page=N` directly, confirmed live to be
unaffected (`/3dm/?page=2` and `/3dm/?follow=0&ai=1&page=2` return
byte-identical listings).

**Verified directly, not just estimated**: a full, complete walk of the
3D model section (the smallest) ran end to end against the live site,
discovering exactly 315 real content ids across all 11 real pages with
zero duplicates, and correctly stopped incrementally on a second run with
no new ids found. A bounded walk of the other three (larger) sections
confirmed each discovers real, distinct ids too -- verified by directly
archiving a sample id from each of the four sections afterward and
confirming each one's `kind` field (parsed independently from the content
page's own title) matched the section it was discovered in.

## 5. Test status

```
$ python3 tests/test_core.py      # 15 test functions, all pass
$ python3 tests/test_pipeline.py  # 8 test functions, all pass
```

(`piapro-items` has its own `tests/test_items.py`, 5 test functions, all
pass.) All three suites are fully offline (mocked HTML responses, stubbed
seesaw) and pass on a fresh clone.

**Live-verified, not just unit-tested**: `piacore.archive_content()` was
run directly against the real site for a real example of each of the 4
content types during development -- correct metadata parsing (title,
creator, tags, type-specific fields) confirmed for all four; preview-
image fetch confirmed for all four; a music item's full preview mp3
stream (4.5 MB) confirmed fetched and byte-counted; a real example with
49 real comments confirmed fetched completely and correctly across all
its pages; a nonexistent content id correctly returned `not_found`; the
resulting WARC confirmed to carry proper response/request record pairs
for every real HTTP transaction via `warcio`'s own `ArchiveIterator`.

**The actual, unmodified ArchiveTeam Warrior appliance (`run-warrior3`)
was run against this project, live, end to end** -- the same standard
this warrior family's bowlroll.net/tstorage.info/gaia-grab/tieba-grab
siblings' SUBMISSION.md documents, reusing the exact same mock-tracker/
real-rsync-daemon harness (implementing the real protocol read directly
from `seesaw/tracker.py`: `POST .../request`, `POST .../upload`,
`POST .../done`). Only those AT-infrastructure endpoints were mocked; the
live piapro.jp site was left completely untouched. Result: registered,
archived two real items live (a 3D model and a music track with its full
4.5 MB preview), uploaded valid WARCs via the real rsync daemon under the
correct naming convention, got a tracker `done` confirmation for both.
The WARCs pass `warcio check`. (This round also caught and fixed a real,
separate bug: the WARC's own `software` field had been copied from a
template and still said `tstorage-grab`.)

**Outlink extraction/backfeed added after this round of validation**,
matching every one of this warrior family's older siblings: a content
item's description, tags, and comment bodies are now scanned for
external links (`piacore.extract_outlinks()`), written to a WARC
`resource` record/sidecar file, and optionally fed live into
ArchiveTeam's URLs project via `warcutil.submit_backfeed()` when an
operator sets `PIA_URLS_BACKFEED_KEY` (off by default, same convention
as README.md documents). This project's own implementation already
includes a fix for a real bug a sibling project (`newsmth-grab`)
surfaced while adding the identical feature: `urlsplit()` can raise
`ValueError` ("Invalid IPv6 URL") on some real URL-shaped text instead of
just finding no hostname, which would otherwise crash the whole archive
call -- guarded against here from the start, with a regression test.

## 6. Still open

* **No real tracker, channel, or project id.** `piapro-items`' output is
  a seed file an ArchiveTeam admin would need to load into a real
  tracker queue.
* **Text content's full body** (see §3) is a real, confirmed gap with no
  known workaround from an anonymous request.
* **Corpus-size estimate (§4) is from each section's own page-count
  footer**, not an independent sample -- cheap to cross-check (one extra
  page fetch per section) but not yet done as a second, independent
  measurement.
