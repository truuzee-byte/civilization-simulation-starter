from run_matched import run
import json
from pathlib import Path
if __name__=="__main__":
    report=[run(seed,True) for seed in (127,128,129)]
    Path(__file__).with_name("seeded_results.json").write_text(json.dumps(report,indent=2))
