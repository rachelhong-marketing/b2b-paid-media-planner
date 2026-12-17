# B2B Paid Media Planner

> **B2B Campaign Toolkit**, step 5 of 10
>
> [1. Position](https://github.com/rachelhong-marketing/b2b-product-marketing-agent) → [2. Plan](https://github.com/rachelhong-marketing/b2b-campaign-assistant) → [3. Content](https://github.com/rachelhong-marketing/b2b-content-strategy-assistant) → [4. Audit](https://github.com/rachelhong-marketing/b2b-geo-audit-kit) → **5. Set up** → [6. Test](https://github.com/rachelhong-marketing/b2b-campaign-test-planner) → [7. Reach](https://github.com/rachelhong-marketing/b2b-outreach-nurture-agent) → [8. Report](https://github.com/rachelhong-marketing/b2b-campaign-reporting-agent) → [9. Prove](https://github.com/rachelhong-marketing/b2b-pipeline-attribution-tool) → [10. Optimize](https://github.com/rachelhong-marketing/b2b-paid-media-optimizer)

A practical reference for B2B marketers on how to plan paid media campaigns, build retargeting audiences, and track marketing's contribution to pipeline in Salesforce. It includes a **budget forecast** that turns your past campaign results into a budget by channel for a lead goal, and a **launch checker** that builds tracking links and catches tracking mistakes before the ads go live.

Built from years of experience running demand gen programs at B2B SaaS and professional services companies.

## What you give it, and what you get back

### What you give it

| You provide | What it is | Used for |
|---|---|---|
| Historical campaign results (for the forecast) | One row per month and channel: spend, impressions, clicks, leads, MQLs, SALs, SQLs ([sample](sample-data/campaign-history-sample.csv)) | Forecasting budget |
| Goal or budget (for the forecast) | For example 120 MQLs in 3 months, or a $90,000 budget | Forecasting budget |
| Campaign details | Landing page, platform, audience, ad names, launch date | Building tagged links |
| UTM tracker | A spreadsheet with one row per ad and its tagged link ([blank template](templates/utm-tracker-template.csv)) | Checking before launch |
| Salesforce campaign list (optional) | The campaigns that already exist in Salesforce ([sample](sample-data/salesforce-campaigns-sample.csv)) | Making sure every ad has a campaign to credit |
| Competitor ad log (optional, for the competitor ad scan) | One row per competitor ad you saw in a public ad library: channel, headline, a summary in your own words, offer, link ([sample](sample-data/competitor-ads-sample.csv)) | Seeing the field before you plan |
| Your own ad partners (optional) | Add any partner not already in the [approved names list](rules/sources.csv), such as a new syndication vendor | Naming rules |

### What you get back

| Output | What it looks like | Command |
|---|---|---|
| Budget forecast | For a goal: the budget needed, split by channel, with the impressions, clicks, leads, MQLs, SALs and SQLs that spend implies, and a low, base and high case. For a budget: what it should return | [Example](docs/example-forecast.md), `plan`, `budget` |
| Tagged links | A correct link for each ad, built from its details | `build` |
| Launch check | Each row ready or not, with every problem explained in plain English and the fix | `check` |
| Cleaned tracker | A copy with formatting fixed and links rebuilt. Wrong sources and duplicate tags are left for a person to decide | `check --fixed` |
| Competitor ad scan | A Word report on what competitors advertise: where, what they say, what they offer, which ads aim at a rival's customers, what is new, and questions for your plan | [Example](docs/example-competitor-ad-scan.md), `competitor_ads report` |
| Approved names list | The exact spellings your team may use for where traffic comes from (`linkedin`) and how (`paid-social`) | `rules` |

### What the approved names list is for

Every tagged link says where the click came from (the **source**, such as `linkedin`) and what kind of ad it was (the **medium**, such as `paid-social`). Those words end up in your reports and in Salesforce.

If one person types `LinkedIn`, another types `linkedin` and a third types `linkdin`, your tools count them as three different sources. Reports split, totals don't add up, and some leads can't be traced to the ad that brought them in.

The approved names list ([`rules/sources.csv`](rules/sources.csv)) is the team's agreed spelling for each partner, the matching medium, and the Salesforce campaign type. The checker compares every link against it. A name that isn't on the list fails the check, and a near miss gets a suggestion ("`linkdin` — did you mean `linkedin`?").

Adding a new partner takes one row. For example, to start using a new syndication vendor, add its name, `content-syndication` as the medium, and `Content Syndication` as the Salesforce type.

The guides below (channels, retargeting, tracking, testing) are reference reading and don't need any input.

---

## Budget forecast: how much to spend to reach a lead goal

Give it your own past results by month and channel, and a goal. It works out each channel's cost per marketing qualified lead (MQL), sales accepted lead (SAL) or sales qualified lead (SQL), then finds the cheapest split of budget that reaches the goal. It shows the impressions, clicks and leads that spend implies, and a low, base and high case. Or give it a budget and it shows what the budget should return.

```bash
python3 -m budget_forecast check --history sample-data/campaign-history-sample.csv
python3 -m budget_forecast plan --history sample-data/campaign-history-sample.csv --goal sqls=60 --months 3 --test-share 0.1
python3 -m budget_forecast budget --history sample-data/campaign-history-sample.csv --amount 120000 --stage sals --months 3
```

With Claude Code, ask: "How much do we need to spend to get 300 MQLs next quarter, based on our history?" ([skill](.claude/skills/paid-media-budget-forecast/SKILL.md)). A full example is in [docs/example-forecast.md](docs/example-forecast.md).

**How it works.**
- Every rate is a pooled total from your history (all MQLs divided by all leads, and so on) over the last 12 months.
- Months too recent to have matured are left out of the SAL and SQL rates, because those leads have not had time to be accepted or qualified.
- The low and high cases come from how much each channel's cost moved month to month. With fewer than 4 months, it uses the best and worst month and says the range is thin.
- A channel needs at least 3 usable months and 10 outcomes to be forecast. Channels with less are left out, and the report suggests test budget there instead.
- A channel keeps its cost until its spend passes 1.25 times its highest month so far. Above that, the cost per outcome rises. This rise is a cautious assumption, not something measured. Change it in [`rules/forecast-rules.json`](rules/forecast-rules.json) once you have test results.
- No channel gets more than 60% of the budget unless you change it. `--min-share linkedin-ads=0.2` sets a floor for one channel, and `--test-share 0.1` holds back a share for channels with no history.

**What it does not do.** It does not use industry benchmarks, because those are not your numbers. It cannot know about seasonality, a new offer or a bidding change. Platform leads and CRM leads are often counted differently, so keep one source per column. Planning to MQLs favors the cheapest MQLs, which may convert worse later, so the report shows cost per SQL next to it and tells you when the channel ranking changes. A person sets the final budget.

---

## Launch checker: catch tracking mistakes before launch

Most attribution problems start on launch day: a capital letter in `utm_source`, two test versions with the same `utm_content`, a link copied from the wrong row, or a Salesforce campaign nobody created. Once the ads run, those leads can't be traced back. The launch checker catches these before launch, using the rules in [UTM Naming Convention](tracking/utm-naming-convention.md) and [Salesforce Campaign Hierarchy](tracking/salesforce-campaign-hierarchy.md).

### With Claude Code (no commands to type)

The repo includes a Claude Code skill, `.claude/skills/paid-media-launch-checker/SKILL.md`. Download the repo, open the folder in Claude Code, and ask:

- "Build links for our Q3 LinkedIn campaign: 3 video ads for CFOs, landing page yoursite.com/guide."
- "Check sample-data/utm-tracker-sample.csv against the Salesforce campaigns before we launch."
- "Which sources and mediums are we allowed to use?"

It builds or checks the links, explains every problem in plain English with the fix, and can save a cleaned-up copy of the tracker. The rules come from the Python code, not the AI.

### From the command line

Python 3 only, nothing to install.

```bash
python3 -m launch_checker build --url https://yoursite.com/guide --source linkedin --medium paid-social \
  --campaign 2026-q3-abm-tech-sector --content video-cfo
python3 -m launch_checker check sample-data/utm-tracker-sample.csv --salesforce sample-data/salesforce-campaigns-sample.csv
python3 -m launch_checker check my-tracker.csv --fixed my-tracker-fixed.csv
python3 -m launch_checker rules
python3 -m unittest discover -s tests
```

### What it checks

| Check | Example it catches | Level |
|---|---|---|
| Format | `LinkedIn` or `Carousel CMO` instead of `linkedin`, `carousel-cmo` | Fix before launch |
| Shared source list | `linkdin` (suggests `linkedin`) | Fix before launch |
| Source and medium pair | `linkedin` with `paid-search` | Fix before launch |
| Link matches its columns | The tagged link says `banner-728x90`, the tracker says `banner-300x250` | Fix before launch |
| One `utm_content` per ad | Test versions A and B both tagged `video-cfo-a` | Fix before launch |
| Landing page | `http://`, a stray space, or UTMs already in the page URL | Fix before launch |
| Salesforce campaign exists | No campaign for the Bing Search row, so its leads won't be credited | Fix before launch |
| Campaign name format | `q4-retargeting` instead of `2026-q4-retargeting` | Warning |
| Campaign period vs. launch date | Named `2026-q3` but launches in October | Warning |
| `utm_content` on social and display | A display ad with no `utm_content` | Warning |
| `utm_term` only on search | A keyword on a Meta ad | Warning |
| Salesforce parent and type | No parent campaign, or type "Paid Social" on a display campaign | Warning |
| GCLID reminder | Google Search links: turn on auto-tagging and capture the GCLID | Note |

On the made-up sample tracker, 7 of 14 links are ready to launch. The other 7 each have a planted mistake. `--fixed` cleans up format and rebuilds every link from its columns. It leaves wrong sources, mediums and duplicate content for a person to decide.

The approved source and medium names live in [`rules/sources.csv`](rules/sources.csv). Add your own partners there.

All sample data in [`sample-data/`](sample-data/) is made up.

---

## Competitor ad scan: see what competitors are running before you plan

Before you choose channels and budget, look at what competitors already advertise. You (or Claude, working in your own visible browser) read the public ad libraries and log each ad in a CSV. The tool checks the log, counts it, and writes a Word report with a Markdown copy.

```bash
python3 -m competitor_ads check sample-data/competitor-ads-sample.csv
python3 -m competitor_ads report --observations sample-data/competitor-ads-sample.csv --brand "Fernhill Software" \
  --our-channels linkedin-ads,google-search-ads,meta-ads --our-offers "Demo or sales call,Case study" \
  --previous sample-data/competitor-ads-previous.csv --out output/competitor-ad-scan
```

The report shows, for each competitor: which channels they advertise on, the messages they push, what they offer and whether it sits behind a form, the ad formats they use on each channel, and ads or search terms aimed at a rival's customers (words such as "alternative" or "switch"). With a previous log it lists what is new. It ends with questions for your team: channels and offers competitors use that you do not, messages that several competitors share, and messages only one uses. Example: [Word report](docs/example-competitor-ad-scan.docx), [Markdown copy](docs/example-competitor-ad-scan.md).

**Where the ads come from.** The [LinkedIn Ad Library](https://www.linkedin.com/ad-library), the [Google Ads Transparency Center](https://adstransparency.google.com) and the [Meta Ad Library](https://www.facebook.com/ads/library) are public. With Claude Code, ask: "Scan what our competitors are advertising and build the report" ([skill](.claude/skills/competitor-ad-scan/SKILL.md)). It reads the libraries in your visible window, slowly, never clicks an ad, never fills a form, and stops at any login, CAPTCHA or warning. Library terms can limit automated use, and LinkedIn bans it, so read each library's terms and keep the volume low. You can also browse by hand and paste each ad into the log.

**How the log is kept honest.** A headline is 200 characters at most and a summary is 300, written in your own words, so full ad text is never copied. The check fails a wrong channel, a bad date or a missing link, and the report is not written until the log is clean. Offer types and the words that mark an ad aimed at a rival's customers come from editable files: [`rules/offer-types.csv`](rules/offer-types.csv) and [`rules/ad-scan-rules.json`](rules/ad-scan-rules.json).

**What it does not tell you.** Spend, impressions, clicks and results are not public, so the report counts ads and cannot say which ones work. The log is what was seen on the day. Ads that ended are gone from the libraries. Treat the questions at the end as prompts for a person to decide.

---

## What's Inside

Campaign planning (the theme, the campaign plan and the core brief) happens before this step, in [step 2, the B2B Campaign Assistant](https://github.com/rachelhong-marketing/b2b-campaign-assistant). Its [Campaign Planning Framework](https://github.com/rachelhong-marketing/b2b-campaign-assistant/blob/main/framework/campaign-planning-framework.md) covers input gathering, what makes a good B2B campaign angle, ABM considerations and the shared brainstorm.

### Paid Media Channels & Retargeting
| Doc | What it covers |
|---|---|
| [Channel & Content Guide](retargeting/channel-and-content-guide.md) | Channel selection by funnel stage, content format matching, targeting logic per platform |
| [Retargeting Strategy](retargeting/retargeting-strategy.md) | How to build audience pools across LinkedIn, Google, ZoomInfo Display, and Meta Ads — platform minimums, common mistakes |

### Tracking & Attribution
| Doc | What it covers |
|---|---|
| [UTM Naming Convention](tracking/utm-naming-convention.md) | Standard naming structure for paid campaigns, with full URL examples and Salesforce flow |
| [Google Ads → Salesforce](tracking/google-ads-to-salesforce.md) | GCLID capture, Offline Conversion Import, Smart Bidding setup — closing the loop from click to MQL |
| [Salesforce Campaign Hierarchy](tracking/salesforce-campaign-hierarchy.md) | Parent/child campaign structure, campaign fields, connecting campaigns to opportunities |
| [Salesforce Contact Roles & Attribution](tracking/salesforce-contact-roles-attribution.md) | Why Contact Roles are the missing link in B2B attribution, and how to get sales to fill them in |

### Testing
| Doc | What it covers |
|---|---|
| [Paid Media Test & Learn](testing/paid-media-test-and-learn.md) | A/B testing framework for B2B volumes — feasibility checks, hypothesis writing, calling winners, Learning Library |

### Templates
| File | What it covers |
|---|---|
| [UTM Tracker Template](templates/utm-tracker-template.csv) | Copy-paste template for tracking all paid links in one place (the launch checker reads this format) |
| [Campaign history sample](sample-data/campaign-history-sample.csv) | The format the budget forecast reads (made-up data) |
| [Forecast rules](rules/forecast-rules.json) | The assumptions the forecast uses, such as the share limit; change them to match your tests |
| [Allowed sources and mediums](rules/sources.csv) | The shared source list the launch checker enforces; add your own partners |
| [Competitor ad log sample](sample-data/competitor-ads-sample.csv) | The format the competitor ad scan reads (made-up data) |
| [Offer types](rules/offer-types.csv) and [ad scan rules](rules/ad-scan-rules.json) | What counts as a demo, a report or a case study, and the words that mark an ad aimed at a rival's customers |

---

## Who This Is For

B2B demand gen managers, marketing ops practitioners, and anyone who needs to show marketing's impact on pipeline — not just impressions and clicks.

---

## Context

B2B paid media has fundamentally different logic from B2C. You can't just apply the same playbook. The channels are different (LinkedIn, ZoomInfo, content syndication), the targeting is different (account-level, job title, intent), and the measurement is different (Salesforce pipeline, not last-click ROAS).

This repo captures the frameworks and processes I've used across B2B organizations to:
- Match the right paid channels to each stage of the funnel
- Build retargeting audiences that actually carry intent signals
- Set up UTM tracking that maps back to Salesforce campaigns
- Use Contact Roles and Campaign Influence to attribute pipeline to marketing

---

## Quick Reference: Channel × Funnel Stage

| Channel | Best for | Targeting strength |
|---|---|---|
| LinkedIn Ads | TOFU + MOFU | Job title, company, industry, company size — best for ABM |
| Google Ads | MOFU + BOFU | Search intent, In-Market Audience, Custom Intent |
| ZoomInfo Programmatic Display | MOFU | Account-level — target your exact account list |
| Meta Ads | MOFU retargeting | Large audience pool, low CPC — good LinkedIn complement |
| Content Syndication | TOFU | Rented audience via vendors (Selling Simplified, Intensify) |
| Industry Association / Webinar | TOFU → MOFU | Third-party trust — reaches audiences you can't target directly |

---

## The B2B Campaign Toolkit

Ten tools, one per step of a B2B campaign, from positioning to optimizing live spend. Each works on its own; together they cover the whole cycle. All sample data is made up.

| Step | Tool | What it does |
|---|---|---|
| 1. Position | [B2B Product Marketing Agent](https://github.com/rachelhong-marketing/b2b-product-marketing-agent) | Assist the product marketer: draft ideal customer profile hypotheses from deals, target accounts and sales notes, read competitors' public websites for competitive intelligence, and suggest positioning and messaging moves, plus persona guides, pitch deck outlines and messaging pillars backed by approved proof. The product marketer decides. |
| 2. Plan | [B2B Campaign Assistant](https://github.com/rachelhong-marketing/b2b-campaign-assistant) | Turn the positioning into a campaign angle, write the campaign plan and core brief, then draft execution briefs, keywords, landing page and ad copy, all checked before launch. |
| 3. Content | [B2B Content Strategy Assistant](https://github.com/rachelhong-marketing/b2b-content-strategy-assistant) | Pick content topics inside the campaign angle from audience questions, news, competitors and keyword data, outline and check each piece so search and AI answer tools can quote it, and log whether AI answers cite you. |
| 4. Audit | [B2B GEO Audit Kit](https://github.com/rachelhong-marketing/b2b-geo-audit-kit) | Check that your pages can be found and quoted by search and AI answer tools, and audit the content strategy for coverage gaps, stale and competing pages and funnel balance. |
| 5. Set up | **B2B Paid Media Planner** (this repo) | Forecast budget by channel from past results, plan channels and retargeting, then build and check tracking links before launch. |
| 6. Test | [B2B Campaign Test Planner](https://github.com/rachelhong-marketing/b2b-campaign-test-planner) | Plan tests in waves, let the ad platform call the winner, check MQLs, and size tests when volume is small. |
| 7. Reach | [B2B Account Outreach and Nurture Agent](https://github.com/rachelhong-marketing/b2b-outreach-nurture-agent) | After launch, route leads to nurture or the SDR, find the gaps in target-account contacts from ZoomInfo or Clay, match LinkedIn followers and post engagers to your target accounts, and draft sequences, nurture emails and soft first notes for a person to approve. |
| 8. Report | [B2B Campaign Reporting Agent](https://github.com/rachelhong-marketing/b2b-campaign-reporting-agent) | Consolidate ad platform and CRM data into one file, check every channel and funnel stage for gaps, and draft insights. |
| 9. Prove | [B2B Pipeline Attribution Tool](https://github.com/rachelhong-marketing/b2b-pipeline-attribution-tool) | Check the CRM data can be trusted, then show sourced and influenced pipeline. |
| 10. Optimize | [B2B Paid Media Optimizer](https://github.com/rachelhong-marketing/b2b-paid-media-optimizer) | Read ad results, find waste, wearing-out creatives and awareness problems, and recommend a capped budget move and the next tests. |

### Which tool is for your role

Teams are organized by function, and the steps cut across them. Start here:

| If you are a... | Start with |
|---|---|
| Product marketer | [1. Product Marketing Agent](https://github.com/rachelhong-marketing/b2b-product-marketing-agent) |
| Demand gen or campaign manager | [2. Campaign Assistant](https://github.com/rachelhong-marketing/b2b-campaign-assistant), [5. Paid Media Planner](https://github.com/rachelhong-marketing/b2b-paid-media-planner), [6. Campaign Test Planner](https://github.com/rachelhong-marketing/b2b-campaign-test-planner), [7. Account Outreach and Nurture Agent](https://github.com/rachelhong-marketing/b2b-outreach-nurture-agent), [10. Paid Media Optimizer](https://github.com/rachelhong-marketing/b2b-paid-media-optimizer) |
| Content marketer or SEO owner | [3. Content Strategy Assistant](https://github.com/rachelhong-marketing/b2b-content-strategy-assistant), [4. GEO Audit Kit](https://github.com/rachelhong-marketing/b2b-geo-audit-kit) |
| Paid media manager | [5. Paid Media Planner](https://github.com/rachelhong-marketing/b2b-paid-media-planner), [6. Campaign Test Planner](https://github.com/rachelhong-marketing/b2b-campaign-test-planner), [10. Paid Media Optimizer](https://github.com/rachelhong-marketing/b2b-paid-media-optimizer) |
| SDR or ABM team | [7. Account Outreach and Nurture Agent](https://github.com/rachelhong-marketing/b2b-outreach-nurture-agent) |
| Marketing operations or analytics | [6. Campaign Test Planner](https://github.com/rachelhong-marketing/b2b-campaign-test-planner), [8. Campaign Reporting Agent](https://github.com/rachelhong-marketing/b2b-campaign-reporting-agent), [9. Pipeline Attribution Tool](https://github.com/rachelhong-marketing/b2b-pipeline-attribution-tool) |

---

## Connect

[LinkedIn](https://www.linkedin.com/in/rachelhongatbaruch/)
