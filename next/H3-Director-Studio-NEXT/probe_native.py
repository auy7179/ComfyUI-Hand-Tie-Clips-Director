"""Read object_info from a running local ComfyUI or an exported fixture. Never queues."""
import argparse
import importlib
import json
import sys
from pathlib import Path
from urllib.request import urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
bridge = importlib.import_module(Path(__file__).resolve().parent.name + '.bridge')

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--port', type=int, default=8188)
    p.add_argument('--fixture', type=Path)
    p.add_argument('--node', choices=bridge.NODES, default='HandTieClips')
    a = p.parse_args()
    if a.fixture:
        data = json.loads(a.fixture.read_text(encoding='utf-8'))
    else:
        with urlopen(f'http://127.0.0.1:{a.port}/object_info/{a.node}', timeout=15) as response:
            data = json.load(response)
    print(json.dumps(bridge.probe(data, a.node), ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
