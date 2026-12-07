"""Self-check, run inside the container: python test_news.py"""

import os

os.environ["NEWS_DB"] = ":memory:"

import asyncio
import base64
import gzip
import io
import json
import tempfile
import threading
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import news

UTC = timezone.utc
SOURCES = news.SOURCES
FETCH = news.fetch  # test_collect replaces it

RSS = b"""<?xml version="1.0"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>
<item><title>Brand in Zwolle &amp; omgeving</title><atom:link href="https://x.nl/feed" rel="self"/>
  <link>https://x.nl/a</link><description><![CDATA[<p>Een <b>grote</b> brand.</p>]]></description>
  <pubDate>Tue, 22 Sep 2026 10:00:00 +0200</pubDate></item>
<item><title>No link</title></item>
<item><title>Script link</title><link>javascript:alert(1)</link></item>
<item><title>Photo caption</title><link>https://f24.com/p</link><description>Kept</description>
  <source url="https://f24.com">&#169; Reuters</source></item>
<item><title>Storm hits coast - Reuters</title><link>https://news.google.com/rss/articles/abc</link>
  <description>Storm hits coast Reuters</description><source url="https://www.reuters.com">Reuters</source></item>
</channel></rss>"""

ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title type="html">A &amp;amp; B</title>
<link rel="alternate" href="https://y.com/b"/><summary>Short</summary><published>2026-09-22T08:00:00Z</published></entry></feed>"""

RDF = b"""<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/"
  xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><title>DW</title></channel>
<item><title>C</title><link>https://dw.com/c</link><dc:date>2026-09-22T09:00:00+00:00</dc:date></item></rdf:RDF>"""


def test_parse():
    rss = news.parse_feed(RSS)
    assert [a["url"] for a in rss] == ["https://x.nl/a", "https://f24.com/p", "https://news.google.com/rss/articles/abc"], rss
    assert rss[0]["title"] == "Brand in Zwolle & omgeving"
    assert rss[0]["summary"] == "Een grote brand."
    assert rss[0]["published"] == datetime(2026, 9, 22, 8, tzinfo=UTC)
    assert (rss[1]["outlet"], rss[1]["summary"]) == (None, "Kept"), "a <source> that isn't the title's outlet is ignored"
    assert rss[2] | {"published": None} == dict(url="https://news.google.com/rss/articles/abc", title="Storm hits coast",
                                                 summary="", published=None, outlet="Reuters")
    [atom] = news.parse_feed(ATOM)
    assert (atom["url"], atom["title"], atom["summary"]) == ("https://y.com/b", "A & B", "Short")
    assert atom["published"] == datetime(2026, 9, 22, 8, tzinfo=UTC)
    [rdf] = news.parse_feed(RDF)
    assert (rdf["url"], rdf["published"]) == ("https://dw.com/c", datetime(2026, 9, 22, 9, tzinfo=UTC))


def test_outlet_key():
    assert news.outlet_key("telegraaf.nl") == news.outlet_key("De Telegraaf")
    assert news.outlet_key("de Stentor") == news.outlet_key("De Stentor")
    assert news.outlet_key("cbsnews.com") == news.outlet_key("CBS News")
    assert news.outlet_key("NRC - Nieuws, achtergronden") == news.outlet_key("NRC")
    assert news.outlet_key("w3.newsmax.com") == news.outlet_key("Newsmax")
    assert news.outlet_key("NOS") != news.outlet_key("NOS Sport")


def test_sources():
    sources, names, _ = news.load_sources()
    for source in sources:
        assert names[news.outlet_key(source["name"])] == source["name"], f"{source['name']} collides with another name"
    rated = [name for group in tomllib.loads(SOURCES.read_text())["lean"].values() for name in group]
    assert len(news.leans()) == len(rated), "each outlet has one lean"
    assert set(news.leans()) <= set(names), "every rated outlet is one of the sources"
    assert {s["region"] for s in sources} == set(news.REGIONS) | {None}


def test_source_count():
    story = [("AD", "Brand in Zwolle"), ("Tubantia", "Brand in  zwolle"), ("De Stentor", "Brand in Zwolle"),
             ("NOS", "Grote brand in Zwolle"), ("NOS", "Brand in Zwolle geblust")]
    assert news.source_count(story) == 2, "identical headlines from sister papers count once"
    chained = [("AD", "X"), ("Tubantia", "X"), ("AD", "Y"), ("De Stentor", "Y"), ("NOS", "Z")]
    assert news.source_count(chained) == 2
    lean = {news.outlet_key("AD"): "center", news.outlet_key("NOS"): "center"}
    copies_first = [("Tubantia", "Brand in Zwolle"), ("AD", "Brand in Zwolle"), ("NOS", "Grote brand"), ("RTV Oost", "Brand")]
    assert news.lean_counts(copies_first, lean) == {"left": 0, "center": 2, "right": 0}, \
        "a group of copies takes the lean of its rated outlet, whoever published first"


def test_collect():
    t = news.now()

    def item(url, title, outlet=None, age=timedelta(hours=1)):
        return dict(url=url, title=title, summary="", published=t - age, outlet=outlet)

    feeds = {
        "https://t.nl/rss": ([item("https://t.nl/a", "Kabinet valt"), item("https://t.nl/opinie/b", "Waarom het viel"),
                              item("https://t.nl/old", "Oud nieuws", age=timedelta(days=5))], None),
        "https://news.google.com/rss": ([item("https://news.google.com/x", "Kabinet valt", "telegraaf.nl"),
                                         item("https://news.google.com/y", "Opinion | Cabinet falls", "BBC"),
                                         item("https://news.google.com/z", "Rams win", "Rams Wire")], None),
        "https://broken.nl/rss": ([], "HTTPError: HTTP Error 404: Not Found"),
        "https://dw.com/rss": ([item("https://dw.com/a", "Listed outlets are never ignored")], None),
    }
    news.fetch = lambda source: feeds[source["url"]]
    with tempfile.TemporaryDirectory() as tmp:
        news.SOURCES = Path(tmp, "sources.toml")
        news.SOURCES.write_text("""ignore = ["* Wire"]
NL = [{ name = "De Telegraaf", url = "https://t.nl/rss" }, { name = "Google News: NL", url = "https://news.google.com/rss" },
      { name = "The Daily Wire", url = "https://dw.com/rss" }]
Topics = [{ name = "Broken", url = "https://broken.nl/rss" }]
[aliases]
"BBC" = "BBC News"
""")
        db = news.connect()
        news.collect(db)
    assert db.execute("SELECT url, outlet, region, opinion FROM articles ORDER BY url").fetchall() == [
        ("https://dw.com/a", "The Daily Wire", "NL", 0),  # matches "* Wire" but is a listed outlet
        ("https://news.google.com/y", "BBC News", "NL", 1),  # alias applied, opinion from the headline label
        ("https://t.nl/a", "De Telegraaf", "NL", 0),  # the Google copy of this headline was dropped as a duplicate
        ("https://t.nl/opinie/b", "De Telegraaf", "NL", 1),  # opinion from the URL; the old item and Rams Wire are gone
    ]
    assert db.execute("SELECT name, error FROM sources WHERE error IS NOT NULL").fetchall() == [
        ("Broken", "HTTPError: HTTP Error 404: Not Found")]


def test_collect_deadline():
    def fetch(source):
        if source["name"] == "Slow":
            time.sleep(2)
        return [dict(url=source["url"] + "/a", title=source["name"], summary="", published=None, outlet=None)], None

    news.fetch, news.COLLECT_WITHIN = fetch, 1
    with tempfile.TemporaryDirectory() as tmp:
        news.SOURCES = Path(tmp, "sources.toml")
        news.SOURCES.write_text('NL = [{ name = "Slow", url = "https://slow.nl" }, { name = "Fast", url = "https://fast.nl" }]\n')
        db = news.connect()
        started = time.monotonic()
        news.collect(db)
        assert time.monotonic() - started < 1.9, "collect doesn't wait for a slow feed"
        time.sleep(1.5)  # the slow feed finishes after collect has moved on
    assert db.execute("SELECT name, error FROM sources ORDER BY name").fetchall() == [
        ("Fast", None), ("Slow", "no answer within 1 s")]
    assert db.execute("SELECT outlet FROM articles").fetchall() == [("Fast",)]
    news.COLLECT_WITHIN = 120


def test_group():
    directions = {"a1": [1, 0, 0], "a2": [0.95, 0.31, 0], "b1": [0, 1, 0], "old": [1, 0, 0], "a3": [0.95, 0.31, 0]}
    news.embed = lambda texts: np.array([directions[t.split()[0]] for t in texts], np.float32)
    db = news.connect()
    t0 = news.now() - timedelta(hours=10)

    def add(title, published):
        db.execute("INSERT INTO articles(url, outlet, region, title, summary, published, opinion) VALUES (?,?,?,?,?,?,0)",
                   (f"https://x.nl/{title.split()[0]}", "NOS", "NL", title, "", news.iso(published)))

    def story(key):
        return db.execute("SELECT story FROM articles WHERE url = ?", (f"https://x.nl/{key}",)).fetchone()[0]

    add("old story", t0 - timedelta(days=5))
    add("a1 fire", t0)
    add("a2 fire", t0 + timedelta(hours=1))
    add("b1 <script>alert(1)</script>", t0 + timedelta(hours=2))
    news.group(db)
    assert story("a1") == story("a2"), "similar articles share a story"
    assert story("b1") != story("a1"), "different articles get separate stories"
    assert story("old") != story("a1"), "a story closes after OPEN_FOR"

    add("a3 fire", t0 + timedelta(hours=3))
    news.group(db)
    assert story("a3") == story("a1"), "a later run joins an existing story"
    assert db.execute("SELECT n FROM stories WHERE id = ?", (story("a1"),)).fetchone()[0] == 3

    news.index(db)
    news.regroup(db)
    assert story("a1") == story("a2") == story("a3") != story("b1"), "regroup rebuilds the same stories"
    assert db.execute("SELECT COUNT(*) FROM search_index").fetchone() == (0,), "and the search index starts over"
    assert db.execute("SELECT COUNT(*) FROM stories s WHERE n != (SELECT COUNT(*) FROM articles WHERE story = s.id)"
                      ).fetchone()[0] == 0

    page = news.render(db)
    assert "<script>alert(1)" not in page and "&lt;script&gt;alert(1)" in page


