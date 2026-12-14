# build_hidden_leaderboard.py — score hidden-test submissions -> hidden_leaderboard.json
#
# Run this LOCALLY only. Commit just the resulting hidden_leaderboard.json to the
# public repo — never ground_truth/hidden_test_labels.csv or the hidden_submissions/ CSVs.
#
# Layout expected next to this script:
#   hidden_submissions/            one CSV per team, plus baseline.csv  (cols: clip_id, predicted_emotion)
#       group_01.csv, group_02.csv, ..., baseline.csv
#   ground_truth/hidden_test_labels.csv   (cols: clip_id, emotion)
#
# Usage:  python build_hidden_leaderboard.py

import json, re
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from sklearn.metrics import f1_score

SUBMISSIONS_DIR = Path("hidden_submissions")
GROUND_TRUTH    = Path("ground_truth/hidden_test_labels.csv")
JSON_OUT        = Path("hidden_leaderboard.json")
EMOTIONS = ["anger", "disgust", "fear", "happy", "neutral", "sad"]
IDX = {e: i for i, e in enumerate(EMOTIONS)}


def team_label(stem):
    if stem.lower() == "baseline":
        return "baseline"
    m = re.fullmatch(r"group[_-]?0*(\d+)", stem.strip().lower())
    return f"Group {int(m.group(1))}" if m else stem.replace("_", " ")


def wf1(gt, df):
    true, pred = [], []
    for cid, emo in zip(df["clip_id"], df["predicted_emotion"]):
        if cid in gt:
            true.append(IDX[gt[cid]])
            pred.append(IDX.get(str(emo).strip().lower(), -1))
    if not true:
        raise ValueError("no overlapping clip_ids with the ground truth")
    return f1_score(true, pred, average="weighted")


def main():
    g = pd.read_csv(GROUND_TRUTH)
    gt = dict(zip(g["clip_id"], g["emotion"].str.strip().str.lower()))

    rows = []
    for csv in sorted(SUBMISSIONS_DIR.glob("*.csv")):
        df = pd.read_csv(csv)
        if not {"clip_id", "predicted_emotion"}.issubset(df.columns):
            print(f"  skip {csv.name}: missing columns")
            continue
        f1 = wf1(gt, df)
        rows.append({"team_name": team_label(csv.stem), "weighted_f1": round(f1, 4)})
        print(f"  {csv.name}: {f1:.4f}")

    base = next((r["weighted_f1"] for r in rows if r["team_name"].lower() == "baseline"), None)
    if base is None:
        raise SystemExit("Need baseline.csv in hidden_submissions/ (the reference row).")

    teams = []
    for i, r in enumerate(sorted(rows, key=lambda r: r["weighted_f1"], reverse=True)):
        f1, is_base = r["weighted_f1"], r["team_name"].lower() == "baseline"
        teams.append({
            "rank": i + 1,
            "team_name": r["team_name"],
            "weighted_f1": f1,
            "delta_pct": round((f1 - base) / base * 100, 2) if base else 0.0,
            "beats_baseline": bool(f1 > base),
            "is_baseline": is_base,
            "submitted_at": None,
        })

    JSON_OUT.write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "baseline_f1": round(base, 4),
        "metric": "weighted F1 (hidden test set)",
        "team_count": len(teams),
        "teams": teams,
    }, indent=2))
    print(f"Wrote {JSON_OUT} ({len(teams)} teams)")


if __name__ == "__main__":
    main()
