---
name: Pirate Paper
description: Extract DOI from a research paper URL, verify availability on Sci-Hub, and optionally download PDF
---

Find and optionally download a research paper via Sci-Hub.

## Instructions

### Step 1: Identify the input type from the user's request
- If it's a DOI (starts with `10.` or contains `doi.org/10.`), extract just the DOI portion
- If it's a URL to a journal/publisher site, use webfetch to load the page and extract the DOI from:
  - Meta tags: `<meta name="citation_doi">`, `<meta name="DC.identifier">`
  - The page content (look for patterns like `doi.org/10.xxxx/xxxxx` or `DOI: 10.xxxx/xxxxx`)
- If it's a paper title, use websearch to find the paper and extract the DOI

### Step 2: Find the current Sci-Hub domain
- First try webfetch on `https://sci-hub.shop/` to get the current mirror list
- Known working mirrors: sci-hub.kvnp.top, sci-hub.al, sci-hub.mk, sci-hub.ee, sci-hub.vg, sci-hub.st, sci-hub.ren
- If sci-hub.shop fails, use websearch: `sci-hub current working mirror site 2026`

### Step 3: Verify availability and extract PDF URL
Use the shell with curl to fetch the Sci-Hub page and extract the PDF URL:
```bash
curl -s "https://sci-hub.kvnp.top/<DOI>" | grep -oE 'src="[^"]*\.pdf[^"]*"'
```
- If a PDF URL is found (e.g., `src="https://sci.bban.top/pdf/....pdf"`), the paper is available
- Extract the clean PDF URL (remove `src="` prefix, `"` suffix, and any `#view=...` fragment)

### Step 4: Show results and offer download
Display to the user:
- Paper title/metadata (if found)
- DOI
- Sci-Hub mirror links
- Direct PDF URL (if found)

End your response with: "Do you want me to download it?"

Then STOP and wait. Do nothing else until user responds.

### Step 5: Download (only if user says yes)
If user responds affirmatively (yes, y, sure, etc.):
1. Create a safe filename from the DOI: replace `/` with `_`, add `.pdf` extension
2. Download to `~/Downloads/` using:
   ```bash
   curl -sL "<PDF_URL>" -o ~/Downloads/<filename>.pdf
   ```
3. Verify download succeeded by checking file exists and starts with `%PDF`
4. Report the file path and size

## Example Usage

```
@pirate-paper https://www.nature.com/articles/nature12373
@pirate-paper 10.1016/j.cell.2019.05.031
@pirate-paper "Attention Is All You Need" transformer paper
```
