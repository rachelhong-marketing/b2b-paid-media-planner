---
name: competitor-ad-scan
description: Scan the ads competitors are running, from public ad libraries and their landing pages, log them, and build a competitor ad scan report (Word and Markdown). Shows where they advertise, what they say, what they offer, which ads target a rival's customers, what is new since the last scan, and questions for the paid media plan. Public libraries only, read-only, in the user's own visible browser. Use when someone wants to know what competitors are advertising, wants a competitor ad report, or is planning paid media and wants to see the field first.
---

# Competitor ad scan

Part of step 5 (Set up paid media). Before you plan channels and budget, look at what competitors are already running. You read public ad libraries the way a person would, log each ad, and the Python tool counts it and builds the report. You never invent an ad, a number or a reason.

## Say this to the user first
- This reads public ad libraries and landing pages only. It never logs in, never clicks an ad, never fills a form, and never sends anything.
- Ad libraries are public, but their terms can limit automated use. Pages are read slowly in the user's own visible browser, a few at a time, like a person would. LinkedIn bans automated viewing in its terms, so keep the volume very low and get a yes first.
- No library has competitors' spend or results. The report counts ads. It cannot say which ads work.
- Get a yes before you start. If they say no, ask them to browse the libraries and paste each ad into the log.

## Hard limits
- **Visible window only.** The user's own browser. No hidden tabs, no fast scripts.
- **Volume.** At most 5 competitors and 15 ads per competitor per library per run. Wait 8 seconds between pages.
- **Stop at any block.** A CAPTCHA, a "verify it's you" screen, a login request or a rate-limit message means stop and tell the user. Do not retry that day.
- **Do not click ads.** Open the library entry or read the landing page address from the library. Clicking ads costs the competitor money and can look like click fraud.
- **Do not fill forms.** For a gated offer, log the title and that it needs a form, and nothing behind it.

## Where to look
1. **LinkedIn Ad Library** (linkedin.com/ad-library): search by company name. Shows ads from the last 12 months, with format and landing page.
2. **Google Ads Transparency Center** (adstransparency.google.com): search by advertiser or website. Shows search, display and YouTube ads, with regions and dates.
3. **Meta Ad Library** (facebook.com/ads/library): search by page name. Shows active ads on Facebook and Instagram.
4. **Landing pages:** the address each ad links to, to read the offer and whether it needs a form.
5. Other libraries (Reddit, X, programmatic) if the user wants them. Say plainly where a library does not exist.

Competitor names come from the user. For a name with several advertiser accounts (for example a parent brand and a product brand), log which account the ad came from in `notes`.

## What to log
One row per ad in `competitor-ads.csv` (columns as in `sample-data/competitor-ads-sample.csv`):
`date_seen, competitor, channel, ad_format, headline, summary, message_theme, offer, cta, keywords, landing_page, url, gated, notes`

- **headline:** the short headline as shown, 200 characters at most.
- **summary:** one or two sentences in **your own words**, 300 characters at most. Never paste the full ad text.
- **channel:** one of `linkedin-ads, google-search-ads, google-display-ads, youtube-ads, meta-ads, reddit-ads, x-ads, programmatic-display, sponsored-content, other`.
- **ad_format:** single image, video, carousel, document ad, message ad, event ad, text ad, display banner.
- **message_theme:** a short phrase for the ad's main message, such as "measurement" or "ease of setup". Use the same phrase for the same idea across competitors, or the counts will not line up. Reuse phrases you have already used.
- **offer and cta:** what the ad asks the reader to do, exactly as shown. Blank if none.
- **keywords:** for search ads, the search terms the library shows, separated by semicolons. Blank otherwise.
- **url:** the library entry for the ad. **landing_page:** where it leads.
- **gated:** `yes` if the landing page needs a form, `no` if not, blank if unsure.

## Build the report
1. `python3 -m competitor_ads check competitor-ads.csv` and fix every FAIL.
2. `python3 -m competitor_ads report --observations competitor-ads.csv --brand "<company>" --our-channels <channels the user advertises on> --our-offers "<offer types the user uses>" --previous <last-scan.csv> --out output/competitor-ad-scan`
3. Show the user the Word file (`.docx`) and read it with them.
4. Add judgment only from what the report shows. Say which counts are small. Never say an ad "works" or "performs".
5. Keep the log and pass it as `--previous` next time, so the report shows what is new.

## Never
- Invent an ad, a date, a statistic or a quote.
- Put spend, impressions or click numbers in the log. Public libraries do not have them.
- Say why a competitor chose a message or channel.
- Name the user's employer or a client in the log or the report.
