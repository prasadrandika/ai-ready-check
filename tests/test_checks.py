import ai_ready_check as arc

HOME = """<html><head><title>Acme Plumbing | Plumber in Tulsa</title>
<meta name="description" content="Family plumbers serving Tulsa and nearby towns since 1990, with 24/7 emergency service.">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"Plumber","name":"Acme"}</script></head>
<body><h1>Plumber in Tulsa</h1><a href="/faq">FAQ</a><a href="/contact-us">Contact</a><a href="/photo.jpg">x</a>
Call (918) 555-1234. Licensed and insured. Read our reviews.</body></html>"""
PAGES = {
    "https://acme.com/": HOME,
    "https://acme.com/faq": "<h2>Frequently asked questions</h2> Open Monday 8-5",
    "https://acme.com/contact-us": "<p>hi</p>",
    "https://acme.com/robots.txt": "User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nAllow: /\n",
}


def fake(url):
    return PAGES.get(url, "")


def test_full_site():
    r = arc.check_site("acme.com", "Tulsa, OK", fetcher=fake)
    got = {c.key: c.passed for c in r.checks}
    assert got == {"city": True, "schema": True, "faq": True, "hours": True, "phone": True, "trust": True,
                   "reviews": True, "meta": True, "https": True, "aibots": False}
    assert r.passed == 9 and r.total == 10
    assert "GPTBot" in [c for c in r.checks if c.key == "aibots"][0].detail


def test_no_city_check_without_city():
    r = arc.check_site("acme.com", fetcher=fake)
    assert "city" not in {c.key for c in r.checks} and r.total == 9


def test_robots():
    assert arc.robots_blocks("User-agent: *\nDisallow: /\n", "ClaudeBot")
    assert not arc.robots_blocks("User-agent: *\nDisallow: /wp-admin/\n", "GPTBot")
    assert not arc.robots_blocks("User-agent: GPTBot\nDisallow: /\n", "ClaudeBot")
    assert arc.robots_blocks("User-agent: GPTBot\nUser-agent: ClaudeBot\nDisallow: /\n", "ClaudeBot")
    assert not arc.robots_blocks("User-agent: *\nDisallow: /\nAllow: /\n", "GPTBot")


def test_normalize():
    assert arc.normalize_url("Acme.com") == "https://acme.com/"
    for bad in ("", "ftp://x.com", "localhost"):
        try:
            arc.normalize_url(bad)
            raise AssertionError(bad)
        except ValueError:
            pass


def test_unreachable():
    try:
        arc.check_site("nosuch.example", fetcher=lambda u: "")
        raise AssertionError
    except ConnectionError:
        pass
