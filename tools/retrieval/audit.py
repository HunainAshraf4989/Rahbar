"""Audit a derived corpus without changing source files or publication status."""
import argparse
import hashlib
import json
from pathlib import Path

from rahbar.retrieval.audit import audit

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('passages', type=Path)
parser.add_argument('inventory', type=Path)
parser.add_argument('output', type=Path)
parser.add_argument('--source-root', type=Path, required=True)
args = parser.parse_args()
records = [json.loads(line) for line in args.passages.read_text().splitlines()]
inventory = [json.loads(line) for line in args.inventory.read_text().splitlines()]
root = args.source_root.resolve()
verified = []
for item in inventory:
    path = (root / item['path']).resolve()
    if root not in path.parents:
        raise ValueError('Inventory source path escapes corpus')
    if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
        raise ValueError(f"Source changed since preparation: {item['path']}")
    verified.append(item['path'])
result = audit(records, inventory)
result['summary']['source_files_checksum_verified'] = len(verified)
result['summary']['passages_sha256'] = hashlib.sha256(args.passages.read_bytes()).hexdigest()
args.output.mkdir(parents=True, exist_ok=False)
(args.output / 'summary.json').write_text(json.dumps(result['summary'], indent=2))
for name in ('queue', 'question_variants'):
    (args.output / f'{name}.jsonl').write_text(''.join(
        json.dumps(row, ensure_ascii=False)+'\n' for row in result[name]))
print(json.dumps(result['summary'], indent=2))
