# macro

Sub-site repository for **SentryRadar Macro** (`https://sentryradar.github.io/macro/`). Plain static HTML/CSS/JS — no build step required.

## Setup (GitHub Web UI)

1. Create a public repository named `macro` inside the `sentryradar` organization.
2. Upload all files inside this `macro/` folder (`index.html`, `posts/`, `assets/`) to `main`.
3. Enable **Settings → Pages → Deploy from a branch** → `main` / `/ (root)`.

## Adding a New Indicator Briefing

1. Duplicate `posts/sample-indicator.html` as `posts/YYYY-MM-DD-country-indicator.html`.
2. Fill in Actual / Forecast / Previous metric cards, the **What This Means** analysis, FX / Rates / Equity impact cards, and official source links.
3. Add a new object at the top of the `INDICATORS` array in `index.html`:

```js
{
  title: "US CPI — December 2026",
  url: "posts/2026-12-10-us-cpi.html",
  date: "2026-12-10",
  country: "US", // Must be US, KR, or JP to match filter buttons
  indicator: "CPI / Inflation",
  tags: ["Inflation", "BLS"],
  excerpt: "One- or two-sentence summary for the archive list."
}
```