def test_same_news():
    # y1 and v1 come close to x1 (0.55, 0.52) and w1 to y1 (0.58), none close enough to join; z1 is near nothing.
    directions = {"x1": [1, 0, 0], "y1": [0.55, 0.835, 0], "w1": [0, 0.7, 0.714], "v1": [0.52, -0.854, 0],
                  "z1": [0, 0, -1], "u1": [0.8, 0, 0.6]}
    news.embed = lambda texts: np.array([directions[t.split()[0]] for t in texts], np.float32)
    db = news.connect()
    t0 = news.now() - timedelta(hours=10)

    def add(key, hours):
        db.execute("INSERT INTO articles(url, outlet, region, title, summary, published, opinion) VALUES (?,?,?,?,?,?,0)",
                   (f"https://x.nl/{key}", "NOS", "NL", f"{key} news", "", news.iso(t0 + timedelta(hours=hours))))

    def story(key):
        return db.execute("SELECT story FROM articles WHERE url = ?", (f"https://x.nl/{key}",)).fetchone()[0]

    add("x1", 0)
    news.group(db)
    for hours, key in enumerate(["y1", "w1", "v1", "z1"], 1):
        add(key, hours)
    asked = []

    def claude(model, system, payload, schema, effort):
        assert schema == news.SCHEMAS["same"] and effort == news.TAG_EFFORT and news.FORMATS["same"] in system
        asked.append(payload)
        return json.dumps({"items": [{"key": "n1", "same": "n1e1", "event": "x"}, {"key": "n2", "same": "n2e1", "event": "x"},
                                     {"key": "n3", "same": "none", "event": ""}]}), 0.01

    original, news.call_claude = news.call_claude, claude
    os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = "test"
    news.group(db)
    assert asked == [{"items": [
        {"key": "n1", "articles": ["y1 news"], "earlier": [{"key": "n1e1", "articles": ["x1 news"]}]},
        {"key": "n2", "articles": ["w1 news"], "earlier": [{"key": "n2e1", "articles": ["y1 news"]}]},
        {"key": "n3", "articles": ["v1 news"], "earlier": [{"key": "n3e1", "articles": ["x1 news"]}]}]}], \
        "only new stories close to an earlier open one are asked about"
    assert story("y1") == story("x1"), "a new story joins the earlier one Claude calls the same news"
    assert story("w1") == story("x1"), "and one joining that new story ends up in the same place"
    assert story("v1") != story("x1") and story("z1") not in (story("x1"), story("v1"))
    assert db.execute("SELECT COUNT(*) FROM stories").fetchone() == (3,), "no rows for the stories that joined"
    assert db.execute("SELECT n FROM stories WHERE id = ?", (story("x1"),)).fetchone() == (3,)
    assert db.execute("SELECT claude_usd FROM spend").fetchone() == (0.01,)

    del os.environ["CLAUDE_CODE_OAUTH_TOKEN"]
    add("u1", 5)
    news.group(db)
    assert len(asked) == 1 and story("u1") != story("x1"), "without Claude, grouping works as before"
    news.call_claude = original


def add_article(db, aid, story, outlet, title, opinion=0, lang="en", summary="", age=timedelta(hours=1)):
    db.execute("INSERT INTO articles(id, url, outlet, region, title, summary, published, opinion, lang, story)"
               " VALUES (?,?,?,?,?,?,?,?,?,?)",
               (aid, f"https://x.nl/{aid}", outlet, "NL", title, summary, news.iso(news.now() - age), opinion, lang, story))


def test_translate_before_grouping():
    os.environ["MISTRAL_API_KEY"] = "test"
    db = news.connect()
    add_article(db, 1, None, "NOS", "Kabinet valt", lang="nl", summary="Het kabinet is gevallen.")
    add_article(db, 2, None, "BBC", "Dutch cabinet falls", summary="The Dutch cabinet has fallen.")

    def fake(model, system, payload, max_tokens):
        assert model == news.TRANSLATOR and [i["id"] for i in payload["items"]] == [1], "only Dutch articles"
        return json.dumps({"items": [{"id": 1, "title": "Cabinet falls", "text": "The cabinet has fallen."}]}), (100, 50)

    embedded = []
    news.call_mistral = fake
    news.embed = lambda texts: embedded.extend(texts) or np.array([[1, 0, 0]] * len(texts), np.float32)
    news.group(db)
    assert db.execute("SELECT title_en FROM articles WHERE id = 1").fetchone() == ("Cabinet falls",)
    assert sorted(embedded) == ["Cabinet falls. The cabinet has fallen.", "Dutch cabinet falls. The Dutch cabinet has fallen."]
    del os.environ["MISTRAL_API_KEY"]

    os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = "test"
    add_article(db, 3, None, "NOS", "Storm raast over kust", lang="nl")
    original = news.call_claude

    def claude(model, system, payload, schema, effort):
        assert model == news.CLAUDE_WRITER and schema == news.SCHEMAS["translate"] and [i["id"] for i in payload["items"]] == [3]
        return json.dumps({"items": [{"id": 3, "title": "Storm rages over coast", "text": ""}]}), 0.01

    news.call_claude = claude
    news.group(db)
    assert db.execute("SELECT title_en FROM articles WHERE id = 3").fetchone() == ("Storm rages over coast",), \
        "Claude translates without a Mistral key"
    news.call_claude = original
    del os.environ["CLAUDE_CODE_OAUTH_TOKEN"]


def test_language_backfill():
    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp, "old.db"))
        old = news.sqlite3.connect(path)
        old.execute("CREATE TABLE articles(id INTEGER PRIMARY KEY, url TEXT UNIQUE, outlet TEXT, region TEXT, title TEXT,"
                    " summary TEXT, published TEXT, opinion INTEGER, vec BLOB, story INTEGER)")
        old.executemany("INSERT INTO articles(url, outlet, region) VALUES (?, ?, ?)",
                        [("https://a", "RTV Oost", "Zwolle"), ("https://b", "CNN", "US"), ("https://c", "Tweakers", None),
                         ("https://d", "NL Times", "NL")])
        old.commit()
        old.close()
        db = news.connect(path)
        news.SOURCES = SOURCES
        news.translate(db)  # nothing recent to translate, so no request goes out
        assert db.execute("SELECT lang FROM articles ORDER BY id").fetchall() == [("nl",), ("en",), ("nl",), ("en",)], \
            "regions decide the language, except where sources.toml says otherwise"


def test_mistral_articles():
    now = news.iso(news.now())
    rows = [(1, 1, "1Zwolle", now, 0, "Brand bij rechtbank", "", 0, None, "https://1zwolle.nl/1"),
            (1, 2, "Weblog Zwolle", now, 0, "Brand bij rechtbank", "Kort ontruimd.", 0, None, "https://weblogzwolle.nl/2"),
            (1, 3, "SCMP", now, 0, "Actress dies", "Died of an overdose.", 0, None, "https://scmp.com/3"),
            (1, 4, "PBS", now, 0, "Actress dies", "Found at home.", 0, None, "https://pbs.org/4")]
    merged, scmp, pbs = news.mistral_articles(rows)
    assert (merged["ids"], merged["text"], merged["also_in"]) == ([1, 2], "Kort ontruimd.", ["Weblog Zwolle"]), \
        "a copy without a teaser merges into one with a teaser, keeping the longest"
    assert merged["url"] == "https://weblogzwolle.nl/2", "the link of the copy whose teaser is kept"
    assert (scmp["ids"], pbs["ids"]) == ([3], [4]), "the same headline over different teasers isn't a copy"


def test_fetch_page():
    sentence = "De gemeente Zwolle bouwt een nieuwe brug over de IJssel, de ‘Zwolse brug’, die in 2028 klaar moet zijn. "
    # Distinct per paragraph: trafilatura deduplicates identical blocks, so repeats would collapse under the floor.
    body = "".join(f"<p>Alinea {i}. {sentence * 3}</p>" for i in range(8))  # ~2.6k chars of real article
    page = ('<html><head><meta charset="utf-8"><meta property="og:image" content="/lead.jpg">'
            '<title>Brug</title></head><body><nav>Home | Nieuws | Sport</nav>'
            f'<article><h1>Nieuwe brug</h1>{body}<figure><img src="https://krant.nl/foto.jpg" alt="brug"></figure></article>'
            '<div id="comments" class="comments"><h3>Reacties</h3><p>Jan: Die brug komt er nooit, wedden?</p></div>'
            "<footer>© 2026 De Krant</footer></body></html>")
    stub = '<html><body><article><h1>Nieuwe brug</h1><p>%s</p></article></body></html>' % sentence  # one line only
    paid = page.replace("<title>", '<script type="application/ld+json">{"isAccessibleForFree": false}</script><title>')
    # fetch_page's network is stubbed here; the real SSRF-hardened get_guarded is exercised in test_fetch_hardening.
    served = {}
    guarded, news.get_guarded = news.get_guarded, lambda url, allow_private=False: (url, served[url])
    try:
        served["https://krant.nl/a"] = page.encode()
        got = news.fetch_page("https://krant.nl/a")
        assert got is not None, "a real article is kept"
        assert "de ‘Zwolse brug’" in got.text and "Sport" not in got.text and "De Krant" not in got.text, got.text
        assert "wedden" not in got.text, "reader comments aren't the article"
        assert got.lead_image == "https://krant.nl/lead.jpg", ("og:image, made absolute", got.lead_image)
        assert any(b["t"] == "img" and b["x"] == "https://krant.nl/foto.jpg" for b in got.blocks), "inline image kept"
        served["https://krant.nl/stub"] = stub.encode()
        assert news.fetch_page("https://krant.nl/stub") is None, "a stub under the floor is not the article"
        assert news.fetch_page("https://krant.nl/a", got.text) is None, "body no longer than ~2x the teaser is rejected"
        served["https://krant.nl/paid"] = paid.encode()
        assert news.fetch_page("https://krant.nl/paid") is not None, "a paid-marked page with a real body is kept now"
        wall = f"https://{news.CONSENT_WALL}/consent"
        target = "https://krant.nl/real"
        served[wall] = ("<script>const callbackUrl = new URL(decodeURIComponent('"
                        + urllib.parse.quote(target, safe="") + "'))</script>").encode()
        served[target] = page.encode()
        assert news.fetch_page(wall) is not None, "past the cookie wall by its own link"
        cap, news.READER_MAX = news.READER_MAX, 800
        assert len(news.fetch_page("https://krant.nl/a").text) <= 800, "stored text is capped at the reader cap"
        news.READER_MAX = cap
    finally:
        news.get_guarded = guarded

    urlopen = news.urllib.request.urlopen
    google = {"https://news.google.com/articles/CBMiabc": b'<c-wiz><div data-n-a-sg="SIG" data-n-a-ts="1790000000"></div>',
              "https://news.google.com/_/DotsSplashUi/data/batchexecute":
                  b')]}\'\n\n[["wrb.fr","Fbv4je","[\\"garturlres\\",\\"https://www.oost.nl/nieuws/1\\",1]",null,null,null,"generic"]]'}
    news.urllib.request.urlopen = lambda request, **_: io.BytesIO(google[request.full_url])
    assert news.google_news_target("https://news.google.com/rss/articles/CBMiabc?oc=5") == "https://www.oost.nl/nieuws/1"
    news.urllib.request.urlopen = urlopen
    served2 = {"https://www.oost.nl/nieuws/1": page.encode()}
    target, news.google_news_target = news.google_news_target, lambda url: "https://www.oost.nl/nieuws/1"
    guarded, news.get_guarded = news.get_guarded, lambda url, allow_private=False: (url, served2[url])
    try:
        assert news.fetch_page("https://news.google.com/rss/articles/CBMiabc") is not None, "read where Google leads"
    finally:
        news.google_news_target, news.get_guarded = target, guarded


