"""Package validated corpus and minimal indexing code; never package local secrets."""
import argparse
import hashlib
import json
import zipfile
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('corpus', type=Path)
parser.add_argument('output', type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parents[2]
validation = json.loads((args.corpus/'validation.json').read_text())
if (validation.get('status') != 'passed' or validation.get('passages_sha256') !=
        hashlib.sha256((args.corpus/'passages.jsonl').read_bytes()).hexdigest()):
    raise ValueError('Corpus must pass validation before notebook packaging')
args.output.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(args.output, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for name in ['passages.jsonl', 'validation.json', 'quality-summary.json', 'deduplication.json']:
        archive.write(args.corpus/name, 'corpus/'+name)
    archive.writestr('rahbar/__init__.py', '')
    archive.writestr('rahbar/retrieval/__init__.py', '')
    for name in ['config.py', 'retrieval/index_identity.py', 'retrieval/remote_index.py']:
        archive.write(root/'app/server/rahbar'/name, 'rahbar/'+name)
print(json.dumps({'bundle': str(args.output), 'bytes': args.output.stat().st_size,
                  'sha256': hashlib.sha256(args.output.read_bytes()).hexdigest()}))
