# 🚀 Publishing Your Delivery Briefs to GitHub

A simple guide to uploading your **DiDi, Uber and Rappi brief notebooks** as two GitHub repositories:

| Folder on your computer | Repository on GitHub |
|---|---|
| `C:\Users\Andres\projects\mx-delivery-briefs` | `mx-delivery-briefs` |
| `C:\Users\Andres\projects\mx-delivery-intelligence` | `mx-delivery-intelligence` |
# 🇲🇽 Mexico Delivery & Mobility: Competitor Briefs

Turn the latest news into an **AI-written competitor brief** for each of the big platforms in Mexico's delivery and mobility market.

There's one notebook per company:

| 📓 Notebook | 🏢 Company | 🕷️ Scraper |
|---|---|---|
| `uber_brief.ipynb` | **Uber**: rides, Uber Eats | `uber_scraper.py` |
| `rappi_brief.ipynb` | **Rappi**: delivery, Turbo, RappiCard, **plus its current promotions** (read from its public terms and conditions) | `rappi_scraper.py` |
| `didi_brief.ipynb` | **DiDi**: rides, DiDi Food, DiDi Card | `didi_scraper.py` |

---

## ⚙️ How it works

Each notebook runs five steps:

| Step | What happens |
|---|---|
| **1. Collect** 📰 | The scraper reads Google News (Mexico and global editions), Mexican business media and the company's own channels. It removes duplicates and tags each story by topic and market. |
| **2. Digest** 📋 | All stories go into one numbered list (`[S1]`, `[S2]`, …) that every model can cite. |
| **3. Write** ✍️ | The same list goes to every model you pick: **OpenAI, Claude, Gemini, DeepSeek**, or **local models** through Ollama. |
| **4. Compare** ⚖️ | Each brief gets an automatic score: how much is cited, made-up sources, sections present, cost and time. You see what a more expensive model actually buys. |
| **5. Save** 💾 | The briefs (Markdown, optionally JSON) and the comparison table are saved to `briefs/`. |

> 💡 **Each scraper works on its own.** It carries its own copy of the fetching, de-duplication and citation code, so you can run any one of them alone (`python rappi_scraper.py`, or the notebook next to it).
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
Copy `.env.example` to `.env`, then add keys **only for the providers you'll use**:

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
1. Open a notebook in **Jupyter** or **VS Code**.
2. Select the **`.venv`** kernel.
3. Pick your models in **section 3**.
4. Click **Run All**.

---

## 🔒 What stays on your computer

`.gitignore` keeps these files out of the repository:

| File | What it is |
|---|---|
| `.env` | Your API keys |
| `*_intel.db` | Each scraper's memory of stories it has already seen, so `ONLY_NEW = True` briefs only on new stories. It's created on the first run. |
| `briefs/` | Your generated briefs, comparison tables and CSVs |

---

## 🤝 Using the scrapers responsibly

- **What they read:** public news only. That means Google News RSS searches, Mexican business media, the companies' own newsrooms and Rappi's public promotion terms.
- **How much:** a small number of requests per run, in parallel threads. Please keep it that way.
- **Scheduling or scaling up?** Check each site's terms first.
- **Double-check the briefs.** They're written by AI. Every point cites its source, but check the links before acting on anything.

---

## 🔗 See also

**`mx-delivery-intelligence`** runs all three scrapers together and writes **one consolidated brief** of the whole market, with an optional analyst agent that reasons on top of it.
Both folders are already prepared. You just need to set up git once, then upload each folder.

---

## 🗺️ The big picture

1. **Part 1: Introduce yourself to git** (once per computer). Set your name and email.
2. **Part 2: Upload `mx-delivery-briefs`.** Create an empty repo on GitHub, then push the folder.
3. **Part 3: Upload `mx-delivery-intelligence`.** Same steps, second folder.

> 💡 **Next step right now:** set your git name and email, then create the first empty repository on GitHub.

---

## 💻 Where do I type these commands?

In a **terminal**: a window where you type a command and press **Enter**. Pick whichever you like.