def test_fetch_hardening():
    # check_public classifies resolved addresses (R2): loopback/private/link-local/CGNAT/mapped/unspecified refused.
    addr = {"h": "93.184.216.34"}
    gai, news.socket.getaddrinfo = news.socket.getaddrinfo, lambda host, *a, **k: [(0, 0, 0, "", (addr[host], 0))]
    try:
        for ip in ["127.0.0.1", "10.0.0.1", "192.168.1.1", "169.254.1.1", "100.64.0.1", "::1",
                   "::ffff:127.0.0.1", "0.0.0.0", "224.0.0.1", "fec0::1", "192.88.99.1", "127.0.0.1%lo"]:
            addr["h"] = ip
            assert not news.check_public("h"), f"{ip} must be refused"
        addr["h"] = "93.184.216.34"
        assert news.check_public("h"), "a public address is allowed"
    finally:
        news.socket.getaddrinfo = gai
    # R1: non-http(s) schemes are refused, no fetch attempted.
    for bad in ["file:///etc/passwd", "data:text/html,hi", "ftp://x/y", "gopher://x/1", "HTTPS\t://x/"]:
        try:
            news.get_guarded(bad)
            assert False, f"{bad} should be refused"
        except urllib.error.URLError:
            pass
    # R5/R2: a private host is refused unless allow_private is explicitly passed.
    try:
        news.get_guarded("http://127.0.0.1:1/x")
        assert False, "a private host without allow_private must be refused"
    except urllib.error.URLError:
        pass
    # R3: a redirect to a private host is refused mid-chain.
    try:
        news.GuardedRedirect(False).redirect_request(
            urllib.request.Request("https://pub.example/x"), io.BytesIO(b""), 302, "Found", {}, "http://127.0.0.1/evil")
        assert False, "a redirect to a private host must raise"
    except urllib.error.URLError:
        pass
    # Local server with allow_private (the test seam): the ~5MB cap bounds the body (R4); unasked gzip is unpacked.
    import http.server
    body = b"x" * (news.MAX_BYTES + 100_000)
    gz = gzip.compress(b"hello gzip")

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            payload = gz if self.path == "/gz" else body
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        _, data = news.get_guarded(f"http://127.0.0.1:{port}/big", allow_private=True)
        assert len(data) <= news.MAX_BYTES, f"over-cap body returned: {len(data)}"
        _, unzipped = news.get_guarded(f"http://127.0.0.1:{port}/gz", allow_private=True)
        assert unzipped == b"hello gzip", "gzip unpacked"
    finally:
        srv.shutdown()


def test_images():
    import hashlib
    import http.server
    import shutil
    db = news.connect()
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
    served = {"https://krant.nl/ok.png": png,
              "https://krant.nl/evil.svg": b"<svg onload=alert(1)>" + b" " * 200,
              "https://krant.nl/evil.html": b"<!doctype html><script>bad()</script>" + b" " * 200,
              "https://krant.nl/big": b"\x89PNG\r\n\x1a\n" + b"\x00" * news.MAX_BYTES}
    guarded, news.get_guarded = news.get_guarded, lambda url, allow_private=False: (url, served[url])
    tmp, news.IMAGES_DIR = news.IMAGES_DIR, Path(tempfile.mkdtemp())
    try:
        h = news.cache_image(db, "https://krant.nl/ok.png")
        assert h == hashlib.sha256(png).hexdigest(), "named by the sha256 of its exact bytes (R11)"
        assert (news.IMAGES_DIR / h).read_bytes() == png, "the stored file is those exact bytes"
        assert db.execute("SELECT kind, bytes FROM images WHERE hash=?", (h,)).fetchone() == ("png", len(png))
        assert news.cache_image(db, "https://krant.nl/evil.svg") is None, "SVG is not a stored image (R9)"
        assert news.cache_image(db, "https://krant.nl/evil.html") is None, "HTML served as an image is refused (R9)"
        assert news.cache_image(db, "https://krant.nl/big") is None, "a body at/over the cap is not stored (R10)"
        assert list(news.IMAGES_DIR.iterdir()) == [news.IMAGES_DIR / h], "only the one valid image reached the disk"

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), news.Page)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{port}/api/image"
        try:
            r = urllib.request.urlopen(f"{base}?h={h}")
            got = r.read()
            assert hashlib.sha256(got).hexdigest() == h, "served bytes hash to the hash in the URL (R11)"
            assert r.headers["X-Content-Type-Options"] == "nosniff", "nosniff present (R8)"
            assert r.headers["Content-Type"] == "application/octet-stream", "a fixed type, not derived (R8)"
            # R6/R7: anything but an exact 64-char lowercase-hex name is a clean 404, no file access, no traversal.
            for bad in ["", "zz", h.upper(), h[:63], h + "a", h + "%00", "..%2f..%2f" + h, "%2e%2e%2fetc%2fpasswd"]:
                try:
                    urllib.request.urlopen(f"{base}?h={bad}")
                    assert False, f"{bad!r} should be refused"
                except urllib.error.HTTPError as e:
                    assert e.code == 404, (bad, e.code)
            # R7: a symlink named as a valid 64-hex hash but pointing out of the images dir is refused, not followed.
            secret = Path(tempfile.mkdtemp()) / "secret"
            secret.write_bytes(b"SECRET")
            os.symlink(secret, news.IMAGES_DIR / ("a" * 64))
            try:
                urllib.request.urlopen(f"{base}?h={'a' * 64}")
                assert False, "a symlink out of the images dir must 404"
            except urllib.error.HTTPError as e:
                assert e.code == 404, e.code
        finally:
            srv.shutdown()
    finally:
        news.get_guarded = guarded
        shutil.rmtree(news.IMAGES_DIR, ignore_errors=True)
        news.IMAGES_DIR = tmp


def test_fulltext():
    import hashlib
    import shutil
    db = news.connect()
    add_article(db, 1, None, "NRC", "Kabinet valt")                    # a real body with a hero + inline image
    add_article(db, 2, None, "Telegraaf", "Betaalmuur")                # host walls us (403): retry later, back off
    add_article(db, 3, None, "Blog", "Kort")                           # fetched, no usable body: mark 'nostore'
    add_article(db, 4, None, "Oud", "Ouds", age=timedelta(days=5))     # outside OPEN_FOR: never attempted
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
    heropng = b"\x89PNG\r\n\x1a\n" + b"\x01" * 100
    content = news.PageContent(
        blocks=[{"t": "para", "x": "p" * 20}, {"t": "img", "x": "https://nrc.nl/inline.png"}, {"t": "para", "x": "q" * 20}],
        lead_image="https://nrc.nl/hero.png", text="pq")
    imgbytes = {"https://nrc.nl/hero.png": heropng, "https://nrc.nl/inline.png": png}

    def fake_fetch_page(url, teaser="", allow_private=False):
        if url.endswith("/1"):
            return content
        if url.endswith("/2"):
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        return None  # /3: nothing extractable

    def fake_fetch_image(url, allow_private=False):
        data = imgbytes.get(url)
        return (hashlib.sha256(data).hexdigest(), "png", data) if data else None

    fp, fi, tmp = news.fetch_page, news.fetch_image, news.IMAGES_DIR
    news.fetch_page, news.fetch_image, news.IMAGES_DIR = fake_fetch_page, fake_fetch_image, Path(tempfile.mkdtemp())
    hero_h, inline_h = hashlib.sha256(heropng).hexdigest(), hashlib.sha256(png).hexdigest()
    try:
        news.fulltext(db)
        state, stored, hero = db.execute("SELECT fetch_state, fulltext, hero FROM articles WHERE id = 1").fetchone()
        blocks = json.loads(stored)["blocks"]
        assert state == "text" and hero == hero_h, "stored, hero is the lead image's hash"
        assert [b for b in blocks if b["t"] == "img"] == [{"t": "img", "x": inline_h}], "inline image rewritten to its hash"
        assert [b["x"] for b in blocks if b["t"] == "para"] == ["p" * 20, "q" * 20], "paragraphs kept in order"
        assert (news.IMAGES_DIR / hero_h).read_bytes() == heropng, "hero file written by its hash"
        assert sorted(r[0] for r in db.execute("SELECT hash FROM images")) == sorted([hero_h, inline_h])
        assert db.execute("SELECT fetch_state FROM articles WHERE id = 2").fetchone()[0] is None, "walled: left to retry"
        assert db.execute("SELECT 1 FROM hosts WHERE host = 'x.nl' AND blocked_until > ?",
                          (news.iso(news.now()),)).fetchone(), "the walling host is backed off, in the table"
        assert db.execute("SELECT fetch_state FROM articles WHERE id = 3").fetchone()[0] == "nostore", "no body: not re-fetched"
        assert db.execute("SELECT fetch_state FROM articles WHERE id = 4").fetchone()[0] is None, "too old: never attempted"
        attempted = []
        news.fetch_page = lambda url, teaser="", allow_private=False: attempted.append(url) or content
        news.fulltext(db)  # host x.nl is backed off, so the still-NULL article 2 is skipped this run
        assert attempted == [], "every candidate's host is under backoff: nothing fetched"
    finally:
        news.fetch_page, news.fetch_image = fp, fi
        shutil.rmtree(news.IMAGES_DIR, ignore_errors=True)
        news.IMAGES_DIR = tmp


def test_reader_api():
    import hashlib
    import http.server
    import shutil
    db = news.connect()
    tmp, news.IMAGES_DIR = news.IMAGES_DIR, Path(tempfile.mkdtemp())
    try:
        heropng = b"\x89PNG\r\n\x1a\n" + b"\x07" * 50
        hero = hashlib.sha256(heropng).hexdigest()
        news.store_image(db, hero, "png", heropng)
        db.execute("INSERT INTO stories(id, updated, n, headline, summary) VALUES (1, ?, 1, 'Kop EN', 'S')",
                   (news.iso(news.now()),))
        blocks = json.dumps({"blocks": [{"t": "para", "x": "Volledige tekst."}, {"t": "img", "x": hero}]})
        db.execute("INSERT INTO articles(id, url, outlet, region, title, title_en, summary, published, opinion, lang,"
                   " story, fetch_state, fulltext, hero) VALUES (1,'https://nrc.nl/a','NRC','NL','Kop','Kop EN',"
                   "'teaser',?,0,'nl',1,'text',?,?)", (news.iso(news.now()), blocks, hero))
        a = news.article_json(db, 1)
        assert a["lang"] == "nl" and a["title"] == "Kop" and a["title_en"] == "Kop EN", "original-language reader"
        assert a["url"] == "https://nrc.nl/a" and a["hero"] == hero, "source URL for the browser button, plus the hero"
        assert a["blocks"] == json.loads(blocks)["blocks"], "paragraphs and image hashes, in order"
        assert news.article_json(db, 999) is None, "unknown id has no reader"
        db.execute("UPDATE articles SET fetch_state = 'pruned', fulltext = NULL WHERE id = 1")
        assert news.article_json(db, 1) is None, "a pruned body has no reader"
        db.execute("UPDATE articles SET fetch_state = 'text', fulltext = ? WHERE id = 1", (blocks,))
        st = next(s for s in news.api(db)["stories"] if s["id"] == 1)
        assert st["hero"] == hero, "the story carries the lead article's image (M3)"
        assert st["articles"][0] == dict(st["articles"][0], id=1, reader=True), "article id + reader flag for the app"
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), news.Page)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:  # the server opens its own empty :memory: db, so only the id validation (404 path) is exercised here
            for bad in ["", "abc", "1'; DROP TABLE articles;--", "999"]:
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/api/article?id={urllib.parse.quote(bad)}")
                    assert False, f"{bad!r} should 404"
                except urllib.error.HTTPError as e:
                    assert e.code == 404, (bad, e.code)
        finally:
            srv.shutdown()
    finally:
        shutil.rmtree(news.IMAGES_DIR, ignore_errors=True)
        news.IMAGES_DIR = tmp


