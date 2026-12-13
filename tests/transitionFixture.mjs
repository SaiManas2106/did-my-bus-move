import {execFileSync} from 'node:child_process'

// Exercise the local workflow against a distributed archive and an isolated
// synthetic clock. Do not copy observation times or personal data into tests.
export function weekFixture(){
  const script=`
import json
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from monitor.demo import archived
from monitor.lag import publication_lag
from monitor.run import check
from monitor.store import Store
with TemporaryDirectory() as folder:
    store=Store(Path(folder))
    for stamp in ("2026-12-13T22:59:59Z","2026-12-13T23:00:00Z","2026-12-14T04:28:00Z"):
        check(store,fetch=archived("20261210"),advertised=lambda:"2026-12-10",
              now=datetime.fromisoformat(stamp),capture_week=True)
    data=store.status(include_week=True)
    print(json.dumps({**data,"publicationLag":publication_lag(data)}))
`
  return JSON.parse(execFileSync('python',['-X','utf8','-c',script],{encoding:'utf8'}))
}
