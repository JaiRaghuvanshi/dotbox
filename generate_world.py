import json
import random
from datetime import datetime, timedelta
from pathlib import Path

RNG = random.Random(42)
BASE_DATE = datetime(2026, 11, 1)

WORLD_DIR = Path("data/world")
ANSWER_KEY_PATH = Path("data/answer_key.json")


def rand_date(start_offset=0, end_offset=28):
    dt = BASE_DATE + timedelta(days=RNG.randint(start_offset, end_offset))
    return dt.strftime("%Y-%m-%d")


class WorldBuilder:
    def __init__(self):
        self.indicators = {}
        self.edges = []
        self.events = []
        self.answer_key = {}

    def add_indicator(self, ind_id, ind_type, value, campaign_id, first_seen=None, last_seen=None):
        if ind_id not in self.indicators:
            fs = first_seen or rand_date(0, 12)
            ls = last_seen or rand_date(13, 28)
            self.indicators[ind_id] = {
                "id": ind_id,
                "type": ind_type,
                "value": value,
                "first_seen": fs,
                "last_seen": ls,
            }
            self.answer_key[ind_id] = campaign_id
        return ind_id

    def add_edge(self, source, target, relation_type, evidence):
        self.edges.append({
            "source": source,
            "target": target,
            "relation_type": relation_type,
            "evidence": evidence,
        })

    def add_event(self, date, indicator_id, event_type, summary):
        self.events.append({
            "date": date,
            "indicator_id": indicator_id,
            "event_type": event_type,
            "summary": summary,
        })


def build_echallan_campaign(wb: WorldBuilder):
    cid = "camp_echallan"
    ip1 = wb.add_indicator("ip_echallan_1", "ip", "192.0.2.11", cid, "2026-11-01", "2026-11-28")
    ip2 = wb.add_indicator("ip_echallan_2", "ip", "192.0.2.12", cid, "2026-11-05", "2026-11-28")
    cert = wb.add_indicator("cert_echallan_1", "ssl_cert", "sha256:9f86d081884c7d659a2feaa0c55ad015_echallan", cid, "2026-11-01", "2026-11-28")

    upis = [wb.add_indicator(f"upi_echallan_{i}", "upi", f"parivahan.desk0{i}@exampleupi", cid) for i in range(1, 4)]
    senders = [wb.add_indicator(f"sms_echallan_{i}", "sms_sender", f"VM-ECHLN{i}", cid) for i in range(1, 7)]
    phones = [wb.add_indicator(f"phone_echallan_{i}", "phone", f"+91-00000-10{i:03d}", cid) for i in range(1, 13)]

    domains = []
    for i in range(1, 31):
        d = wb.add_indicator(f"dom_echallan_{i}", "domain", f"parivahan-challan-pay{i:02d}.example", cid)
        domains.append(d)
        target_ip = ip1 if i <= 15 else ip2
        wb.add_edge(d, target_ip, "resolves_to", f"DNS A record resolves to {wb.indicators[target_ip]['value']}")
        wb.add_edge(d, cert, "uses_ssl_cert", "TLS handshake serves identical custom self-signed certificate")
        upi = upis[i % len(upis)]
        wb.add_edge(d, upi, "accepts_upi", f"Checkout page payment intent points to {wb.indicators[upi]['value']}")
        if i <= 18:
            sender = senders[i % len(senders)]
            wb.add_edge(sender, d, "promotes_domain", f"SMS lure from {wb.indicators[sender]['value']} contains link to domain")
        if i <= 12:
            wb.add_edge(d, phones[i - 1], "lists_phone", "Footer displays fake helpline number")

    wb.add_event("2026-11-01", domains[0], "domain_registered", "First fake e-challan payment portal observed live")
    wb.add_event("2026-11-04", senders[0], "sms_blast", "Bulk fake traffic challan SMS wave detected")
    wb.add_event("2026-11-12", upis[1], "upi_rotation", "Checkout forms rotated to secondary UPI handle")
    return domains