def test_prune():
    import hashlib
    import shutil
    db = news.connect()
    tmp, news.IMAGES_DIR = news.IMAGES_DIR, Path(tempfile.mkdtemp())

    def img(tag):  # a unique tiny PNG; writes the file and index row, returns the hash
        data = b"\x89PNG\r\n\x1a\n" + tag
        h = hashlib.sha256(data).hexdigest()
        news.store_image(db, h, "png", data)
        return h

    def seed(aid, days, hero, inline):
        blocks = json.dumps({"blocks": [{"t": "para", "x": "body"}, {"t": "img", "x": inline}]})
        db.execute("INSERT INTO articles(id, url, published, fetch_state, fulltext, hero) VALUES (?,?,?,?,?,?)",
                   (aid, f"https://x.nl/{aid}", news.iso(news.now() - timedelta(days=days)), "text", blocks, hero))

    try:
        hero_live, inline_live = img(b"A"), img(b"B")   # article <3d: both kept
        hero_mid, inline_mid = img(b"C"), img(b"D")     # article 3-7d: hero kept, inline dropped
        hero_old = img(b"E")                            # article >7d: dropped with the row
        (news.IMAGES_DIR / "orphanfile").write_bytes(b"x")              # a file with no row (R15)
        (news.IMAGES_DIR / (hero_live + ".part")).write_bytes(b"x")     # a leftover temp (R15)
        seed(1, 2, hero_live, inline_live)
        seed(2, 4, hero_mid, inline_mid)
        seed(3, 8, hero_old, "deadbeef")
        db.execute("INSERT INTO articles(id, url, published, fetch_state, fulltext) VALUES (5, 'https://x.nl/5', ?,"
                   " 'text', 'not json {')", (news.iso(news.now() - timedelta(days=1)),))  # corrupt body, <3d (R17)
        db.execute("INSERT INTO quotes(id, story, article, quote, quote_en) VALUES (1, 9, 3, 'q', 'q')")
        db.execute("INSERT INTO stories(id, updated, n) VALUES (9, ?, 0)", (news.iso(news.now()),))  # 0-article story (R17)
        db.commit()
        news.prune(db)
        assert db.execute("SELECT fetch_state FROM articles WHERE id = 1").fetchone()[0] == "text", "<3d untouched (R14)"
        s2, ft2 = db.execute("SELECT fetch_state, fulltext FROM articles WHERE id = 2").fetchone()
        assert s2 == "pruned" and ft2 is None, "3-7d: full text dropped, not re-fetched (R14)"
        assert db.execute("SELECT 1 FROM articles WHERE id = 3").fetchone() is None, ">7d row gone (R14)"
        assert db.execute("SELECT 1 FROM quotes WHERE article = 3").fetchone() is None, "its quotes gone too (R16)"
        assert db.execute("SELECT 1 FROM articles WHERE id = 5").fetchone(), "a <3d row with a corrupt body survives, no crash (R17)"
        assert sorted(r[0] for r in db.execute("SELECT hash FROM images")) == sorted([hero_live, inline_live, hero_mid])
        for h in (hero_live, inline_live, hero_mid):
            assert (news.IMAGES_DIR / h).exists(), ("kept image missing its file", h)
        for h in (inline_mid, hero_old):
            assert not (news.IMAGES_DIR / h).exists(), ("pruned image file survived", h)
        rows = {r[0] for r in db.execute("SELECT hash FROM images")}
        assert {f.name for f in news.IMAGES_DIR.iterdir()} == rows, "no orphan file or .part left, every file has a row (R15)"
    finally:
        shutil.rmtree(news.IMAGES_DIR, ignore_errors=True)
        news.IMAGES_DIR = tmp


def test_write():
    os.environ["MISTRAL_API_KEY"] = "test"
    db = news.connect()
    db.execute("INSERT INTO stories(id, updated, n) VALUES (1, ?, 3), (2, ?, 1)", (news.iso(news.now()),) * 2)
    add_article(db, 1, 1, "NOS", "Kabinet valt", lang="nl")
    add_article(db, 2, 1, "BBC", "Dutch cabinet falls")
    add_article(db, 3, 1, "Trouw", "Waarom dit kabinet moest vallen", opinion=1, lang="nl",
                summary="Het kabinet had geen plan meer voor de asielcrisis.")
    add_article(db, 4, 2, "Trouw", "Een column zonder nieuws", opinion=1, lang="nl")
    add_article(db, 8, 1, "Tubantia", "Kabinet valt", lang="nl")  # a sister paper's word-for-word copy
    calls, asked = [], []
    pages = {"https://x.nl/2": "The Dutch cabinet fell on Friday after the coalition split over asylum policy. " * 8,
             "https://x.nl/3": "Het kabinet had geen plan meer voor de asielcrisis. Meer staat er niet."}

    def fake(model, system, payload, max_tokens):
        calls.append((system, payload))
        if system.startswith(news.READ_PROMPT):
            reply = {"stories": [{"key": "s1", "articles": [["a1"], "a2", "a9", "a2"]}, {"key": "s1", "articles": ["a3", "a1"]}]}
        elif system.startswith(news.NEW_PROMPT):
            reply = {"stories": [{"key": "s1", "headline": "Dutch cabinet falls", "summary": "The cabinet fell.",
                                  "background": " The cabinet is the Dutch government. ",
                                  "quotes": [{"article": "a3", "quote": "“Het kabinet had geen plan meer”",
                                              "quote_en": "The cabinet had no plan left"},
                                             {"article": "a3", "quote": "Dit citaat staat nergens in het stuk", "quote_en": "Made up"},
                                             {"article": "a1", "quote": "Kabinet valt", "quote_en": "Not an opinion piece"}]}]}
        else:
            reply = {"stories": [{"key": "s1", "facts": [{"article": "a1", "fact": "The king accepted the resignation."},
                                                   {"article": "a1", "fact": "A second sentence from the same article."},
                                                   {"article": "a9", "fact": "From an article that isn't there."}]}]}
        return json.dumps(reply), (1000, 500)

    news.call_mistral = fake
    def read_stub(url, teaser=""):  # stands in for fetch_page: a substantial page is kept, a teaser-length one dropped
        asked.append(url)
        text = pages[url]
        return news.PageContent([{"t": "para", "x": text}], None, text) if len(text) > 200 else None

    fetch_page, pages_per_story = news.fetch_page, news.PAGES_PER_STORY
    news.fetch_page, news.PAGES_PER_STORY = read_stub, 2
    news.write(db)
    news.fetch_page, news.PAGES_PER_STORY = fetch_page, pages_per_story
    [(read_prompt, read), (_, first)] = calls
    assert read_prompt.startswith(news.READ_PROMPT) and "url" not in read["stories"][0]["articles"][0]
    assert read["stories"][0]["articles"][2]["text"] == "Het kabinet had geen plan meer voor de asielcrisis.", "with teasers"
    assert sorted(asked) == ["https://x.nl/2", "https://x.nl/3"], "only the picked pages, at most PAGES_PER_STORY a story"
    [story] = first["stories"]
    assert [a["title"] for a in story["articles"]] == ["Kabinet valt", "Dutch cabinet falls", "Waarom dit kabinet moest vallen"], \
        "a lone opinion column waits for more coverage, and a copy goes in once"
    assert story["articles"][0]["also_in"] == ["Tubantia"] and story["source_count"] == 3
    assert [a["text"] for a in story["articles"]] == ["", pages["https://x.nl/2"],
                                                      "Het kabinet had geen plan meer voor de asielcrisis."], \
        "a picked page replaces the teaser, unless it holds little more"
    assert "url" not in story["articles"][0]
    assert db.execute("SELECT headline, summary, region FROM stories WHERE id = 1").fetchone() == (
        "Dutch cabinet falls", "The cabinet fell.", None), "the tagger files it under a place"
    assert db.execute("SELECT quote_en FROM quotes").fetchall() == [("The cabinet had no plan left",)], \
        "only word-for-word quotes from opinion articles"
    assert db.execute("SELECT id FROM articles WHERE written = 1 ORDER BY id").fetchall() == [(1,), (2,), (3,), (8,)]
    assert abs(db.execute("SELECT usd FROM spend").fetchone()[0] - 2 * (1000 * 0.15 + 500 * 0.6) / 1e6) < 1e-12

    add_article(db, 5, 1, "NOS", "Koning aanvaardt ontslag", lang="nl")
    db.execute("UPDATE stories SET region = 'NL', interests = '[]' WHERE id = 1")
    news.write(db)
    assert calls[-1][0].startswith(news.UPDATE_PROMPT)
    assert [a["title"] for a in calls[-1][1]["stories"][0]["articles"]] == ["Koning aanvaardt ontslag"], \
        "an update only gets the new articles"
    assert db.execute("SELECT headline, summary, region, interests FROM stories WHERE id = 1").fetchone() == (
        "Dutch cabinet falls", "The cabinet fell.", "NL", "[]"), "updates never rewrite the story or its tags"
    assert db.execute("SELECT text, articles FROM updates").fetchall() == [("The king accepted the resignation.", "[5]")], \
        "one sentence per new article, linked to it"

    page = news.render(db)
    assert "The king accepted the resignation." in page and "The cabinet had no plan left" in page
    assert "The cabinet is the Dutch government." in page
    assert page.count(">Tubantia</a>") == 1, "the summary names the sources it was written from"
    assert "Een column zonder nieuws" not in page

    data = news.api(db)
    assert [s["id"] for s in data["stories"]] == [1], "the app gets the stories the page shows"
    [story] = data["stories"]
    assert (story["headline"], story["summary"], story["tabs"], story["sources"]) == ("Dutch cabinet falls", "The cabinet fell.", ["NL"], 3)
    assert story["background"] == "The cabinet is the Dutch government."
    assert story["lean"] == {"left": 1, "center": 1, "right": 0}, "Trouw and NOS; the Tubantia copy counts once"
    assert story["updates"] == [{"at": story["updates"][0]["at"], "text": "The king accepted the resignation.",
                                 "from": [{"outlet": "NOS", "url": "https://x.nl/5"}]}]
    assert story["quotes"] == [{"text": "The cabinet had no plan left", "outlet": "Trouw", "url": "https://x.nl/3", "translated": True}]
    assert [a["outlet"] for a in story["summary_from"]] == ["NOS", "BBC", "Trouw", "Tubantia"]
    assert [(a["outlet"], a["lean"], a["opinion"]) for a in story["articles"][:3]] == [
        ("NOS", "center", False), ("BBC", None, False), ("Trouw", "left", True)]
    assert data["tabs"] == list(news.INTERESTS), "the places aren't tabs"

    add_article(db, 7, 1, "AD", "Kabinet valt, koning aanvaardt ontslag", lang="nl")
    for reply in ({"stories": [{"key": ["s1"]}, "junk", {"key": "s1", "facts": [["a1"], {"article": ["a1"], "fact": "y"},
                                                                                   {"article": "a1", "fact": 5}],
                                                          "quotes": [{"article": {}}]}]},
                  {"stories": None}, {"stories": 3}, [], {"stories": [{"key": "s1", "facts": 2}]},
                  {"stories": [{"key": "s1", "facts": [{"article": "a1", "fact": "x"}]}]}):
        news.call_mistral = lambda *_: (json.dumps(reply), (10, 10))
        db.execute("UPDATE articles SET written = 0 WHERE id = 7")
        news.write(db)  # malformed replies are skipped, never fatal
    assert db.execute("SELECT text FROM updates ORDER BY id").fetchall() == [("The king accepted the resignation.",), ("x",)]

    def broken(*_):
        raise IndexError("list index out of range")

    news.call_mistral = broken
    db.execute("UPDATE articles SET written = 0 WHERE id = 7")
    news.write(db)  # a request that breaks is skipped, never fatal

    db.execute("UPDATE spend SET usd = ?", (news.DAILY_BUDGET,))
    add_article(db, 6, 1, "BBC", "King accepts resignation")
    requests = len(calls)
    news.write(db)
    assert len(calls) == requests, "no requests once the daily budget is spent"
    del os.environ["MISTRAL_API_KEY"]


