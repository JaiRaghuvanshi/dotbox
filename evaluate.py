import json
from pathlib import Path
from engine import ScamGraphEngine

ANSWER_KEY_PATH = Path("data/answer_key.json")


def bcubed_scores(truth: dict, pred: dict):
    scam_nodes = [n for n, c in truth.items() if c not in ("benign", "shared_noise")]
    true_clusters = {}
    for n in scam_nodes:
        true_clusters.setdefault(truth[n], set()).add(n)

    pred_clusters = {}
    for n, c in pred.items():
        pred_clusters.setdefault(c, set()).add(n)

    precisions, recalls = [], []
    for n in scam_nodes:
        t_set = true_clusters[truth[n]]
        if n not in pred:
            precisions.append(0.0)
            recalls.append(0.0)
            continue
        p_set = pred_clusters[pred[n]]
        overlap = len(t_set & p_set)
        precisions.append(overlap / len(p_set))
        recalls.append(overlap / len(t_set))

    avg_p = sum(precisions) / len(precisions) if precisions else 0.0
    avg_r = sum(recalls) / len(recalls) if recalls else 0.0
    f1 = (2 * avg_p * avg_r / (avg_p + avg_r)) if (avg_p + avg_r) > 0 else 0.0
    return avg_p, avg_r, f1


def main():
    engine = ScamGraphEngine()
    campaigns, predicted_map = engine.unmask_campaigns()

    with open(ANSWER_KEY_PATH) as f:
        answer_key = json.load(f)

    precision, recall, f1 = bcubed_scores(answer_key, predicted_map)
    leaked_benign = [n for n in predicted_map if answer_key.get(n) == "benign"]

    print("=== PART B: UNMASKED CAMPAIGNS ===")
    for c in campaigns:
        print(f"- {c['campaign_id']} ({c['scam_type']}): {c['indicator_count']} indicators | {c['active_window']}")
        print(f"  Breakdown: {c['breakdown']}")

    print("\n=== B-CUBED EVALUATION (vs answer_key.json) ===")
    print(f"B-cubed Precision      : {precision:.4f}")
    print(f"B-cubed Recall         : {recall:.4f}")
    print(f"B-cubed F1             : {f1:.4f}")
    print(f"Benign decoys pulled in: {len(leaked_benign)}")


if __name__ == "__main__":
    main()
