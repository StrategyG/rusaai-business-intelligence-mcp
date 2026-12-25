"""Benchmark ranking katalog riset: 30 query, ground truth manual.

Metrik: Precision@5, Recall@5, MRR, nDCG@5 terhadap himpunan relevan
yang ditetapkan manual dari judul/fokus katalog (bukan dari hasil
pencarian). Corpus 18 dokumen: benchmark awal, bukan generalisasi.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rusaai_bi_mcp.research_catalog import ResearchCatalog  # noqa: E402

# (query, id relevan) — relevansi dari fokus katalog PRD §23
QUERIES: list[tuple[str, set[str]]] = [
    ("marketplace seller performance", {"D009", "D010", "D013"}),
    ("Indonesia e-commerce adoption SME", {"D001"}),
    ("adopsi e-commerce UMKM Indonesia", {"D001", "D002", "D003", "D004"}),
    ("big data marketing marketplace", {"D010"}),
    ("business intelligence performance management", {"D011"}),
    ("logistics economies of scale small retailer", {"D013"}),
    ("decision support system B2C website", {"D014"}),
    ("customer relationship management small online retail", {"D016"}),
    ("machine learning online purchase behaviour", {"D018"}),
    ("online purchase intention customer acquisition", {"D015"}),
    ("customer retention retailer innovation", {"D017"}),
    ("revenue management pricing online advertising", {"D012"}),
    ("e-marketing framework Asian B2B marketplace", {"D008"}),
    ("B2B e-marketplace business value creation", {"D007"}),
    ("entrepreneurial orientation textile SME performance", {"D005"}),
    ("strategic planning skills SME performance", {"D006"}),
    ("e-commerce adoption Thailand SME", {"D002"}),
    ("e-commerce adoption Malaysia SME", {"D003", "D004"}),
    ("Rahayu", {"D001"}),
    ("Zeng platform features", {"D009"}),
    ("Hawcroft", {"D010"}),
    ("Straubert logistics", {"D013"}),
    ("Khatun decision support", {"D014"}),
    ("Mustakim machine learning", {"D018"}),
    ("platform feature usage e-marketplace sellers", {"D009"}),
    ("supply chain inventory logistics", {"D013"}),
    ("digital marketing marketplace", {"D008", "D010"}),
    ("customer intelligence retention CRM", {"D015", "D016", "D017"}),
    ("financial profitability pricing revenue", {"D012"}),
    ("strategic management SME performance", {"D006", "D001"}),
]


def main() -> int:
    data = json.loads(
        (Path(__file__).resolve().parents[1] / "data" / "research_catalog.json").read_text()
    )
    catalog = ResearchCatalog(data["records"])
    p5 = r5 = mrr = ndcg = 0.0
    for query, relevant in QUERIES:
        hits = [h["id"] for h in catalog.search(query=query, limit=5)]
        rel = [1 if h in relevant else 0 for h in hits]
        p5 += sum(rel) / 5
        r5 += sum(rel) / len(relevant)
        mrr += next((1 / (i + 1) for i, x in enumerate(rel) if x), 0.0)
        dcg = sum(x / math.log2(i + 2) for i, x in enumerate(rel))
        ideal = sum(1 / math.log2(i + 2) for i in range(min(len(relevant), 5)))
        ndcg += dcg / ideal if ideal else 0.0
        print(f"{query!r:55} top5={hits} rel={sorted(relevant)}")
    n = len(QUERIES)
    print(f"\nqueries={n} Precision@5={p5/n:.3f} Recall@5={r5/n:.3f} "
          f"MRR={mrr/n:.3f} nDCG@5={ndcg/n:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
