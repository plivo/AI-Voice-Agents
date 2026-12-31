"""Each use case is written once, in self-hosted. This copies it into the other folders.

python3 tools/sync-use-cases.py            copy
python3 tools/sync-use-cases.py --check    only fail if a copy differs, as CI does
"""

import filecmp
import shutil
import sys
from pathlib import Path

PIPECAT = Path(__file__).parents[1] / "audio-streaming/pipecat"
USE_CASE = ("*.py", "prompt.md", "requirements.txt", ".gitignore")
# The same for every use case on Pipecat Cloud, and written in its receptionist folder.
CLOUD = ("bot.py", "server.py", "Dockerfile")


def copies():
    """Every file that is a copy, with its original."""
    for agent in sorted(PIPECAT.glob("self-hosted/*/agent.py")):
        cloud = PIPECAT / "pipecat-cloud" / agent.parent.name
        names = {file.name for folder in (agent.parent, cloud) for name in USE_CASE for file in folder.glob(name)}
        yield from ((agent.with_name(name), cloud / name) for name in sorted(names - set(CLOUD)))
        if cloud.name != "receptionist":
            yield from ((cloud.with_name("receptionist") / name, cloud / name) for name in CLOUD)


different = [(o, c) for o, c in copies() if not (c.exists() and filecmp.cmp(o, c, shallow=False))]
for original, copy in different:
    print(copy.relative_to(PIPECAT))
    if "--check" not in sys.argv:
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, copy)
if different and "--check" in sys.argv:
    sys.exit("These differ from the originals. Edit the original, then run python3 tools/sync-use-cases.py")
