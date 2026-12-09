"""Build or query an experimental index; a pinned Hugging Face revision is required."""
import argparse
import json
from pathlib import Path

from rahbar.config import load_qdrant_settings
from rahbar.retrieval.hybrid import HybridIndex

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
parser.add_argument('--revision', required=True)
parser.add_argument('--url')
parser.add_argument('--project-root', type=Path, default=Path.cwd())
parser.add_argument('--query')
parser.add_argument('--batch-size', type=int, default=8)
parser.add_argument('--bucket-by-length', action='store_true')
parser.add_argument('--device', default='cpu', choices=['cpu', 'cuda'])
args = parser.parse_args()
qdrant = load_qdrant_settings(args.project_root, args.url)
index = HybridIndex(args.directory, args.revision, qdrant.url or None, device=args.device, api_key=qdrant.api_key or None)
try:
    if args.query:
        print(json.dumps(index.search(args.query), ensure_ascii=False, indent=2))
    else:
        index.build(batch_size=args.batch_size, bucket_by_length=args.bucket_by_length)
finally:
    index.client.close()
