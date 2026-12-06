# 🇲🇽 Mexico Delivery & Mobility: Competitor Briefs

Turn the latest news into an **AI-written competitor brief** for each of the big platforms in Mexico's delivery and mobility market.

There's one folder per company, with its notebook and its scraper:

| 📁 Folder | 🏢 Company | 📓 Notebook | 🕷️ Scraper |
|---|---|---|---|
| `uber/` | **Uber**: rides, Uber Eats | `uber_brief.ipynb` | `uber_scraper.py` |
| `rappi/` | **Rappi**: delivery, Turbo, RappiCard, **plus its current promotions** (read from its public terms and conditions) | `rappi_brief.ipynb` | `rappi_scraper.py` |
| `didi/` | **DiDi**: rides, DiDi Food, DiDi Card | `didi_brief.ipynb` | `didi_scraper.py` |

`requirements.txt`, `.env.example` and your `.env` stay in the main folder, shared by all three.

---

## ⚙️ How it works

Each notebook runs five steps:

| Step | What happens |
|---|---|
| **1. Collect** 📰 | The scraper reads Google News (Mexico and global editions), Mexican business media and the company's own channels. It removes duplicates and tags each story by topic and market. |
| **2. Digest** 📋 | All stories go into one numbered list (`[S1]`, `[S2]`, …) that every model can cite. |
| **3. Write** ✍️ | The same list goes to every model you pick: **OpenAI, Claude, Gemini, DeepSeek**, or **local models** through Ollama. |
| **4. Compare** ⚖️ | Each brief gets an automatic score: how much is cited, made-up sources, sections present, cost and time. You see what a more expensive model actually buys. |
| **5. Save** 💾 | The briefs (Markdown, optionally JSON) and the comparison table are saved to `briefs/`, inside the company's folder. |

> 💡 **Each scraper works on its own.** It carries its own copy of the fetching, de-duplication and citation code, so you can run any one of them alone (`python rappi/rappi_scraper.py`, or the notebook next to it).
>
> ⚠️ The catch: if you fix that shared code, **fix it in every scraper file**.

---

## 🚀 Getting started

### 1. Install
You need **Python 3.11 or later**.

```bash
python -m venv .venv
```

Activate it:

```bash
# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

Install the packages:

```bash
pip install -r requirements.txt
```

### 2. Add your API keys 🔑
In the main folder, copy `.env.example` to `.env` (the notebooks find it from their subfolders), then add keys **only for the providers you'll use**:

| Provider | Key |
|---|---|
| OpenAI | `OPENAI_API_KEY` |
| Claude | `ANTHROPIC_API_KEY` (or skip it and sign in once with `ant auth login`) |
| Gemini | `GOOGLE_API_KEY` |
| DeepSeek | `DEEPSEEK_API_KEY` |

### 3. (Optional) Use free local models 🖥️
1. Install [Ollama](https://ollama.com) and keep it running.
2. Pull a model:
   ```bash
   ollama pull llama3.2
   ```

### 4. Run it ▶️
1. Open a notebook (e.g. `uber/uber_brief.ipynb`) in **Jupyter** or **VS Code**.
2. Select the **`.venv`** kernel.
3. Pick your models in **section 3**.
4. Click **Run All**.

---

## 🔒 What stays on your computer

`.gitignore` keeps these files out of the repository:

| File | What it is |
|---|---|
| `.env` | Your API keys |
| `*/*_intel.db` | Each scraper's memory (next to its scraper) of stories it has already seen, so `ONLY_NEW = True` briefs only on new stories. It's created on the first run. |
| `*/briefs/` | Your generated briefs, comparison tables and CSVs |

---

## 🤝 Using the scrapers responsibly

- **What they read:** public news only. That means Google News RSS searches, Mexican business media, the companies' own newsrooms and Rappi's public promotion terms.
- **How much:** a small number of requests per run, in parallel threads. Please keep it that way.
- **Scheduling or scaling up?** Check each site's terms first.
- **Double-check the briefs.** They're written by AI. Every point cites its source, but check the links before acting on anything.

---

## 🔗 See also

**`mx-delivery-intelligence`** runs all three scrapers together and writes **one consolidated brief** of the whole market, with an optional analyst agent that reasons on top of it.
