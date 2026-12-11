"""Wait for Pages to serve this checkout before running public-origin tests."""
import re,time,urllib.request
from pathlib import Path
expected=re.search(r"version:'([^']+)'",Path('data.js').read_text()).group(1)
url='https://42dkp7m842-ui.github.io/life-portfolio/data.js'
for attempt in range(60):
    try:
        with urllib.request.urlopen(url+'?verification='+str(time.time()),timeout=15) as r: text=r.read().decode()
        if f"version:'{expected}'" in text:
            print('Public deployment ready:',expected);break
    except Exception as e: print(type(e).__name__,flush=True)
    time.sleep(5)
else:raise RuntimeError('Pages did not deploy expected version')