def test_claude_writer():
    class Run:
        def __init__(self, stdout, returncode=0):
            self.stdout, self.stderr, self.returncode = stdout, "", returncode

    real_run = news.subprocess.run
    calls = []
    news.subprocess.run = lambda cmd, **kw: calls.append(cmd) or Run(json.dumps(
        {"is_error": False, "result": "done", "structured_output": {"ok": 1}, "total_cost_usd": 0.01}))
    assert news.call_claude("claude-sonnet-5-5", news.NEW_PROMPT, {}, news.SCHEMAS["new"]) == ('{"ok": 1}', 0.01)
    assert json.loads(calls[0][calls[0].index("--json-schema") + 1]) == news.SCHEMAS["new"]
    assert calls[0][calls[0].index("--tools") + 1] == "", "Claude Code's own tools are off"
    assert calls[0][calls[0].index("--effort") + 1] == news.CLAUDE_EFFORT
    news.call_claude("claude-sonnet-5-5", news.TAG_PROMPT, {}, {}, "medium")
    assert calls[1][calls[1].index("--effort") + 1] == "medium"
    for run, error in ((Run(json.dumps({"is_error": True, "result": "Claude AI usage limit reached"}), 1), news.ClaudeUnavailable),
                       (Run(json.dumps({"is_error": True, "result": "x", "api_error_status": 401}), 1), news.ClaudeUnavailable),
                       (Run(json.dumps({"is_error": True, "subtype": "error_max_turns"}), 1), news.ClaudeFailed),
                       (Run(json.dumps({"is_error": False, "result": "done"})), news.ClaudeFailed),
                       (Run("not json"), news.ClaudeFailed),
                       (Run("Error: unknown option '--tools'", 1), news.ClaudeUnavailable),
                       (Run(json.dumps({"is_error": True, "result": "prompt exceeds the context limit"}), 1), news.ClaudeFailed)):
        news.subprocess.run = lambda cmd, **kw: run
        try:
            news.call_claude("claude-sonnet-5-5", news.NEW_PROMPT, {}, news.SCHEMAS["new"])
            raise AssertionError(f"expected {error.__name__}")
        except error:
            pass
    news.subprocess.run = real_run

    os.environ["MISTRAL_API_KEY"] = os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = "test"
    db = news.connect()
    db.execute("INSERT INTO stories(id, updated, n) VALUES (1, ?, 1), (2, ?, 1)", (news.iso(news.now()),) * 2)
    add_article(db, 1, 1, "NOS", "Kabinet valt")
    add_article(db, 2, 2, "BBC", "Storm hits coast")
    used = []

    def reply(system, payload):
        return json.dumps({"stories": [{"key": st["key"], "headline": "H", "summary": "S", "region": "NL"}
                                       for st in payload["stories"]]})

    def claude(model, system, payload, schema, effort):
        assert effort == news.CLAUDE_EFFORT
        used.append(model)
        if len(used) == 2:
            raise news.ClaudeUnavailable("Claude AI usage limit reached")
        return reply(system, payload), 0.25

    def mistral(model, system, payload, max_tokens):
        used.append(model)
        return reply(system, payload), (100, 10)

    originals = news.call_claude, news.call_mistral, news.batches, news.read_pages
    news.call_claude, news.call_mistral, news.read_pages = claude, mistral, lambda *_: None
    news.batches = lambda stories, max_stories, max_articles: ([st] for st in stories)  # one story per request
    news.write(db)
    assert used == [news.CLAUDE_WRITER, news.CLAUDE_WRITER, news.WRITER], "Claude first, Mistral once Claude is out"
    assert db.execute("SELECT COUNT(*) FROM stories WHERE headline = 'H'").fetchone()[0] == 2
    assert db.execute("SELECT claude_usd FROM spend").fetchone()[0] == 0.25

    db.execute("UPDATE stories SET headline = NULL")
    db.execute("UPDATE spend SET claude_usd = ?", (news.CLAUDE_DAILY_BUDGET,))
    used.clear()
    news.write(db)
    assert used == [news.WRITER, news.WRITER], "past the Claude budget, Mistral writes"

    db.execute("UPDATE stories SET headline = NULL")
    db.execute("UPDATE spend SET claude_usd = 0")
    db.commit()
    used.clear()

    def flaky(model, system, payload, schema, effort):
        used.append(model)
        if len(used) == 1:
            raise news.ClaudeFailed("no reply within 10 minutes")
        return reply(system, payload), 0.25

    news.call_claude = flaky
    news.write(db)
    assert used == [news.CLAUDE_WRITER, news.CLAUDE_WRITER], "one failed request doesn't hand the run to Mistral"
    assert db.execute("SELECT COUNT(*) FROM stories WHERE headline = 'H'").fetchone()[0] == 1, "that batch waits"

    for sid in (3, 4, 5):
        db.execute("INSERT INTO stories(id, updated, n) VALUES (?, ?, 1)", (sid, news.iso(news.now())))
        add_article(db, 10 + sid, sid, "AD", f"Story {sid}")
    db.execute("UPDATE stories SET headline = NULL")
    db.commit()
    used.clear()

    def broken(model, system, payload, schema, effort):
        used.append(model)
        raise news.ClaudeFailed("unreadable reply")

    news.call_claude = broken
    news.write(db)
    assert used == [news.CLAUDE_WRITER] * 3 + [news.WRITER] * 3, "three failures in a row hand the run to Mistral"
    news.call_claude, news.call_mistral, news.batches, news.read_pages = originals
    del os.environ["MISTRAL_API_KEY"], os.environ["CLAUDE_CODE_OAUTH_TOKEN"]


def test_tag():
    originals = news.call_claude, news.call_mistral
    os.environ["MISTRAL_API_KEY"] = "test"
    os.environ["CLAUDE_CODE_OAUTH_TOKEN"] = "test"
    db = news.connect()
    t = news.iso(news.now())
    db.execute("INSERT INTO stories(id, updated, n, headline, summary) VALUES (1, ?, 1, 'Ajax beat PSV', 'Ajax won.'),"
               " (2, ?, 1, 'Nvidia shares rise', 'Nvidia rose.'), (3, ?, 1, 'Road works', 'A road closes.')", (t,) * 3)
    db.execute("INSERT INTO stories(id, updated, n) VALUES (4, ?, 1)", (t,))
    db.execute("UPDATE stories SET region = 'US' WHERE id = 2")
    db.execute("UPDATE stories SET region = 'Zwolle' WHERE id = 3")
    for aid, sid in ((11, 1), (12, 2), (13, 3), (14, 4)):
        add_article(db, aid, sid, "NOS", f"Article {aid}")
    seen, sent = [], []

    def unavailable(model, system, payload, schema, effort):
        seen.append(effort)
        raise news.ClaudeUnavailable("usage limit")

    def fake(model, system, payload, max_tokens):
        seen.append([st["key"] for st in payload["stories"]])
        sent.append(payload)
        return json.dumps({"stories": [{"key": "s1", "interests": ["football", "Basketball"], "region": "NL"},
                                       {"key": "s2", "interests": ["S&P500", "AI"], "region": "None"},
                                       {"key": "s3", "region": "Mars"}]}), (10, 10)

    news.call_claude, news.call_mistral = unavailable, fake
    news.tag(db)
    assert seen == [news.TAG_EFFORT, ["s1", "s2", "s3"]], "Mistral takes over; only written stories are sorted"
    assert sent[0]["stories"][0] == {"key": "s1", "headline": "Ajax beat PSV", "summary": "Ajax won."}
    assert db.execute("SELECT id, region FROM stories ORDER BY id").fetchall() == [(1, "NL"), (2, None), (3, "Zwolle"), (4, None)], \
        "filed under the place it answers, none for None, and an unknown place changes nothing"
    assert db.execute("SELECT id, interests FROM stories ORDER BY id").fetchall() == [
        (1, '["Football"]'), (2, '["AI", "S&P 500"]'), (3, None), (4, None)], \
        "near-miss names count, unknown ones are dropped, and a story left out of the reply stays untagged"
    news.tag(db)
    assert seen[-1] == ["s1"], "a story is sorted once; one left out is sent again"

    def failing(model, system, payload, schema, effort):
        raise news.ClaudeFailed("unreadable reply")

    db.execute("UPDATE stories SET interests = NULL")
    news.call_claude = failing
    news.tag(db)
    assert db.execute("SELECT interests FROM stories WHERE id = 1").fetchone() == ('["Football"]',), \
        "Mistral takes over when a Claude request fails"
    data = news.api(db)
    assert data["tabs"] == list(news.INTERESTS), "the places aren't tabs"
    assert {st["id"]: st["tabs"] for st in data["stories"]}[2] == ["AI", "S&P 500"]

    def renamed_meanwhile(model, system, payload, max_tokens):
        news.save_settings(db, {"interests": [{"name": "Soccer", "about": "association football"}]})
        return fake(model, system, payload, max_tokens)

    db.execute("UPDATE stories SET interests = NULL")
    news.call_mistral = renamed_meanwhile
    news.tag(db)
    assert db.execute("SELECT COUNT(*) FROM stories WHERE interests IS NOT NULL").fetchone() == (0,), \
        "tags from interests the app has since changed are thrown away"

    def moved_meanwhile(model, system, payload, max_tokens):
        news.save_settings(db, {"places": [p | {"was": p["name"]} for p in news.settings_json(db)["places"]][:-1]})
        return fake(model, system, payload, max_tokens)

    news.call_mistral = moved_meanwhile
    news.tag(db)
    assert db.execute("SELECT COUNT(*) FROM stories WHERE interests IS NOT NULL").fetchone() == (0,), \
        "and so are places from before the app changed them"

    def recounted_meanwhile(model, system, payload, max_tokens):
        news.save_settings(db, {"places": [p | {"was": p["name"], "major": 7} for p in news.settings_json(db)["places"]]})
        return fake(model, system, payload, max_tokens)

    db.execute("UPDATE stories SET interests = NULL, region = NULL")
    news.call_mistral = recounted_meanwhile
    news.tag(db)
    assert db.execute("SELECT region FROM stories WHERE id = 1").fetchone() == ("NL",), \
        "a new number of sources for the report doesn't throw the pass away"
    assert news.system_prompt(db, "tag").startswith("\n".join([news.TAG_PROMPT, news.PLACE_PROMPT, "Places:\n- Zwolle: "]))

    news.save_settings(db, {"interests": []})
    assert news.reply_schema(db, "tag")["properties"]["stories"]["items"]["properties"]["interests"] == {
        "type": "array", "maxItems": 0}
    db.execute("UPDATE stories SET interests = NULL, region = NULL")
    news.call_mistral = fake
    news.tag(db)
    assert db.execute("SELECT region FROM stories WHERE id = 1").fetchone() == ("NL",), "filed without interests too"
    news.call_claude, news.call_mistral = originals
    del os.environ["MISTRAL_API_KEY"], os.environ["CLAUDE_CODE_OAUTH_TOKEN"]


def test_notable():
    originals = news.call_claude, news.call_mistral
    os.environ["MISTRAL_API_KEY"] = "test"
    db = news.connect()
    t = news.iso(news.now())
    db.execute("INSERT INTO stories(id, updated, n, headline, summary, interests) VALUES (1, ?, 1, 'New model', 'S', '[\"AI\"]'),"
               " (2, ?, 1, 'Road works', 'S', NULL), (3, ?, 1, 'Old', 'S', '[]'), (4, ?, 1, 'A how-to', 'S', NULL)", (t,) * 4)
    sent = []

    def fake(model, system, payload, max_tokens):
        sent.append([st["headline"] for st in payload["stories"]])
        return json.dumps({"stories": [{"key": "s1", "interests": ["AI"], "notable": True},
                                       {"key": "s2", "interests": [], "notable": True},
                                       {"key": "s3", "interests": ["AI"], "notable": False}]}), (10, 10)

    news.call_mistral = fake
    news.tag(db)
    assert sent == [["New model", "Road works", "A how-to"]], "stories sorted before notable existed are sent once more"
    assert db.execute("SELECT id, interests, notable FROM stories ORDER BY id").fetchall() == [
        (1, '["AI"]', 1), (2, "[]", 0), (3, "[]", None), (4, '["AI"]', 0)], "a story without an interest is never notable"
    news.tag(db)
    assert len(sent) == 1, "each story once"
    assert news.reply_schema(db, "tag")["properties"]["stories"]["items"]["required"] == ["key", "interests", "notable", "region"]
    news.call_claude, news.call_mistral = originals
    del os.environ["MISTRAL_API_KEY"]


