# piapro-grab

An ArchiveTeam-style warrior pipeline for [piapro.jp](https://piapro.jp/),
Crypton Future Media's (the developers of Vocaloid Hatsune Miku) official
user-generated-content site for the Vocaloid/Vocaloid-character community.
Companion seeder: `piapro-items`. This is a new, independent project
proposal -- it has not gone through ArchiveTeam's review process. Already
tracked on the [ArchiveTeam wiki](https://wiki.archiveteam.org/index.php/Piapro),
listed with "Archiving status: Unknown" -- no evidence of an existing
effort was found.

## Scope

Every content page's metadata (title, creator, post date, view count,
tags, category, and type-specific fields) across all four of the site's
own content types -- music, illustrations, text, and 3D models -- plus
whatever bytes are publicly reachable without an account:

* **Music**: the full low-bitrate preview stream (confirmed live, 3.9-4.5
  MB for real tracks, not a short snippet).
* **Illustrations / 3D models**: a downscaled preview/thumbnail image.
* **Text**: title, tags, and a short excerpt only -- the full body is not
  publicly reachable (see "What is NOT archived" below).

The "download" (original/full-resolution) action is login-gated on every
single content type (confirmed live against a real example of each) and
is never attempted -- the same "never bypass an access control" rule
every project in this family follows. Checked specifically for a
DeviantArt-style bypass (that project's CDN hands out a capped-but-usable
token to anonymous requests, letting the native resolution be
reconstructed without a real download permission) -- **no equivalent
exists here**: the real download host (`dl.piapro.jp`) is a CloudFront
signed-URL/signed-cookie distribution, confirmed live via a real
`MissingKey` response, cryptographically unforgeable without the
server's own private key; the public preview host is an architecturally
separate, fixed-file S3 bucket with no dynamic resize parameter to
escalate. See `SUBMISSION.md` §2 for the full technical detail. **Comments, by contrast, carry no
login gate at all** -- confirmed live: a real example with 49 real
comments was fetched completely, anonymously, via the site's own
comment-list endpoint, with zero prompt-login responses anywhere in the
process. Every comment's author, body, and date is archived whenever a
content page reports any.

External links found in a content item's description, tags, or comments
are also collected (`outlinks` -- candidates for ArchiveTeam's **URLs**
project, tracker `urls`, IA collection `archiveteam_urls` -- not the
older, unrelated URLTeam project -- see `piacore.extract_outlinks()`).
ArchiveTeam's real, official `*-grab` projects feed these into the URLs
project automatically, at archive time, via a live backfeed API
(`POST https://v1.api.tracker.archiveteam.org/backfeed/legacy/<key>`, confirmed
directly from `deviantart-grab`/`reddit-grab`/`subscene-grab`/
`bufftoon-grab`/`youtube-grab`'s own source) -- this pipeline implements
the identical mechanism (`warcutil.submit_backfeed()`, wired in via
`PIA_URLS_BACKFEED_KEY`), but ships it **off by default**, because
`<key>` is a project-and-queue-specific credential only ArchiveTeam
issues once a project is actually registered, and this one isn't. Without
a key, outlinks fall back to the sidecar/WARC `resource` record they've
always gotten.

## How it works

Traced live, not guessed:

```
GET  /t/<id>              a content page: title (prefixed with its type --
                           "オンガク「title」" for music, "イラスト「title」"
                           for illustrations, "テキスト「title」" for text,
                           "3Dモデル「title」" for 3D models), creator
                           (username + avatar + display name), post date,
                           view count, tags, category, and type-specific
                           fields (illustration: pixel dimensions; music:
                           duration; text: character count; 3D model: file
                           type + size)
GET  /content/comment_list/<long-id>/<page>
                           every real comment (author, body, date), fully
                           public -- confirmed live, no login gate at all,
                           unlike every type's own "download" action. Keyed
                           by the content's LONG id, not the short one used
                           everywhere else on this project; the long id is
                           recovered from the content page's own media
                           filename (confirmed live: embedded in the
                           preview image/mp3 URL), since it is never
                           otherwise linked from a short-id page.
GET  /music/?page=N       GET  /illust/?page=N
GET  /text/?page=N        GET  /3dm/?page=N
                           each content type's own section, paginated by a
                           plain page number; a page past the real last one
                           returns a clean HTTP 404 (confirmed live for
                           every section) -- a reliable stop condition with
                           no self-referential-link risk.
```

A nonexistent content id returns a clean HTTP 404 with the real title
"piapro | 見つかりませんでした" -- no "always 200" anti-pattern to work
around.

**What is NOT archived:**
* The original/full-resolution file for any content type (login-gated,
  confirmed live).
* The full text of a "text" item: only a short excerpt is server-rendered
  at all -- confirmed live against a real post whose own stated character
  count (3,087) is roughly 60x longer than the excerpt actually delivered
  in the page's raw HTML (searched for the remaining text directly: not
  present anywhere in the response, no AJAX/API endpoint found for it
  either). This is not a UI-only "see more" toggle this project failed to
  unfold -- the data genuinely is not in what an anonymous request
  receives.

### Before you run this: concurrency and IP visibility

**Recommended concurrency: 2**, a conservative default pending real-world
reports. Running this exposes your IP to piapro.jp/its CDN hosts
(`cdn.piapro.jp`, `res.piapro.jp`) and to whatever tracker/rsync target
you configure, same as any crawler.

## Setup instructions

### Docker (recommended)

```
docker build -t piapro-grab .
docker run piapro-grab --concurrent 2 YOURNICKHERE
```

### Without Docker

```
pip install -r requirements.txt
python3 -c "import sysconfig,shutil; p=sysconfig.get_paths()['purelib']; \
  shutil.copy('_py310_compat.py', p); \
  open(p+'/_py310_compat.pth','w').write('import _py310_compat')"
run-pipeline --concurrent 2 pipeline.py YOURNICKHERE
```

### Optional: live outlinks submission to ArchiveTeam's URLs project

Unset by default -- outlinks stay sidecar/WARC-only. If this project is
ever registered with ArchiveTeam and issued its own backfeed key for the
URLs project's queue (see "Scope" above for what that key actually is and
why a real one can't be hardcoded here), set it to turn on live,
per-batch submission:

```
export PIA_URLS_BACKFEED_KEY="urls-the-real-key-archiveteam-issued-this-project"
```

Never set this to another project's real key (e.g. deviantart-grab's own,
visible in its public source) -- that submits this project's discovered
outlinks into a live production queue under someone else's project
identity, without authorization.

