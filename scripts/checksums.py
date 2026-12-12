import hashlib
import sys
from pathlib import Path

folder = Path(sys.argv[1])
lines = []
for path in sorted(folder.glob('*.zip')):
    with path.open('rb') as stream:
        lines.append(f"{hashlib.file_digest(stream, 'sha256').hexdigest()}  {path.name}")
(folder / 'SHA256SUMS.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')
