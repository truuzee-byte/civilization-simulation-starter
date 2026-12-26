"""Derive death cause and last recorded action from matched runtime event traces."""
from pathlib import Path
import gzip,json
from collections import Counter
ROOT=Path(__file__).resolve().parent
results=[]
for path in sorted((ROOT/"traces").glob("*.json.gz")):
    with gzip.open(path,"rt",encoding="utf8") as f:events=json.load(f)
    decisions={};rows=[]
    for e in events:
        if e["kind"]=="decision" and e["actor"]:decisions[e["actor"]]=e
        elif e["kind"]=="death":
            prior=decisions.get(e["actor"])
            rows.append({"npc":e["actor"],"death_event":e["id"],"tick":e["tick"],
              "reason":e["data"]["reason"],"last_decision_event":prior["id"] if prior else None,
              "last_decision_text":prior["text"] if prior else None,"last_decision_tick":prior["tick"] if prior else None,
              "hunger":e["data"].get("hunger"),"thirst":e["data"].get("thirst"),"health":e["data"].get("health"),"energy":e["data"].get("energy")})
    results.append({"trace":path.name,"deaths":len(rows),"causes":dict(Counter(row["reason"] for row in rows)),"mortality":rows})
(ROOT/"mortality_audit.json").write_text(json.dumps(results,indent=2))
print("Audited",len(results),"traces")