def test_morning():
    originals = news.now, news.market, news.call_mistral
    fixed = datetime(2026, 9, 23, 3, 30, tzinfo=UTC)
    news.now = lambda: fixed
    news.market = lambda: {"name": "S&P 500", "close": 6000.0, "change": -0.5, "date": "2026-09-22"}
    db = news.connect()
    t = news.iso(fixed)
    for sid, region, interests, outlets in ((1, "NL", [], ["NOS", "AD", "Trouw", "NRC", "RTL Nieuws", "NU.nl"]),
                                             (2, "NL", ["Football"], ["NOS", "AD"]),
                                             (3, "Zwolle", [], ["De Stentor", "1Zwolle"]),
                                             (4, "US", ["AI"], ["CNN", "Fox News", "NPR"]),
                                             (5, "Global", ["AI"], [f"Outlet {i}" for i in range(12)]),
                                             (6, "Elsewhere", ["AI"], ["BBC", "DW"]),
                                             (7, "Elsewhere", [], [f"Outlet {i}" for i in range(30)]),
                                             (8, "NL", [], [f"Outlet {i}" for i in range(5)]),
                                             (9, "NL", ["Football"], [f"Outlet {i}" for i in range(5)]),
                                             (13, "US", ["AI"], ["The Verge", "Wired"])):
        db.execute("INSERT INTO stories(id, updated, n, headline, summary, region, interests) VALUES (?,?,?,?,?,?,?)",
                   (sid, t, len(outlets), f"Headline {sid}", f"Story number {sid} happened today. Then more.", region,
                    json.dumps(interests)))
        age = timedelta(hours=30 if sid == 5 else 1)
        for i, outlet in enumerate(outlets):
            add_article(db, sid * 100 + i, sid, outlet, f"Title {sid} {i}", age=age)
    for sid, region, old, new in ((10, "NL", 8, 1), (11, "NL", 10, 5), (12, "Elsewhere", 40, 5)):
        # most of their sources wrote before the report's 24 hours
        db.execute("INSERT INTO stories(id, updated, n, headline, summary, region, interests) VALUES (?,?,?,?,?,?,'[]')",
                   (sid, t, old + new, f"Headline {sid}", f"Story number {sid} happened today. Then more.", region))
        for i in range(old + new):
            add_article(db, sid * 100 + i, sid, f"Outlet {i}", f"Title {sid} {i}", age=timedelta(hours=30 if i < old else 2))
    for sid, vec in ((1, [3, 0, 0]), (8, [2.7, 0.6, 0]), (9, [0.5, 3, 0]), (2, [0.6, 2.7, 0.3]), (4, [0, 0, 3]),
                     (13, [0, 0.5, 2.9])):  # sums, not unit vectors
        db.execute("UPDATE stories SET vec = ? WHERE id = ?", (np.array(vec, np.float32).tobytes(), sid))
    news.morning(db, datetime(2026, 9, 23, 4, 50, tzinfo=UTC).astimezone() - timedelta(hours=2))
    assert db.execute("SELECT COUNT(*) FROM reports").fetchone() == (0,), "no report before REPORT_HOUR"
    news.morning(db, fixed.astimezone())
    report = news.latest_report(db)
    assert report["day"] == "2026-09-23" and report["market"]["change"] == -0.5
    assert [(sec["title"], [st["id"] for st in sec["stories"]]) for sec in report["sections"]] == [
        ("Zwolle", [3]), ("NL", [1, 9, 11]), ("Elsewhere", [7]), ("AI", [4])], \
        "major stories per region by their sources in the last 24 hours, then interests; old news, big stories with" \
        " little new (10, 12), small stories, minor ones from elsewhere and a second story about an event already listed" \
        " (8 of 1, 2 of 9, 13 of 4) stay out"
    assert report["sections"][1]["stories"][0] == {"id": 1, "headline": "Headline 1", "gist": "Story number 1 happened today.",
                                                  "sources": 6}, "without a writer the gist is the summary's first sentence"
    news.morning(db, fixed.astimezone())
    assert db.execute("SELECT COUNT(*) FROM reports").fetchone() == (1,), "one report a day"
    assert news.api(db)["report"] == report
    assert report["since"] == "2026-09-22T03:00:00+00:00", "the 24 hours before 05:00 local"

    db.execute("DELETE FROM reports")
    db.execute("INSERT INTO reports(day, body) VALUES ('2026-09-22', ?)", (json.dumps(
        {"sections": [{"title": "NL", "stories": [{"id": 1}]}, {"title": "AI", "stories": [{"id": 4}]}]}),))
    news.morning(db, fixed.astimezone())
    listed = {sec["title"]: [st["id"] for st in sec["stories"]] for sec in news.latest_report(db)["sections"]}
    assert listed["NL"][0] == 1 and "AI" not in listed, \
        "a story an earlier report listed comes back only when its new sources alone make it major, and its double" \
        " (13 of 4) doesn't take its place"
    db.execute("DELETE FROM reports")

    news.market = lambda: None
    db.execute("DELETE FROM reports")
    news.morning(db, fixed.astimezone())
    assert news.latest_report(db)["market"] is None
    news.market = lambda: {"name": "S&P 500", "close": 6000.0, "change": 0.1, "date": "2026-09-22"}
    news.morning(db, fixed.astimezone())
    assert news.latest_report(db)["market"]["change"] == 0.1, "a missing close is fetched again later that morning"

    os.environ["MISTRAL_API_KEY"] = "test"
    news.call_mistral = lambda *_: (json.dumps({"stories": [{"key": "s2", "gist": "The cabinet fell."},
                                                            {"key": "s3", "gist": ""}]}), (10, 10))
    db.execute("DELETE FROM reports")
    news.morning(db, fixed.astimezone())
    gist = {st["id"]: st["gist"] for sec in news.latest_report(db)["sections"] for st in sec["stories"]}
    assert gist[1] == "The cabinet fell." and gist[4] == "Story number 4 happened today.", "empty gists fall back"
    del os.environ["MISTRAL_API_KEY"]
    news.now, news.market, news.call_mistral = originals

    local = datetime(2026, 9, 23, 5, 20).astimezone()
    assert news.group_slot(local).hour == 5
    assert news.group_slot(local.replace(hour=4, minute=59)).hour == 2
    assert news.group_slot(local.replace(hour=1)) == local.replace(hour=23, minute=0) - timedelta(days=1)

    urlopen = news.urllib.request.urlopen
    cnbc = {"FormattedQuoteResult": {"FormattedQuote": [{"last": "6,030.00", "previous_day_closing": "6,000.00",
                                                         "last_time": "2026-09-23T16:59:59.000-0400"}]}}
    yahoo = {"chart": {"result": [{"meta": {"regularMarketPrice": 5970.0, "chartPreviousClose": 6000.0,
                                            "regularMarketTime": 1790193600, "gmtoffset": -14400}}]}}

    def answers(replies):
        return lambda request, **_: io.BytesIO(replies[request.full_url])

    news.urllib.request.urlopen = answers({news.CNBC: json.dumps(cnbc).encode(), news.YAHOO: b"Too Many Requests"})
    assert news.market() == {"name": "S&P 500", "close": 6030.0, "change": 0.5, "date": "2026-09-23"}
    news.urllib.request.urlopen = answers({news.CNBC: b"<html>", news.YAHOO: json.dumps(yahoo).encode()})
    assert news.market() == {"name": "S&P 500", "close": 5970.0, "change": -0.5, "date": "2026-09-23"}, "Yahoo stands in"
    news.urllib.request.urlopen = answers({news.CNBC: b"<html>", news.YAHOO: b"Too Many Requests"})
    assert news.market() is None
    news.urllib.request.urlopen = urlopen


def test_search():
    db = news.connect()
    old = news.iso(news.now() - timedelta(days=30))
    db.execute("INSERT INTO stories(id, updated, n, headline, summary) VALUES (1, ?, 2, 'PEC Zwolle beats Ajax', 'A 2-1 win.'),"
               " (2, ?, 1, 'Cabinet falls', 'The coalition broke up over 100% of the plan.'), (3, ?, 1, NULL, NULL),"
               " (4, ?, 1, 'Column on PEC Zwolle', 'An opinion.')", (old, news.iso(news.now()), old, old))
    add_article(db, 1, 1, "RTV Oost", "PEC Zwolle wint van Ajax", age=timedelta(days=30))
    add_article(db, 2, 1, "De Stentor", "PEC verslaat Ajax", age=timedelta(days=30))
    add_article(db, 3, 2, "NOS", "Kabinet gevallen")
    add_article(db, 5, 3, "AD", "Brand in Zwolle", age=timedelta(days=30))
    add_article(db, 6, 4, "Trouw", "Column over PEC Zwolle", opinion=1, age=timedelta(days=30))
    news.index(db)
    assert [st["id"] for st in news.search(db, "pec ajax")] == [1], "every word, any case, older than the app's 48 hours"
    assert [st["id"] for st in news.search(db, "kabinet")] == [2], "Dutch article titles count"
    assert [st["id"] for st in news.search(db, "zwol")] == [1, 3], "the start of a word; a lone opinion column stays out"
    assert not news.search(db, "ov") and not news.search(db, "   ") and news.search(db, '"cabinet* (')
    [story] = news.search(db, "brand")
    assert story["headline"] == "Brand in Zwolle" and story["summary"] is None, "unwritten stories show their article title"
    db.execute("INSERT INTO updates(story, at, text, articles) VALUES (2, ?, 'The king accepted the resignation.', '[3]')",
               (news.iso(news.now()),))
    db.execute("UPDATE stories SET headline = 'Mbappé scores' WHERE id = 1")
    news.index(db)
    assert [st["id"] for st in news.search(db, "king resignation")] == [2], "recent stories are indexed again with updates"
    assert not news.search(db, "mbappe"), "old stories keep their index"
    db.execute("DELETE FROM search_index")
    news.index(db)
    assert [st["id"] for st in news.search(db, "mbappe")] == [1], "accents don't matter"


def test_elsewhere():
    os.environ["MISTRAL_API_KEY"] = "test"
    db = news.connect()
    for sid, sources, subjects in ((1, 1, []), (2, 29, []), (3, 30, []), (4, 4, ["Football"]), (5, 5, ["Football"])):
        db.execute("INSERT INTO stories(id, updated, n, interests) VALUES (?, ?, ?, ?)",
                   (sid, news.iso(news.now()), sources, json.dumps(subjects)))
        for i in range(sources):
            add_article(db, sid * 100 + i, sid, f"Outlet {i}", f"Story {sid} from outlet {i}")
    news.call_mistral = lambda model, system, payload, max_tokens: (json.dumps({"stories": [
        {"key": st["key"], "headline": "H", "summary": "S"} for st in payload["stories"]]}), (10, 10))
    news.write(db)
    db.execute("UPDATE stories SET region = 'Elsewhere'")
    assert sorted(s["id"] for s in news.api(db)["stories"]) == [3, 5], \
        "from a place the reader doesn't follow, only what 30 sources cover, or 5 and it fits a subject"
    db.execute("UPDATE stories SET region = NULL WHERE id = 1")
    assert sorted(s["id"] for s in news.api(db)["stories"]) == [1, 3, 5], "a story about no place stays"
    del os.environ["MISTRAL_API_KEY"]


