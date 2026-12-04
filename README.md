# Scam Graph Investigator — EnfoldAI Hackathon

Complete offline investigation suite covering **Synthetic World + Part A (Pivot Engine) + Part B (Campaign Unmasker & B-Cubed F1) + Part C (PDF/JSON Case File + Takedown Emails) + Part D (Business Kundli)**.

## Quick Start (One Command)
```bash
pip install -r requirements.txt
python3 run.py
```
For headless/CLI-only verification (without opening Streamlit):
```bash
python3 run.py --cli
```

## Synthetic World Design (`generate_world.py`)
- **321 indicators** across **3 hidden Indian scam campaigns**: Fake E-Challan (`camp_echallan`), Bank KYC Update (`camp_kyc`), and Prepaid Task/Job Scam (`camp_taskjob`).
- **3 realistic decoys**: Shared hosting IP (`192.0.2.10` with 60 benign sites), off-the-shelf phishing kit shared across two separate campaigns, and a shared CDN IP (`203.0.113.50` with 60 benign sites).
- **10 fictional businesses** in `data/world/registries.json` (including a same-name pair, a SEBI-registered impersonated firm, and a struck-off company).
- **Strict Investigator's Code compliance**: 100% offline, `.example` domains, RFC 5737 IPs, fake `+91-00000-xxxxx` numbers, fake `@exampleupi`/`@testbank` handles, and zero profiling of real people.

## Results (Part B Evaluation)
- **B-cubed Precision:** 1.0000
- **B-cubed Recall:** 1.0000
- **B-cubed F1:** 1.0000
- **Benign decoys pulled in:** 0