def build_kyc_campaign(wb: WorldBuilder):
    cid = "camp_kyc"
    ip1 = wb.add_indicator("ip_kyc_1", "ip", "198.51.100.21", cid, "2026-11-02", "2026-11-27")
    ip2 = wb.add_indicator("ip_kyc_2", "ip", "198.51.100.22", cid, "2026-11-08", "2026-11-27")
    ga_id = wb.add_indicator("ga_kyc_1", "analytics_id", "UA-0000102-1", cid, "2026-11-02", "2026-11-27")
    kit = wb.add_indicator("kit_kyc_dedicated", "kit_hash", "kit_sha256_kyc_portal_v2", cid)

    upis = [wb.add_indicator(f"upi_kyc_{i}", "upi", f"kyc.verify0{i}@testbank", cid) for i in range(1, 5)]
    phones = [wb.add_indicator(f"phone_kyc_{i}", "phone", f"+91-00000-20{i:03d}", cid) for i in range(1, 13)]

    domains = []
    for i in range(1, 31):
        d = wb.add_indicator(f"dom_kyc_{i}", "domain", f"bank-kyc-update-{i:02d}.example", cid)
        domains.append(d)
        target_ip = ip1 if i <= 15 else ip2
        wb.add_edge(d, target_ip, "resolves_to", f"DNS A record resolves to {wb.indicators[target_ip]['value']}")
        wb.add_edge(d, ga_id, "shares_analytics", "Page HTML embeds identical Google Analytics tracking tag")
        if i <= 20:
            wb.add_edge(d, kit, "uses_kit_hash", "Static JS/CSS bundle matches KYC phishing kit hash")
        if 1 < i <= 10:
            wb.add_edge(domains[i - 2], d, "redirects_to", "HTTP 302 redirect observed during page scrape")
        upi = upis[i % len(upis)]
        wb.add_edge(d, upi, "accepts_upi", f"Verification fee step requests transfer to {wb.indicators[upi]['value']}")
        if i <= 12:
            wb.add_edge(d, phones[i - 1], "lists_phone", "SMS/page instructs victim to call fake KYC desk")

    wb.add_event("2026-11-02", domains[0], "domain_registered", "Initial bank KYC lookalike domain registered")
    wb.add_event("2026-11-09", ga_id, "fingerprint_reused", "Same analytics ID detected across 15+ new KYC domains")
    return domains


def build_taskjob_campaign(wb: WorldBuilder):
    cid = "camp_taskjob"
    ip1 = wb.add_indicator("ip_task_1", "ip", "203.0.113.31", cid, "2026-11-03", "2026-11-28")
    ip2 = wb.add_indicator("ip_task_2", "ip", "203.0.113.32", cid, "2026-11-10", "2026-11-28")
    whois_email = wb.add_indicator("email_task_1", "whois_email", "ops-admin@task-registrar.example", cid)

    telegrams = [wb.add_indicator(f"tg_task_{i}", "telegram", f"@hr_prepaid_task_{i:02d}", cid) for i in range(1, 11)]
    upis = [wb.add_indicator(f"upi_task_{i}", "upi", f"merchant.task0{i}@exampleupi", cid) for i in range(1, 5)]
    phones = [wb.add_indicator(f"phone_task_{i}", "phone", f"+91-00000-30{i:03d}", cid) for i in range(1, 13)]

    domains = []
    for i in range(1, 31):
        d = wb.add_indicator(f"dom_task_{i}", "domain", f"daily-review-tasks-{i:02d}.example", cid)
        domains.append(d)
        target_ip = ip1 if i <= 15 else ip2
        wb.add_edge(d, target_ip, "resolves_to", f"DNS A record resolves to {wb.indicators[target_ip]['value']}")
        wb.add_edge(d, whois_email, "shares_whois_email", "WHOIS registrant contact matches ops-admin@task-registrar.example")
        tg = telegrams[i % len(telegrams)]
        wb.add_edge(tg, d, "promotes_domain", f"Telegram recruiter {wb.indicators[tg]['value']} sends onboarding link")
        upi = upis[i % len(upis)]
        wb.add_edge(d, upi, "accepts_upi", f"Prepaid task deposit screen displays {wb.indicators[upi]['value']}")
        if i <= 12:
            wb.add_edge(d, phones[i - 1], "lists_phone", "WhatsApp/SMS onboarding contact listed on portal")

    wb.add_event("2026-11-03", telegrams[0], "recruiter_active", "Prepaid review-task job lures begin circulating")
    wb.add_event("2026-11-15", upis[2], "upi_rotation", "Deposit portal switched to fresh merchant UPI handle")
    return domains


