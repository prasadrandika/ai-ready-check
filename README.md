# ai-ready-check

**Does your website give AI assistants what they need to recommend you?**

More customers now ask ChatGPT, Gemini, Perplexity or Claude *"who's a good plumber in Tulsa?"* instead of searching. Those assistants lean on simple, machine-readable facts. `ai-ready-check` tests a local business website for the 10 basics in a few seconds.

- No API keys, no AI calls, no tracking. Python standard library only.
- Reads the homepage, up to 3 linked pages (FAQ, services, contact, about) and `robots.txt`.
- Works as a CLI, a Python library, or a GitHub Action.

```
$ ai-ready-check acmeplumbing.com --city "Tulsa, OK"

AI-ready check for https://acmeplumbing.com/
7 of 10 checks passed

  ✓ City in the homepage title or main heading
  ✗ Business details code (LocalBusiness schema)
      No LocalBusiness schema on the main pages.
      Fix: Add LocalBusiness JSON-LD (name, address, phone, hours, service area) to the homepage.
  ✓ FAQ that answers customer questions
  ...
  ✗ AI assistants allowed to read the site
      robots.txt blocks: GPTBot, ClaudeBot.
```

## The 10 checks

| Check | Why it matters |
|---|---|
| City in the title or main heading | Assistants match "trade + city" first |
| LocalBusiness schema (JSON-LD) | Name, address, phone, hours in a form machines read exactly |
| FAQ | Assistants answer questions; pages that answer them get quoted |
| Opening hours | "Open now?" / "emergency" questions |
| Phone as plain text | Numbers inside images can't be read |
| Licence / insurance mentioned | A trust signal assistants often repeat |
| Reviews or testimonials | Social proof on your own site |
| Meta description | The one-line summary many tools show |
| https | Some tools skip insecure sites |
| AI crawlers not blocked in robots.txt | GPTBot, OAI-SearchBot, ChatGPT-User, PerplexityBot, ClaudeBot, Google-Extended |

## Install

```bash
pip install git+https://github.com/prasadrandika/ai-ready-check
ai-ready-check yourbusiness.com --city "Your City, ST"
ai-ready-check yourbusiness.com --json            # machine-readable
ai-ready-check yourbusiness.com --min-score 8     # exit 1 if fewer than 8 pass (CI)
```

## Python

```python
from ai_ready_check import check_site
r = check_site("yourbusiness.com", "Tulsa, OK")
print(r.passed, "/", r.total)
for c in r.checks:
    print(c.passed, c.label, c.fix)
```

## GitHub Action

Agencies: run it on every client site, weekly.

```yaml
- uses: prasadrandika/ai-ready-check@v0.1.0
  with:
    url: clientsite.com
    city: "Omaha, NE"
    min-score: 8
```

## Limits (honest)

This checks the **website only**. AI assistants also use your Google Business Profile, reviews and mentions on other sites, and their answers change from run to run. A perfect score doesn't mean you'll be recommended, and the text checks are simple pattern matches, not a full audit.

To see whether AI assistants **actually name a business** for real customer questions, there's a free AI visibility report at **[askedfirsthq.com](https://askedfirsthq.com/free-report.html)** (made by the same author), and city-by-city research in the [AI Visibility Index](https://askedfirsthq.com/ai-visibility-index.html).

## License

MIT · by [Randika Prasad](https://github.com/prasadrandika) (also made [luna-check](https://github.com/prasadrandika/luna-check))