## Tests

```
pip install warcio zstandard
python3 tests/test_core.py tests/test_pipeline.py
```

Both fully offline (mocked HTML responses / stubbed seesaw). Run
`piacore.py` directly against the live site to exercise the real network
path:

```
python3 -c "import piacore; print(piacore.archive_content('v2aB', '/tmp/out', log=print))"
```

## Corpus size: a real estimate, not a guess

Each section's own pager states a real last-page number (confirmed live,
2026-12-02, 30 items/page observed for every section):

| content type | pages | estimated items |
|---|---:|---:|
| music | 8,546 | ≈ 256,000 |
| illustration | 15,362 | ≈ 461,000 |
| text | 8,511 | ≈ 255,000 |
| 3D model | 11 | ≈ 330 |
| **total** | | **≈ 973,000** |

An order-of-magnitude figure from page counts, not an exact one -- a
section's own per-page item count can vary slightly near the end.
Verified against all four section walkers directly, not just estimated:
a full walk of the (small) 3D model section completed end to end,
discovering exactly 315 real ids across all 11 pages with zero
duplicates; a bounded walk of the other three sections confirmed each one
discovers real, distinct, correctly-typed content (verified by directly
archiving a sample id from each section afterward).

See `SUBMISSION.md` for the full reviewer brief.

## Other problems

This hasn't gone through ArchiveTeam's review process yet -- there is no
official channel for it. Open an issue here in the meantime.