def test_order():
    db = news.connect()
    t = news.iso(news.now())
    db.execute("INSERT INTO stories(id, updated, n) VALUES (1, ?, 6), (5, ?, 2), (7, ?, 3)", (t,) * 3)
    for i, outlet in enumerate(("NOS", "AD", "NRC", "Trouw", "BBC", "CNN")):
        add_article(db, 10 + i, 1, outlet, f"Yesterday's big story {i}", age=timedelta(hours=26))
    add_article(db, 16, 1, "NOS", "A late follow-up", age=timedelta(hours=1))
    add_article(db, 50, 5, "AD", "One article, two papers", age=timedelta(hours=10))
    add_article(db, 51, 5, "Tubantia", "One article, two papers", age=timedelta(hours=2))
    for i, outlet in enumerate(("NOS", "AD", "BBC")):
        add_article(db, 70 + i, 7, outlet, f"Breaking {i}")
    data = news.api(db)
    assert [s["id"] for s in data["stories"]] == [7, 1, 5], "today's news beats yesterday's bigger story"
    assert data["stories"][0]["coverage"] > data["stories"][1]["coverage"] > 0, "the app orders a tab's list by it"
    fade, shown = news.FADE / timedelta(hours=1), {s["id"]: s for s in news.shown(db)}
    assert abs(news.weight(shown[1], news.now()) - (0.5 ** (1 / fade) + 5 * 0.5 ** (26 / fade))) < 0.01, \
        "each outlet counts once, at its newest"
    assert abs(news.weight(shown[5], news.now()) - 0.5 ** (2 / fade)) < 0.01, "copies count once, at the newest"

    db = news.connect()
    stories = {"G": (1, "Global", 20, 1, "AI", 1), "A": (2, "NL", 6, 1, None, 0), "B9": (3, "Global", 5, 1, "AI", 1),
               "N3": (4, "Global", 3, 1, "AI", 1), "N2": (5, "Global", 2, 6, "AI", 1), "N1": (6, "Global", 1, 2, "AI", 1),
               "N4": (7, "Global", 1, 3, "AI", 1), "N5": (8, "Global", 1, 5, "AI", 1), "F": (9, "NL", 2, 1, None, 0),
               "R": (10, "Global", 1, 1, "AI", 0), "K": (11, "Global", 1, 2, "Knitting", 1)}
    for sid, region, sources, hours, subject, notable in stories.values():
        db.execute("INSERT INTO stories(id, updated, n, headline, summary, region, interests, notable) VALUES (?,?,?,?,?,?,?,?)",
                   (sid, t, sources, f"H{sid}", "S", region, json.dumps([subject] if subject else []), notable))
        for i in range(sources):
            add_article(db, sid * 100 + i, sid, f"Outlet {i}", f"Story {sid} from outlet {i}", age=timedelta(hours=hours))
    db.execute("UPDATE articles SET published = ? WHERE id = 400", (news.iso(news.now() - timedelta(hours=30)),))
    names = {sid: name for name, (sid, *_) in stories.items()}
    data = {names[s["id"]]: s for s in news.api(db)["stories"]}
    assert list(data) == ["G", "N3", "N1", "N4", "A", "B9", "F", "N2", "R", "K", "N5"], \
        "in All, a subject's three freshest notable stories that the lift at least doubles rise, also one three outlets " \
        "cover; not a routine one, an older fourth, a bigger one that needs little, or one of a subject the settings no " \
        "longer have"
    assert data["N3"]["lift"] == {"AI": round(news.NOTABLE_LIFT * 0.5 ** (1 / fade), 3)}, "the lift fades from the newest article"
    assert (data["G"]["lift"], set(data["B9"]["lift"]), set(data["N5"]["lift"]), data["K"]["lift"]) == ({}, {"AI"}, {"AI"}, {}), \
        "a big notable story needs no lift; in the AI tab's own list, the others all rise"


def test_settings():
    db = news.connect()
    data = news.settings_json(db)
    assert [s["url"] for s in data["sources"]] == [s["url"] for s in news.load_sources()[0]]
    assert news.save_settings(db, {"sources": data["sources"]}) is False
    assert news.setting(db, "sources", None) == {"removed": [], "added": [], "lean": {}}, "the list as it came changes nothing"

    feeds = [s for s in data["sources"] if s["name"] != "GeenStijl"]
    feeds = [s | {"lean": "left"} if s["name"] == "NOS" else s for s in feeds]
    feeds.append({"region": None, "name": "Quanta Blog", "url": "https://quanta.example/feed", "lang": "en",
                  "opinion": False, "lean": "center"})
    news.save_settings(db, {"sources": feeds})
    sources, names, _ = news.load_sources(db)
    assert "GeenStijl" not in {s["name"] for s in sources} and sources[-1]["name"] == "Quanta Blog"
    news.SOURCES = Path(tempfile.mkdtemp(), "sources.toml")
    news.SOURCES.write_text(SOURCES.read_text().replace("Topics = [", 'Topics = [\n  { name = "Quanta", url = "https://quanta.example/feed" },', 1))
    assert [s["name"] for s in news.load_sources(db)[0] if "quanta.example" in s["url"]] == ["Quanta Blog"], \
        "a feed the app added that sources.toml later lists too is there once, as the app has it"
    news.SOURCES = SOURCES
    assert names[news.outlet_key("Quanta Blog")] == "Quanta Blog", "articles are credited to the new feed's outlet"
    lean = news.leans(db)
    assert (lean[news.outlet_key("NOS")], lean[news.outlet_key("Quanta Blog")]) == ("left", "center")
    assert news.leans()[news.outlet_key("NOS")] == "center", "sources.toml itself is untouched"
    assert all(s["lean"] == "left" for s in news.settings_json(db)["sources"] if s["name"] == "NOS")

    nos = next(s for s in feeds if s["name"] == "NOS")
    for bad in ([*feeds, nos], [*feeds, nos | {"url": "file:///etc/passwd"}], [*feeds, nos | {"url": "https://nos.nl/x", "region": "Mars"}],
                [*feeds, nos | {"url": "https://nos.nl/x", "name": "nos.nl"}], [*feeds, nos | {"url": "https://nos.nl/x", "lean": "right"}],
                [*feeds, "junk"], "junk"):
        try:
            news.save_settings(db, {"sources": bad})
            raise AssertionError(f"accepted {bad if isinstance(bad, str) else bad[-1]}")
        except ValueError:
            pass
    assert news.load_sources(db)[0][-1]["name"] == "Quanta Blog", "a refused change stores nothing"

    t = news.iso(news.now())
    db.execute("INSERT INTO stories(id, updated, n, headline, interests) VALUES (1, ?, 1, 'H', '[\"AI\"]')", (t,))
    assert news.save_settings(db, {"interests": [{"name": "Politics", "about": "elections and governments"}]}) is True
    assert news.api(db)["tabs"] == ["Politics"]
    assert "- Politics: elections and governments" in news.system_prompt(db, "tag")
    assert news.reply_schema(db, "tag")["properties"]["stories"]["items"]["properties"]["interests"]["items"]["enum"] == ["Politics"]
    assert db.execute("SELECT interests FROM stories").fetchone() == (None,), "recent stories are sorted again"
    for bad in ([{"name": "AI", "about": "x"}, {"name": "ai", "about": "y"}], [{"name": "NL", "about": "x"}],
                [{"name": "Film", "about": " "}], [{"name": "!!", "about": "x"}], {"name": "Film"}):
        try:
            news.save_settings(db, {"interests": bad})
            raise AssertionError(f"accepted {bad}")
        except ValueError:
            pass

    db.execute("DELETE FROM settings WHERE key = 'interests'")
    db.execute("INSERT INTO stories(id, updated, n, headline, region) VALUES (2, ?, 1, 'H', 'NL'), (3, ?, 1, 'H', 'Overijssel'),"
               " (4, ?, 1, 'H', 'Zwolle')", (t,) * 3)
    add_article(db, 30, 2, "NOS", "Kabinet valt", lang="nl")
    db.execute("UPDATE articles SET region = 'NL' WHERE id = 30")
    edited = news.settings_json(db)["places"]
    assert edited[2] == {"name": "NL", "about": news.PLACES["NL"]["about"], "major": 5}
    edited = [p | {"was": p["name"]} for p in edited if p["name"] != "Overijssel"]
    edited[1] |= {"name": "Netherlands"}
    edited.append({"name": "Deventer", "about": "the city of Deventer", "major": 2, "was": None})
    assert news.save_settings(db, {"places": edited}) is True, "the recent stories are filed again"
    assert [p["name"] for p in news.settings_json(db)["places"]] == ["Zwolle", "Netherlands", "EU", "US", "Global", "Deventer"]
    regions = {s["url"]: s["region"] for s in news.load_sources(db)[0]}
    bundled = {s["url"]: s["region"] for s in news.load_sources()[0]}
    assert {regions[u] for u, r in bundled.items() if r == "NL" and u in regions} == {"Netherlands"}, "a renamed place keeps its feeds"
    assert {regions[u] for u, r in bundled.items() if r == "Overijssel"} == {None}, "a deleted place's feeds have none"
    assert regions["https://quanta.example/feed"] is None
    assert db.execute("SELECT id, region FROM stories WHERE id > 1 ORDER BY id").fetchall() == [
        (2, "Netherlands"), (3, None), (4, "Zwolle")]
    assert db.execute("SELECT region FROM articles WHERE id = 30").fetchone() == ("Netherlands",)
    assert "- Deventer: the city of Deventer" in news.system_prompt(db, "tag")
    assert news.save_settings(db, {"places": [p | {"was": p["name"], "major": 9} for p in news.settings_json(db)["places"]]}) \
        is False, "a number of sources for the report files nothing again"
    assert news.reply_schema(db, "tag")["properties"]["stories"]["items"]["properties"]["region"]["enum"] == [
        "Zwolle", "Netherlands", "EU", "US", "Global", "Deventer", "Elsewhere", "None"]
    feeds = news.settings_json(db)["sources"]
    news.save_settings(db, {"sources": feeds})
    assert news.setting(db, "sources", None)["removed"] == ["https://www.geenstijl.nl/feeds/recent.atom"], \
        "a rename doesn't turn its feeds into edits"

    swapped = [p | {"was": p["name"]} for p in news.settings_json(db)["places"]]
    swapped[0]["name"], swapped[1]["name"] = "Netherlands", "Zwolle"
    news.save_settings(db, {"places": swapped})
    assert db.execute("SELECT id, region FROM stories WHERE id IN (2, 4) ORDER BY id").fetchall() == [
        (2, "Zwolle"), (4, "Netherlands")], "two names swapped in one go"
    assert {r for u, r in ((s["url"], s["region"]) for s in news.load_sources(db)[0]) if bundled.get(u) == "NL"} == {"Zwolle"}
    swapped = [p | {"was": p["name"]} for p in news.settings_json(db)["places"]] + [{"name": "NL", "about": "x", "major": 3, "was": None}]
    news.save_settings(db, {"places": swapped})
    assert {s["region"] for s in news.load_sources(db)[0] if bundled.get(s["url"]) == "NL"} == {"Zwolle"}, \
        "a new place with an old name doesn't take the feeds that moved"
    current = [p | {"was": p["name"]} for p in news.settings_json(db)["places"]]
    for bad in ({"places": current + [{"name": "Topics", "about": "x", "major": 1, "was": None}]},
                {"places": current + [{"name": "elsewhere", "about": "x", "major": 1, "was": None}]},
                {"places": current + [{"name": "ai", "about": "x", "major": 1, "was": None}]},
                {"places": [current[0] | {"major": 0}]}, {"places": [current[0] | {"major": 2.5}]},
                {"places": [current[0] | {"was": "Mars"}]}, {"places": [current[0], current[0] | {"name": "Z2"}]},
                {"places": current, "sources": feeds}, {"interests": [{"name": "Deventer", "about": "x"}]},
                {"places": current + [current[0] | {"was": None}]}, {"places": [current[1] | {"name": current[0]["name"]}, current[0]]},
                {"places": [current[0] | {"was": ["x"]}]},
                {"interests": [{"name": "Film", "about": "x"}, {"name": "Film", "about": "y"}]}):
        try:
            news.save_settings(db, bad)
            raise AssertionError(f"accepted {bad}")
        except ValueError:
            pass

    news.save_settings(db, {"budgets": {"claude": 5, "mistral": 0}})
    assert news.budgets(db) == {"claude": 5.0, "mistral": 0.0}
    for bad in ({"claude": -1, "mistral": 0}, {"claude": float("nan"), "mistral": 0}, {"claude": "5", "mistral": 0}, {"claude": 5}):
        try:
            news.save_settings(db, {"budgets": bad})
            raise AssertionError(f"accepted {bad}")
        except ValueError:
            pass

    news.save_settings(db, {"prompts": {"rules": "Rules: be brief.", "report": news.REPORT_PROMPT + "\n"}})
    assert news.system_prompt(db, "new") == "\n".join([news.NEW_PROMPT, "Rules: be brief.", news.FORMATS["new"]])
    assert news.setting(db, "prompts", None) == {"rules": "Rules: be brief."}, "a prompt set back to its default isn't stored"
    news.save_settings(db, {"prompts": {"rules": ""}})
    assert news.system_prompt(db, "new").endswith("\n".join(["", news.RULES, news.FORMATS["new"]]))
    for bad in ({"prompts": {"secret": "x"}}, {"prompts": "x"}, {"threshold": 0.5}, []):
        try:
            news.save_settings(db, bad)
            raise AssertionError(f"accepted {bad}")
        except ValueError:
            pass


