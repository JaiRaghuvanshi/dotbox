import heapq
import json
import math
from pathlib import Path
import networkx as nx

WORLD_DIR = Path("data/world")

BASE_WEIGHTS = {
    "accepts_upi": 0.95,
    "uses_ssl_cert": 0.92,
    "shares_analytics": 0.92,
    "shares_whois_email": 0.90,
    "redirects_to": 0.88,
    "promotes_domain": 0.85,
    "lists_phone": 0.85,
    "resolves_to": 0.65,
    "uses_kit_hash": 0.45,
}


class ScamGraphEngine:
    def __init__(self, world_dir: Path = WORLD_DIR):
        self.world_dir = Path(world_dir)
        self.G = nx.Graph()
        self.value_to_id = {}
        self.events = []
        self._load_world()

    def _load_world(self):
        with open(self.world_dir / "indicators.json") as f:
            indicators = json.load(f)
        with open(self.world_dir / "edges.json") as f:
            edges = json.load(f)
        with open(self.world_dir / "events.json") as f:
            self.events = json.load(f)

        for ind in indicators:
            self.G.add_node(ind["id"], **ind)
            self.value_to_id[ind["value"].lower()] = ind["id"]

        for e in edges:
            self.G.add_edge(
                e["source"],
                e["target"],
                relation_type=e["relation_type"],
                evidence=e["evidence"],
                base_weight=BASE_WEIGHTS.get(e["relation_type"], 0.50),
            )

        for u, v, data in self.G.edges(data=True):
            w = data["base_weight"]
            if data["relation_type"] == "resolves_to":
                ip_node = u if self.G.nodes[u]["type"] == "ip" else v
                deg = self.G.degree[ip_node]
                if deg > 20:
                    w = w / (1.0 + math.log(deg))
            data["weight"] = round(w, 3)

    def resolve_seed(self, seed: str):
        if seed in self.G:
            return seed
        return self.value_to_id.get(seed.strip().lower())

    def pivot(self, seed: str, min_confidence: float = 0.40, max_hops: int = 4):
        seed_id = self.resolve_seed(seed)
        if not seed_id:
            return {"error": f"Seed '{seed}' not found in world."}

        best_conf = {seed_id: 1.0}
        parent = {seed_id: None}
        pq = [(-1.0, 0, seed_id)]

        while pq:
            neg_conf, hops, u = heapq.heappop(pq)
            conf = -neg_conf
            if conf < best_conf.get(u, 0.0) or hops >= max_hops:
                continue

            for v in self.G.neighbors(u):
                edge = self.G[u][v]
                if edge["weight"] < min_confidence:
                    continue
                new_conf = round(conf * edge["weight"], 3)
                if new_conf >= min_confidence and new_conf > best_conf.get(v, 0.0):
                    best_conf[v] = new_conf
                    parent[v] = (u, edge["relation_type"], edge["evidence"], edge["weight"])
                    heapq.heappush(pq, (-new_conf, hops + 1, v))

        results = []
        for node_id, conf in sorted(best_conf.items(), key=lambda x: -x[1]):
            if node_id == seed_id:
                continue
            path_reasons = []
            curr = node_id
            while parent[curr] is not None:
                prev_node, rel, ev, ew = parent[curr]
                prev_val = self.G.nodes[prev_node]["value"]
                curr_val = self.G.nodes[curr]["value"]
                path_reasons.append(f"{prev_val} --[{rel}, w={ew}]--> {curr_val} ({ev})")
                curr = prev_node
            path_reasons.reverse()

            node_data = self.G.nodes[node_id]
            results.append({
                "id": node_id,
                "type": node_data["type"],
                "value": node_data["value"],
                "confidence": conf,
                "hops": len(path_reasons),
                "reason": " | ".join(path_reasons),
            })

        return {
            "seed": self.G.nodes[seed_id],
            "connected_count": len(results),
            "connected_indicators": results,
        }

    def unmask_campaigns(self, edge_threshold: float = 0.55, min_cluster_size: int = 5):
        strong_edges = [
            (u, v) for u, v, d in self.G.edges(data=True)
            if d["weight"] >= edge_threshold
        ]
        subG = self.G.edge_subgraph(strong_edges).copy()

        campaigns = []
        predicted_map = {}
        components = sorted(nx.connected_components(subG), key=len, reverse=True)
        camp_idx = 1

        for comp in components:
            if len(comp) < min_cluster_size:
                continue
            cid = f"predicted_campaign_{camp_idx}"
            camp_idx += 1

            nodes = [self.G.nodes[n] for n in comp]
            for n in comp:
                predicted_map[n] = cid

            all_text = " ".join(n["value"].lower() for n in nodes)
            if "challan" in all_text or "parivahan" in all_text:
                scam_type = "Fake E-Challan Payment Scam"
            elif "kyc" in all_text or "bank" in all_text:
                scam_type = "Bank KYC Update Phishing"
            elif "task" in all_text or "review" in all_text:
                scam_type = "Prepaid Task / Job Scam"
            else:
                scam_type = "Unclassified Scam Operation"

            type_counts = {}
            for n in nodes:
                type_counts[n["type"]] = type_counts.get(n["type"], 0) + 1

            first_seen = min(n["first_seen"] for n in nodes)
            last_seen = max(n["last_seen"] for n in nodes)

            fingerprints = sorted(
                [
                    {"id": n["id"], "type": n["type"], "value": n["value"], "links": subG.degree[n["id"]]}
                    for n in nodes if n["type"] in {"upi", "ssl_cert", "analytics_id", "whois_email", "ip"}
                ],
                key=lambda x: -x["links"],
            )[:5]

            campaigns.append({
                "campaign_id": cid,
                "scam_type": scam_type,
                "indicator_count": len(nodes),
                "active_window": f"{first_seen} to {last_seen}",
                "breakdown": type_counts,
                "top_fingerprints": fingerprints,
                "indicator_ids": sorted(list(comp)),
            })

        return campaigns, predicted_map
