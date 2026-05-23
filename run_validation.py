import json
import sys
sys.path.insert(0, r"c:\Hackathon-Git\backend")
from validator import load_data, validate_upgrade

data = load_data()
cluster = data.get("sample_cluster")
# sample target versions for demonstration
target_esxi = "8.0.1"
target_prism = "5.22"
res = validate_upgrade(target_esxi, target_prism, cluster)
print(json.dumps(res, indent=2))
