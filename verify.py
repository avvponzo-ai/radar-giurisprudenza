"""Private post-deployment check: verify actual published data, not just execution."""
import datetime as dt, json, os, sys, time, urllib.request
from pathlib import Path
expected=json.loads(Path('site/radar.json').read_text())
url=os.environ.get('PAGE_URL','').rstrip('/')+'/radar.json'
for attempt in range(5):
    try:
        with urllib.request.urlopen(url+'?check='+str(time.time_ns()),timeout=20) as r: data=json.load(r)
        if data.get('last_attempt')!=expected.get('last_attempt'):raise ValueError('Published archive differs from repository')
        break
    except Exception as e:
        print(e)
        if attempt==4:sys.exit(1)
        time.sleep(20)
now=dt.datetime.now(dt.timezone.utc)
last=data.get('last_success')
if not last or now-dt.datetime.fromisoformat(last)>=dt.timedelta(hours=24):sys.exit('No useful published update in the last 24 hours')
c=data.get('last_coverage',{})
if not c.get('total') or c.get('successful',0)<c['total']:sys.exit('Partial or failed coverage: inspect source report')
print('Published archive is current; all configured automatic sources returned recognizable results.')
