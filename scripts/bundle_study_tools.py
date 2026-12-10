"""Verify or rebuild standalone study tools in the legacy distribution bundle."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
target=root/'training.js'
start='// BEGIN bundled src/study_tools.js\n'
end='// END bundled src/study_tools.js\n'
source=(root/'src/study_tools.js').read_text(encoding='utf-8')
raw=target.read_text(encoding='utf-8')
before,sep,tail=raw.partition(start)
if not sep or end not in tail:raise SystemExit('Bundle markers missing')
_,_,after=tail.partition(end)
expected=before+start+source+'\n'+end+after
if '--check' in sys.argv:
    if raw!=expected:raise SystemExit('Study tools bundle is out of sync')
else:target.write_text(expected,encoding='utf-8')
