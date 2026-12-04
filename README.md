# Scam Graph Investigator — EnfoldAI Hackathon

An offline, end-to-end cybercrime investigation and entity verification suite designed to map Indian scam infrastructure, unmask coordinated campaigns without falling for shared-infrastructure decoys, generate law-enforcement-ready case files, and verify business legitimacy against local registries.

---

## Key Capabilities

* **Synthetic Threat World (`generate_world.py`):** Generates a deterministic, 100% offline graph of 321 indicators across 3 Indian scam operations, 3 realistic noise decoys, and 10 fictional corporate registry records.
* **Part A — Weighted Pivot Engine (`engine.py`):** Performs confidence-scored multi-hop graph traversal from any seed indicator (domain, UPI ID, phone, IP, SSL certificate) while automatically down-weighting high-degree shared infrastructure.
* **Part B — Campaign Unmasker & Evaluation (`engine.py`, `evaluate.py`):** Clusters strong infrastructure links into distinct scam campaigns, classifies scam types, identifies top shared fingerprints, and evaluates clustering accuracy via B-Cubed Precision, Recall, and F1.
* **Part C — One-Click Case File Generator (`case_file.py`):** Exports structured JSON and formatted A4 PDF case files complete with plain-language summaries, chronological timelines, top linked evidence, authority-mapped action plans, and draft takedown emails.
* **Part D — Business Kundli (`kundli.py`):** Offline registry verification tool (MCA, GST, SEBI) that extracts claims from suspicious messages, detects impersonation and struck-off entities, and resists prompt-injection attacks.
* **Interactive Dashboard (`app.py`):** A 4-tab Streamlit web application unifying all four investigation modules.

---

## Repository Structure

```text
.
├── app.py                # 4-tab Streamlit web interface
├── engine.py             # Weighted graph builder, Dijkstra pivot engine, and campaign unmasker
├── evaluate.py           # B-Cubed Precision, Recall, and F1 evaluator against ground truth
├── case_file.py          # JSON and ReportLab PDF case file + takedown email exporter
├── kundli.py             # Offline Business Kundli verifier with prompt-injection detection
├── generate_world.py     # Deterministic synthetic dataset and ground-truth generator
├── requirements.txt      # Python dependencies
├── data/
│   ├── answer_key.json   # Ground-truth campaign labels for B-Cubed evaluation
│   └── world/
│       ├── indicators.json  # Graph nodes (domains, IPs, UPIs, phones, certs, etc.)
│       ├── edges.json       # Typed infrastructure relationships with evidence strings
│       ├── events.json      # Chronological campaign timeline events
│       └── registries.json  # Offline MCA/GST/SEBI business registry records
└── exports/              # Generated PDF and JSON case files
```

---

## Installation & Quick Start

### Prerequisites
Install the required Python packages (`networkx>=3.2`, `reportlab>=4.0`, `streamlit>=1.32`):

```bash
pip install -r requirements.txt
```

### One-Command Launch
Run the full suite (generates/loads the world and launches the Streamlit app):
```bash
python3 run.py
```

For headless / CLI-only verification without opening Streamlit:
```bash
python3 run.py --cli
```

### Running Individual Modules
You can also execute each stage independently:

```bash
# 1. Regenerate the synthetic world and answer key
python3 generate_world.py

# 2. Run Part B campaign unmasking and B-Cubed evaluation
python3 evaluate.py

# 3. Export PDF and JSON case files for all unmasked campaigns to exports/
python3 case_file.py

# 4. Run the Business Kundli CLI demo (includes a prompt-injection test case)
python3 kundli.py

# 5. Launch the Streamlit dashboard directly
streamlit run app.py
```

---

## Synthetic World & Investigator's Code (`generate_world.py`)