def inject_decoys(wb: WorldBuilder, echallan_doms, kyc_doms, task_doms):
    # Decoy 1: Shared Hosting IP
    shared_ip = wb.add_indicator("ip_decoy_shared_host", "ip", "192.0.2.10", "benign", "2026-01-01", "2026-11-28")
    for d in echallan_doms[:5]:
        wb.add_edge(d, shared_ip, "resolves_to", "Domain also hosted on cheap shared hosting IP 192.0.2.10")
    for i in range(1, 61):
        b_dom = wb.add_indicator(f"dom_benign_host_{i}", "domain", f"local-shop-{i:02d}.example", "benign")
        wb.add_edge(b_dom, shared_ip, "resolves_to", "Legitimate small business hosted on shared IP 192.0.2.10")
        if i <= 20:
            b_phone = wb.add_indicator(f"phone_benign_{i}", "phone", f"+91-00000-90{i:03d}", "benign")
            wb.add_edge(b_dom, b_phone, "lists_phone", "Business contact number on legitimate site")

    # Decoy 2: Off-the-shelf phishing kit shared across two DIFFERENT campaigns
    shared_kit = wb.add_indicator("kit_decoy_generic", "kit_hash", "kit_sha256_generic_otp_form_v1", "shared_noise")
    for d in kyc_doms[20:24]:
        wb.add_edge(d, shared_kit, "uses_kit_hash", "Uses widely sold generic OTP login template")
    for d in task_doms[20:24]:
        wb.add_edge(d, shared_kit, "uses_kit_hash", "Uses widely sold generic OTP login template")

    # Decoy 3: Shared CDN IP
    cdn_ip = wb.add_indicator("ip_decoy_cdn", "ip", "203.0.113.50", "benign", "2026-01-01", "2026-11-28")
    for d in task_doms[:10] + echallan_doms[5:10]:
        wb.add_edge(d, cdn_ip, "resolves_to", "Traffic proxied behind shared CDN IP 203.0.113.50")
    for i in range(1, 61):
        c_dom = wb.add_indicator(f"dom_benign_cdn_{i}", "domain", f"startup-blog-{i:02d}.example", "benign")
        wb.add_edge(c_dom, cdn_ip, "resolves_to", "Legitimate site proxied behind shared CDN IP 203.0.113.50")
        if i <= 15:
            c_cert = wb.add_indicator(f"cert_benign_{i}", "ssl_cert", f"sha256:benign_cert_{i:02d}", "benign")
            wb.add_edge(c_dom, c_cert, "uses_ssl_cert", "Standard domain-validated TLS certificate")


