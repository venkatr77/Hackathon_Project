import json
from pathlib import Path

path = Path(__file__).parent / 'compatibility.json'
with path.open('r', encoding='utf-8-sig') as f:
    data = json.load(f)

components = data.setdefault('components', {})
components.update({
    'AOS': {'supported_versions': ['5.20', '5.21', '5.22']},
    'NCC': {'supported_versions': ['4.0.0', '4.1.0', '4.2.0']},
    'Foundation': {'supported_versions': ['2.1', '2.2']},
    'Foundation Platform': {'supported_versions': ['1.0', '1.1']},
    'LCM': {'supported_versions': ['1.3', '1.4']},
    'Firmware': {'supported_versions': ['2.90', '3.00']}
})

data['hardware_models'] = {
    'HP DL380 Gen10 Server': {
        'supported_esxi_versions': ['7.0.3', '8.0.0', '8.0.1'],
        'recommended_firmware_versions': ['2.90', '3.00']
    }
}


def apply_defaults(cluster):
    prism_version = cluster.get('prism_version')
    if prism_version == '5.20':
        transform = {
            'AOS': '5.20',
            'NCC': '4.0.0',
            'Foundation': '2.1',
            'Foundation Platform': '1.0',
            'LCM': '1.3',
            'Firmware': '2.90'
        }
    elif prism_version == '5.21':
        transform = {
            'AOS': '5.21',
            'NCC': '4.1.0',
            'Foundation': '2.2',
            'Foundation Platform': '1.1',
            'LCM': '1.4',
            'Firmware': '3.00'
        }
    else:
        transform = {
            'AOS': '5.22',
            'NCC': '4.2.0',
            'Foundation': '2.2',
            'Foundation Platform': '1.1',
            'LCM': '1.4',
            'Firmware': '3.00'
        }

    for node in cluster.get('nodes', []):
        node['hardware'] = 'HP DL380 Gen10 Server'
        comps = node.setdefault('components', {})
        for k, v in transform.items():
            comps.setdefault(k, v)

for cluster in data.get('demo_clusters', []):
    apply_defaults(cluster)
apply_defaults(data.get('sample_cluster', {}))

with path.open('w', encoding='utf-8') as f:
    json.dump(data, f, indent=2)
    f.write('\n')

print('Updated compatibility.json with Prism components and HP DL380 Gen10 hardware metadata.')