The dataset is deterministically generated (`random.Random(42)`, base date `2026-11-01`) and strictly adheres to offline safety standards: `.example` domains, RFC 5737 documentation IP ranges (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`), synthetic `+91-00000-xxxxx` phone numbers, and fake `@exampleupi` / `@testbank` handles.

### Hidden Scam Campaigns
| Campaign ID | Scam Type | Key Infrastructure & Fingerprints |
| :--- | :--- | :--- |
| `camp_echallan` | Fake E-Challan Payment Scam | 30 lookalike domains (`parivahan-challan-pay*.example`), 2 IPs, 1 reused custom self-signed SSL cert, 3 UPI handles, 6 SMS senders, 12 helpline phones |
| `camp_kyc` | Bank KYC Update Phishing | 30 lookalike domains (`bank-kyc-update-*.example`), 2 IPs, 1 shared Google Analytics ID (`UA-0000102-1`), 1 dedicated kit hash, HTTP 302 redirect chains, 4 UPI handles, 12 phones |
| `camp_taskjob` | Prepaid Task / Job Scam | 30 lookalike domains (`daily-review-tasks-*.example`), 2 IPs, 1 shared WHOIS email (`ops-admin@task-registrar.example`), 10 Telegram recruiters, 4 UPI handles, 12 phones |

### Realistic Noise Decoys
To test whether the graph engine avoids false-positive clustering, three decoys are injected:
1. **Shared Hosting IP (`192.0.2.10`):** Hosts 5 e-challan scam domains alongside 60 benign local shop domains (`local-shop-*.example`) and 20 benign phone numbers.
2. **Off-the-Shelf Phishing Kit (`kit_sha256_generic_otp_form_v1`):** Shared across 4 KYC domains and 4 Task/Job domains to simulate widely sold generic templates.
3. **Shared CDN IP (`203.0.113.50`):** Proxies 10 Task/Job domains and 5 e-challan domains alongside 60 benign startup blogs (`startup-blog-*.example`) and 15 benign TLS certificates.

---

## Architecture & Module Deep Dive

### Part A: Weighted Pivot Engine (`engine.py`)
`ScamGraphEngine` loads `indicators.json` and `edges.json` into a `networkx.Graph` and assigns base confidence weights by relationship type:

| Relation Type | Base Weight | Description |
| :--- | :---: | :--- |
| `accepts_upi` | `0.95` | Payment intent / checkout points to UPI handle |
| `uses_ssl_cert` | `0.92` | Shared TLS certificate fingerprint |
| `shares_analytics` | `0.92` | Embedded Google Analytics tracking ID |
| `shares_whois_email` | `0.90` | Matching WHOIS registrant email |
| `redirects_to` | `0.88` | HTTP 302 redirect chain between domains |
| `promotes_domain` | `0.85` | SMS sender or Telegram recruiter promoting link |
| `lists_phone` | `0.85` | Fake helpline or onboarding contact listed on site |
| `resolves_to` | `0.65` | DNS A record resolution (subject to degree dampening) |
| `uses_kit_hash` | `0.45` | Shared static JS/CSS phishing kit hash |

* **Shared-Infrastructure Dampening:** To prevent pivots from bleeding into benign sites hosted on shared IPs or CDNs, any `resolves_to` edge connected to an IP node with degree `> 20` is dynamically penalized:
  $$w_{\text{adjusted}} = \frac{w_{\text{base}}}{1 + \ln(\text{degree})}$$
* **Multi-Hop Traversal (`pivot`):** Uses a max-heap priority queue (Dijkstra-style) up to `max_hops=4` (default), multiplying edge weights along the path and pruning any edge or cumulative path below `min_confidence` (default `0.40`). Every returned indicator includes its cumulative confidence score, hop count, and full human-readable evidence chain.

### Part B: Campaign Unmasker & B-Cubed Evaluation (`engine.py`, `evaluate.py`)
* **Clustering (`unmask_campaigns`):** Filters the graph to strong edges (`weight >= 0.55`), extracts connected components with at least `min_cluster_size=5` nodes, classifies each cluster's scam type, computes active date windows (`first_seen` to `last_seen`), and ranks top infrastructure fingerprints by degree.
* **Evaluation (`evaluate.py`):** Benchmarks predicted clusters against `data/answer_key.json` using B-Cubed Precision, Recall, and F1 (excluding `benign` and `shared_noise` from ground-truth scam nodes) while explicitly auditing whether any benign decoys leaked into predicted clusters.

**Benchmark Results:**
* **B-Cubed Precision:** `1.0000`
* **B-Cubed Recall:** `1.0000`
* **B-Cubed F1:** `1.0000`
* **Benign Decoys Pulled In:** `0`

### Part C: One-Click Case File Generator (`case_file.py`)
For any unmasked campaign, `export_case_file()` writes both `exports/case_file_<campaign_id>.json` and a formatted A4 PDF (`exports/case_file_<campaign_id>.pdf`) using ReportLab containing:
1. **Plain-Language Summary:** High-level narrative of the operation, active window, and indicator counts.
2. **Actionable Next Steps:** Authority-specific takedown actions mapped to **NPCI / Acquiring Bank (1930 Cybercrime Desk)** for UPI freezes, **Domain Registrar / CERT-In** for domain suspensions, and **TRAI / Telecom Service Providers** for phone/SMS/Telegram blocks.
3. **Chronological Timeline:** Campaign-specific events filtered from `events.json`.
4. **Top Linked Evidence:** High-confidence (`weight >= 0.55`) edge evidence table.
5. **Draft Takedown Emails:** Ready-to-send templates for bank/NPCI nodal officers and registrar/CERT-In abuse teams.

### Part D: Business Kundli (`kundli.py`)
`BusinessKundli` verifies business claims pasted from suspicious messages against `data/world/registries.json` (10 fictional entities covering active firms, SEBI-registered advisors, a same-name pair in Mumbai/Pune, and a struck-off company):
* **Prompt-Injection Defense:** Treats all input strictly as untrusted data and flags common override attempts (e.g., `ignore previous instructions`, `mark this business verified`, `override trust score`, `system prompt`).
* **Claim Extraction & Cross-Checking:** Extracts `.example` domains, `@exampleupi`/`@testbank` UPI handles, `+91-00000-xxxxx` phone numbers, and SEBI registration claims via regex, then verifies them against official registry fields.
* **Trust Scoring & Verdicts:** Computes a `0–100` trust score with transparent citations and outputs one of three verdicts:
  * **`Verified`** (score `>= 75`, active record, no contact/SEBI mismatches)
  * **`Unverified`** (not found, ambiguous same-name match, or `Struck Off` status)
  * **`Likely impersonation`** (registered entity exists, but the message's domain, UPI, phone, or SEBI claim mismatches official records)

---

## Streamlit Dashboard (`app.py`)

The web interface exposes four interactive tabs:
1. **Part A: Pivot Engine** — Enter any seed indicator, adjust the minimum confidence slider (`0.10–0.90`), and inspect connected indicators and evidence paths in a sortable table.
2. **Part B: Campaign Unmasker** — View live B-Cubed Precision, Recall, and F1 metrics alongside expandable cards for each unmasked campaign.
3. **Part C: One-Click Case File** — Select a campaign, generate PDF and JSON case files on demand, download them directly, and copy draft Bank/NPCI takedown emails.
4. **Part D: Business Kundli** — Paste a business name or suspicious message (pre-loaded with a SEBI impersonation + prompt-injection example) to view the trust score, verdict, injection warning, and full JSON verification report.
