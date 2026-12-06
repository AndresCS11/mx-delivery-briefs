# Mexico delivery and mobility: competitor briefs

Three notebooks that each write an **LLM competitor brief** on one platform in Mexico's delivery and mobility market, from the latest news:

| Notebook | Company | Scraper |
|---|---|---|
| `uber_brief.ipynb` | Uber (rides, Uber Eats) | `uber_scraper.py` |
| `rappi_brief.ipynb` | Rappi (delivery, Turbo, RappiCard), **plus its promotions in force**, read from its public terms and conditions | `rappi_scraper.py` |
| `didi_brief.ipynb` | DiDi (rides, DiDi Food, DiDi Card) | `didi_scraper.py` |

## What each notebook does

1. **Collect**: the scraper reads Google News (Mexico and global editions), Mexican business media and the company's own channels, removes duplicates, and tags each story by topic and market.
2. **Digest**: one numbered list (`[S1]`, `[S2]`, ...) that every model can cite.
3. **Write**: the same digest goes to every model you choose: OpenAI, Claude, Gemini, DeepSeek, and local models through Ollama.
4. **Compare**: each brief is scored automatically (how much is cited, made-up sources, sections present, cost, time), so you can see what a more expensive model actually buys.
5. **Save**: the briefs (Markdown, optionally JSON) and the comparison table go to `briefs/`.

Each scraper is self-contained: it carries its own copy of the fetching, de-duplication and citation code, so any one of them runs on its own (`python rappi_scraper.py`, or the notebook next to it) without the others. A fix to that shared code has to be made in each file.

## Setup

You need Python 3.11 or later.

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
```

Then copy `.env.example` to `.env` and add the API keys for the providers you want to use. You only need the ones you turn on:
`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `DEEPSEEK_API_KEY`.
For Claude you can also skip the key and sign in once with `ant auth login`.

**Local models (optional, free):** install [Ollama](https://ollama.com), keep it running, and pull a model, e.g. `ollama pull llama3.2`.

Open the notebook in Jupyter or VS Code, select the `.venv` kernel, choose your models in **section 3**, then **Run All**.

## What stays on your machine

`.gitignore` keeps these out of the repository:

| File | What it is |
|---|---|
| `.env` | Your API keys |
| `*_intel.db` | Each scraper's memory of the stories it has already seen, so `ONLY_NEW = True` can brief on new stories only. It is created on the first run |
| `briefs/` | The generated briefs, comparison tables and CSVs |

## A note on the scrapers

They read public news: Google News RSS searches, Mexican business media, the companies' own newsrooms and Rappi's public promotion terms.
They send a small number of requests per run, in parallel threads. Keep it that way, and check each site's terms before running them on a schedule or at scale.
The briefs are written by LLMs: every point cites its source, but check the links before acting on one.

## See also

`mx-delivery-intelligence` runs all three scrapers together and writes **one consolidated brief** of the market, with an optional analyst agent that reasons on top of it.
