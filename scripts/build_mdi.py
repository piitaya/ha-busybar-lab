"""Build mdi_paths.json.gz from @mdi/svg and the frontend's custom icons.

The frontend draws a few `mdi:` names with its own paths (CUSTOM_ICONS in
src/components/ha-icon.ts, e.g. mdi:home-assistant), and keeps icons removed
from MDI in build-scripts/removedIcons.json. Both are applied here so the bar
shows the same icon as the UI.

Usage:
  python scripts/build_mdi.py <@mdi/svg package dir> <frontend repo dir> <output .json.gz>
"""

import gzip
import json
from pathlib import Path
import re
import sys

package = Path(sys.argv[1])
frontend = Path(sys.argv[2])
target = Path(sys.argv[3])

version = json.loads((package / "package.json").read_text())["version"]
frontend_version = json.loads((frontend / "package.json").read_text())["dependencies"][
    "@mdi/svg"
]
if frontend_version != version:
    print(f"warning: @mdi/svg {version}, frontend uses {frontend_version}")

paths: dict[str, str] = {}
for svg in sorted((package / "svg").glob("*.svg")):
    match = re.search(r'<path d="([^"]+)"', svg.read_text())
    if match:
        paths[svg.stem] = match.group(1)

removed = json.loads((frontend / "build-scripts/removedIcons.json").read_text())
for icon in removed:
    paths.setdefault(icon["name"], icon["path"])

ha_icon = (frontend / "src/components/ha-icon.ts").read_text()
block = ha_icon[ha_icon.index("const CUSTOM_ICONS") :]
block = block[: block.index("};")]
custom = re.findall(
    r'"?([\w-]+)"?:\s*\(\)\s*=>\s*import\("\.\./resources/([\w-]+)"\)\s*\.then\(\s*\(mod\)\s*=>\s*mod\.(\w+)',
    block,
)
for name, module, export in custom:
    source = (frontend / "src/resources" / f"{module}.ts").read_text()
    match = re.search(rf'export const {export}\s*=\s*"([^"]+)"', source)
    if not match:
        sys.exit(f"cannot read {export} from {module}.ts")
    paths[name] = match.group(1)
    print(f"custom icon: mdi:{name} <- {module}.ts")

data = json.dumps(
    {
        "version": version,
        "removed": len(removed),
        "custom": [c[0] for c in custom],
        "paths": paths,
    },
    separators=(",", ":"),
)
target.write_bytes(gzip.compress(data.encode(), compresslevel=9, mtime=0))
print(f"{len(paths)} icons -> {target} ({target.stat().st_size} bytes)")