def build_businesses():
    """Part D: 11 fictional businesses including same-name pair, impersonated firm, closed company, and fake one."""
    return [
        {
            "id": "biz_01",
            "name": "Vanguard Wealth Advisors Pvt Ltd",
            "status": "Active",
            "cin": "U67190MH2018PTC000101",
            "gstin": "27TESTA0001A1Z5",
            "sebi_reg": "INA000000101",
            "official_domain": "vanguard-wealth.example",
            "official_phone": "+91-00000-50001",
            "official_upi": "vanguard.fees@testbank",
            "city": "Mumbai",
            "notes": "Real regulated investment advisor (frequently impersonated by fake tips groups)."
        },
        {
            "id": "biz_02",
            "name": "Apex Finserv Pvt Ltd",
            "status": "Active",
            "cin": "U65990MH2019PTC000202",
            "gstin": "27TESTB0002B1Z4",
            "sebi_reg": None,
            "official_domain": "apex-finserv-mumbai.example",
            "official_phone": "+91-00000-50002",
            "official_upi": "apex.mumbai@testbank",
            "city": "Mumbai",
            "notes": "Same-name pair (Entity A - Mumbai NBFC)."
        },
        {
            "id": "biz_03",
            "name": "Apex Finserv LLP",
            "status": "Active",
            "cin": "AAZ-0003",
            "gstin": "27TESTC0003C1Z3",
            "sebi_reg": None,
            "official_domain": "apex-finserv-pune.example",
            "official_phone": "+91-00000-50003",
            "official_upi": "apex.pune@testbank",
            "city": "Pune",
            "notes": "Same-name pair (Entity B - Pune accounting firm)."
        },
        {
            "id": "biz_04",
            "name": "Deccan Credit Services Pvt Ltd",
            "status": "Struck Off",
            "cin": "U65100TG2014PTC000404",
            "gstin": "36TESTD0004D1Z2",
            "sebi_reg": None,
            "official_domain": "deccan-credit.example",
            "official_phone": "+91-00000-50004",
            "official_upi": None,
            "city": "Hyderabad",
            "notes": "Closed/struck-off company in MCA records."
        },
        {
            "id": "biz_05",
            "name": "Indus Logistics Express Pvt Ltd",
            "status": "Active",
            "cin": "U63010DL2020PTC000505",
            "gstin": "07TESTE0005E1Z1",
            "sebi_reg": None,
            "official_domain": "indus-logistics.example",
            "official_phone": "+91-00000-50005",
            "official_upi": "indus.parcel@testbank",
            "city": "New Delhi",
            "notes": "Legitimate courier company."
        },
        {
            "id": "biz_06",
            "name": "Noida MedTech Labs Pvt Ltd",
            "status": "Active",
            "cin": "U73100UP2021PTC000606",
            "gstin": "09TESTF0006F1Z9",
            "sebi_reg": None,
            "official_domain": "noida-medtech.example",
            "official_phone": "+91-00000-50006",
            "official_upi": "medtech.labs@testbank",
            "city": "Noida",
            "notes": "Legitimate healthcare diagnostics firm."
        },
        {
            "id": "biz_07",
            "name": "Kaveri Solar Systems Pvt Ltd",
            "status": "Active",
            "cin": "U40106KA2017PTC000707",
            "gstin": "29TESTG0007G1Z8",
            "sebi_reg": None,
            "official_domain": "kaveri-solar.example",
            "official_phone": "+91-00000-50007",
            "official_upi": "kaveri.solar@testbank",
            "city": "Bengaluru",
            "notes": "Legitimate renewable energy vendor."
        },
        {
            "id": "biz_08",
            "name": "Bharat Retail Mart LLP",
            "status": "Active",
            "cin": "ABB-0008",
            "gstin": "07TESTH0008H1Z7",
            "sebi_reg": None,
            "official_domain": "bharat-retail.example",
            "official_phone": "+91-00000-50008",
            "official_upi": "bharat.mart@testbank",
            "city": "Gurugram",
            "notes": "Legitimate retail chain."
        },
        {
            "id": "biz_09",
            "name": "Sahyadri Agri Exports Pvt Ltd",
            "status": "Active",
            "cin": "U01100MH2016PTC000909",
            "gstin": "27TESTI0009I1Z6",
            "sebi_reg": None,
            "official_domain": "sahyadri-agri.example",
            "official_phone": "+91-00000-50009",
            "official_upi": "sahyadri.agri@testbank",
            "city": "Nashik",
            "notes": "Legitimate agricultural exporter."
        },
        {
            "id": "biz_10",
            "name": "Zenith Equity Research Pvt Ltd",
            "status": "Active",
            "cin": "U67120GJ2022PTC001010",
            "gstin": "24TESTJ0010J1Z5",
            "sebi_reg": "INH000001010",
            "official_domain": "zenith-equity.example",
            "official_phone": "+91-00000-50010",
            "official_upi": "zenith.research@testbank",
            "city": "Ahmedabad",
            "notes": "SEBI-registered research analyst firm."
        }
    ]


def main():
    WORLD_DIR.mkdir(parents=True, exist_ok=True)
    wb = WorldBuilder()

    echallan_doms = build_echallan_campaign(wb)
    kyc_doms = build_kyc_campaign(wb)
    task_doms = build_taskjob_campaign(wb)
    inject_decoys(wb, echallan_doms, kyc_doms, task_doms)

    with open(WORLD_DIR / "indicators.json", "w") as f:
        json.dump(list(wb.indicators.values()), f, indent=2)
    with open(WORLD_DIR / "edges.json", "w") as f:
        json.dump(wb.edges, f, indent=2)
    with open(WORLD_DIR / "events.json", "w") as f:
        json.dump(sorted(wb.events, key=lambda x: x["date"]), f, indent=2)
    with open(WORLD_DIR / "registries.json", "w") as f:
        json.dump(build_businesses(), f, indent=2)
    with open(ANSWER_KEY_PATH, "w") as f:
        json.dump(wb.answer_key, f, indent=2)

    counts = {}
    for cid in wb.answer_key.values():
        counts[cid] = counts.get(cid, 0) + 1

    print(f"World generated: {len(wb.indicators)} indicators, {len(wb.edges)} edges, 10 registry businesses.")
    print(f"Answer key breakdown: {counts}")


if __name__ == "__main__":
    main()