def test_http():
    server = news.ThreadingHTTPServer(("127.0.0.1", 0), news.Page)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    with urllib.request.urlopen(urllib.request.Request(base + "/api/stories", headers={"Accept-Encoding": "gzip"})) as r:
        assert r.headers["Content-Encoding"] == "gzip" and r.headers["Content-Type"] == "application/json"
        assert json.loads(gzip.decompress(r.read()))["stories"] == []
    with urllib.request.urlopen(base + "/api/search?q=pec+zwolle") as r:
        assert json.loads(r.read()) == {"stories": []}
    with urllib.request.urlopen(base + "/api/report") as r:
        assert r.read() == b"null"
    with urllib.request.urlopen(base + "/") as r:
        assert r.headers["Content-Encoding"] is None and r.read().startswith(b"<!doctype html>")
    try:
        urllib.request.urlopen(base + "/api/nothing")
        raise AssertionError("unknown paths are not found")
    except urllib.error.HTTPError as e:
        assert e.code == 404
    with urllib.request.urlopen(base + "/api/settings") as r:
        assert json.loads(r.read())["budgets"] == {"claude": news.CLAUDE_DAILY_BUDGET, "mistral": news.DAILY_BUDGET}

    def post(body, kind="application/json"):
        request = urllib.request.Request(base + "/api/settings", body, {"Content-Type": kind})
        try:
            with urllib.request.urlopen(request) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    status, data = post(b'{"budgets": {"claude": 7, "mistral": 1}}')
    assert status == 200 and data["budgets"] == {"claude": 7.0, "mistral": 1.0}
    status, data = post(b'{"budgets": {"claude": -7, "mistral": 1}}')
    assert status == 400 and json.loads(data)["error"].startswith("A spending cap")
    assert post(b"{not json")[0] == 400
    assert post(b'{"budgets": {"claude": 1' + b"0" * 400 + b', "mistral": 1}}')[0] == 400
    assert post(b"[" * 100_000)[0] == 400
    with tempfile.TemporaryDirectory() as tmp:
        news.DB = str(Path(tmp, "news.db"))
        busy = news.connect()
        busy.execute("UPDATE stories SET n = 0")  # a write transaction the processing run holds
        started = time.monotonic()
        status, data = post(b'{"budgets": {"claude": 7, "mistral": 1}}')
        assert status == 503 and b"busy" in data and time.monotonic() - started < 15, "a busy server says so in time"
        busy.rollback()
        assert post(b'{"budgets": {"claude": 7, "mistral": 1}}')[0] == 200
        busy.close()
        news.DB = ":memory:"
    assert post(b'{"budgets": {"claude": 7, "mistral": 1}}', "text/plain")[0] == 415, "what a web page can send unasked"
    server.shutdown()


def test_x_posts():
    t = news.now()
    pec, fan = SimpleNamespace(id=1, username="PECZwolle"), SimpleNamespace(id=2, username="fan")

    def post(n, text, user=pec, **kw):
        return SimpleNamespace(**{"url": f"https://x.com/{user.username}/status/{n}", "rawContent": text, "user": user,
                                  "date": t, "retweetedTweet": None, "inReplyToTweetId": None, "inReplyToUser": None,
                                  "quotedTweet": None} | kw)

    long = "Selectie bekend voor het bekerduel tegen TOP Oss. " * 25
    tweets = [post(1, "Twee debuten in één week 🐺\n\nNa zijn debuut maakte Gilles zijn debuut voor Oranje O19. https://t.co/Z8mcoXZB1a"),
              post(2, "Mooi &amp; terecht! https://t.co/abc", quotedTweet=post(9, "Mijn eerste goal https://t.co/x", user=fan)),
              post(3, "RT @fan: Mijn eerste goal", retweetedTweet=post(9, "Mijn eerste goal", user=fan)),
              post(4, "@fan Dank je!", inReplyToTweetId=40, inReplyToUser=fan),
              post(5, long, inReplyToTweetId=41, inReplyToUser=pec),
              post(6, "https://t.co/onlyaphoto"),
              post(7, "Gesponsord bericht", user=fan),
              post(8, "@weg Graag gedaan", inReplyToTweetId=42),  # a reply to an account X no longer shows
              post(10, "🐺🐺🐺 https://t.co/foto"),
              post(11, "💙", quotedTweet=post(12, "Ik teken bij PEC Zwolle!", user=fan))]
    logins, failure, reading = [], None, []

    class API:
        def __init__(self, path, raise_when_no_account):
            assert raise_when_no_account, "an unavailable login must fail the fetch, not wait for it"
            self.pool = self

        async def add_account_cookies(self, name, cookies):
            logins.append(cookies)

        async def user_by_login(self, handle):
            return pec if handle == "PECZwolle" else None

        async def user_tweets(self, uid, limit):
            if failure:
                raise failure
            reading.append(uid)
            assert len(reading) == 1, "one X read at a time"
            await asyncio.sleep(0.05)
            reading.pop()
            for tweet in tweets:
                yield tweet

    real, news.twscrape = news.twscrape, SimpleNamespace(API=API, NoAccountError=news.twscrape.NoAccountError)
    assert FETCH({"url": "https://x.com/PECZwolle"}) == ([], "RuntimeError: no X login: create the x_cookies secret")
    os.environ["X_COOKIES"] = "auth_token=a; ct0=b"
    items, error = FETCH({"url": "https://x.com/PECZwolle/"})
    assert error is None and logins == ["auth_token=a; ct0=b"]
    assert [a["url"] for a in items] == ["https://x.com/PECZwolle/status/1", "https://x.com/PECZwolle/status/2",
                                         "https://x.com/PECZwolle/status/5", "https://x.com/PECZwolle/status/11"], \
        "own posts, its quotes and its threads"
    assert items[0]["title"] == "Twee debuten in één week 🐺 Na zijn debuut maakte Gilles zijn debuut voor Oranje O19."
    assert items[0]["summary"] == "Twee debuten in één week 🐺\n\nNa zijn debuut maakte Gilles zijn debuut voor Oranje O19."
    assert items[0]["published"] == t and items[0]["outlet"] is None
    assert items[1]["summary"] == "Mooi & terecht!\n\nQuoting @fan: Mijn eerste goal", "a quote carries what it quotes"
    assert len(items[2]["title"]) <= 120 and items[2]["title"].endswith(" …") and items[2]["summary"] == long.strip(), "a long post is kept whole"
    assert items[3]["title"] == "💙 Quoting @fan: Ik teken bij PEC Zwolle!", "a quote's title says what it quotes"
    results = []
    threads = [threading.Thread(target=lambda: results.append(FETCH({"url": "https://x.com/PECZwolle"})[1]))
               for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results == [None, None], results
    assert FETCH({"url": "https://Mobile.Twitter.com/nobody"}) == (
        [], "LookupError: X didn't answer or has no account @nobody")
    tweets = []
    assert FETCH({"url": "https://x.com/PECZwolle"}) == ([], "LookupError: X sent no posts of @PECZwolle"), \
        "an account always has posts, so none means X didn't answer"
    failure = news.twscrape.NoAccountError("No account available for queue UserTweets")
    assert FETCH({"url": "https://x.com/PECZwolle"}) == (
        [], "RuntimeError: X didn't answer, refused the login or limits it; renew the x_cookies secret if this lasts")
    del os.environ["X_COOKIES"]
    news.twscrape = real

    asked, ask = [], news.ask
    news.ask = lambda db, model, kind, payload, tokens: asked.append(payload) or {"stories": []}
    story = {"articles": [{"url": "https://x.com/PECZwolle/status/1", "outlet": "PEC Zwolle", "title": "Post", "text": "Post"},
                          {"url": "https://rtvoost.nl/1", "outlet": "RTV Oost", "title": "Debuut", "text": "Debuut"}]}
    fp = news.fetch_page
    news.fetch_page = lambda url, teaser="", allow_private=False: None  # no network: the pick is what's under test
    news.read_pages(news.connect(), "model", [story])
    news.ask, news.fetch_page = ask, fp
    assert [a["outlet"] for a in asked[0]["stories"][0]["articles"]] == ["RTV Oost"], "an X post isn't offered to read"

    item = lambda url, title: dict(url=url, title=title, summary="", published=t, outlet=None)
    feeds = {"https://x.com/PECZwolle": ([item("https://x.com/PECZwolle/status/1", "GOAL! 🐺"),
                                          item("https://x.com/PECZwolle/status/2", "GOAL! 🐺"),
                                          item("https://x.com/PECZwolle/status/3", "Selectie bekend")], None),
             "https://peczwolle.nl/rss": ([item("https://peczwolle.nl/selectie", "Selectie bekend")], None)}
    fetch, news.fetch = news.fetch, lambda source: feeds[source["url"]]
    with tempfile.TemporaryDirectory() as tmp:
        news.SOURCES = Path(tmp, "sources.toml")
        news.SOURCES.write_text('Zwolle = [{ name = "PEC Zwolle", url = "https://x.com/PECZwolle" },'
                                ' { name = "PEC Zwolle", url = "https://peczwolle.nl/rss" }]\n')
        db = news.connect()
        news.collect(db)
    news.SOURCES, news.fetch = SOURCES, fetch
    assert db.execute("SELECT count(*) FROM articles").fetchone()[0] == 4, "posts are told apart by address, not headline"


test_parse()
test_outlet_key()
test_sources()
test_source_count()
test_collect()
test_collect_deadline()
test_group()
test_same_news()
test_translate_before_grouping()
test_language_backfill()
test_mistral_articles()
test_fetch_page()
test_fetch_hardening()
test_images()
test_fulltext()
test_prune()
test_reader_api()
test_x_posts()
test_write()
test_claude_writer()
test_tag()
test_notable()
test_morning()
test_search()
test_elsewhere()
test_order()
test_settings()
test_http()
print("ok")