### Option 1: VS Code's built-in terminal (easiest)
1. Press **Ctrl + `** (the backtick key, usually above Tab), or use the menu **View → Terminal**.
2. A panel opens at the bottom showing something like:
   ```
   PS C:\Users\Andres\projects\llm_engineering>
   ```
3. Click inside it, paste a command, and press **Enter**.

### Option 2: Windows PowerShell
1. Press the **Windows key**, type `PowerShell`, and open **Windows PowerShell**.
2. Type or paste commands the same way.

### Option 3: Inside Claude Code
Start a line with `!` and the command runs right there, so Claude sees the output and can help if something breaks:
```
! git config --global --list
```

### ✅ Tips
- **Paste** with **Ctrl + V** or a right-click.
- **Run one line at a time**, in order.
- **`cd` picks the folder you're working in.** Every command after it acts on that folder. That's why each upload starts with:
  ```powershell
  cd C:\Users\Andres\projects\mx-delivery-briefs
  ```
  If you open a new terminal later, run the `cd` line again first.
- **Part 1** can run from any folder. **Parts 2 and 3** must start with their `cd` line.

---

## 🤝 Want Claude to do the local steps?

Claude can run all the computer-side steps for you (`git init`, add files, check the file list, commit, connect and push) and show you the result at each step.

**You only need to:**
- [ ] Create the two **empty** repositories on github.com (Parts 2.1 and 3.1)
- [ ] Share your **GitHub username**, plus the **name and private email** for Part 1
- [ ] **Approve the GitHub sign-in** in your browser on the first push

---

## 🔁 Keeping the two folders in sync

Some files live in both repos. After editing one in the briefs folder, copy it to the intelligence folder. For example, after editing `uber_scraper.py`:

```powershell
Copy-Item C:\Users\Andres\projects\mx-delivery-briefs\uber_scraper.py C:\Users\Andres\projects\mx-delivery-intelligence\
```

---

## 🛠️ Troubleshooting

Find the message you see, then follow the fix.

### ❌ `Author identity unknown`
**Why:** Part 1 (your name and email) was skipped.
**Fix:** Run the three `git config` lines from Part 1, then commit again.

### ❌ `error: src refspec main does not match any`
**Why:** Nothing has been committed yet, or your branch is called `master`.
**Fix:** Run your `git commit ...` line first, then:
```powershell
git branch -M main
git push -u origin main
```

### ❌ `! [rejected] main -> main (fetch first)`
**Why:** GitHub already has a file you don't (you ticked *README* or *License* when creating the repo).
**Fix:**
```powershell
git pull --rebase origin main
git push -u origin main
```

### ❌ `remote origin already exists`
**Why:** You ran `git remote add` twice.
**Fix:** Update the address instead:
```powershell
git remote set-url origin https://github.com/YOUR-USERNAME/<repo>.git
```

### ❌ `Repository not found`
**Why:** There's a typo in the URL or username, or the repo wasn't created.
**Fix:** Copy the correct URL from the repo's GitHub page (green **Code** button), then use `git remote set-url` as shown above.

### ❌ Terminal asks for a password, or says `Authentication failed`
**Why:** The browser sign-in didn't start.
**Fix:**
```powershell
git config --global credential.helper manager
```
Then push again. Still failing? Create a token at **GitHub → Settings → Developer settings → Personal access tokens** and paste it when asked for a password.

---

## ⚠️ Important: if your `.env` file ever gets committed

Your `.env` file holds your API keys. It should **never** reach GitHub.

### Not pushed yet? Easy fix.
```powershell
git rm --cached .env
git commit --amend --no-edit
```
The file stays on your computer but is removed from the commit.

### Already pushed? Act immediately.
🔑 **Treat every key in it as stolen.** Revoke and replace each one on its provider's site:
- OpenAI
- Anthropic
- Google
- DeepSeek

Deleting the file in a later commit **does not help**: it stays in the repository's history, and bots scan GitHub for leaked keys within minutes.# Mexico delivery and mobility: competitor briefs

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
