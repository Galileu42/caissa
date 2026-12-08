import tempfile
from pathlib import Path
import server
with tempfile.TemporaryDirectory() as tmp:
    target=Path(tmp)/'test.sqlite'; assert server.build(server.ROOT/'demo.csv',target)==6
    original=server.connect; server.connect=lambda path=None:original(target if path is None else path)
    assert server.status()['count']==6
    assert len(server.query({'min':['0'],'max':['4000']}))==6
    assert len(server.query({'theme':['mateIn2']}))==2
    assert len(server.query({'theme':['mateIn2','fork'],'mode':['any']}))==4
    assert len(server.query({'theme':['mateIn2','fork'],'mode':['all']}))==0
    assert len(server.query({'min':['2600'],'max':['2700']}))==1
    assert len(server.query({'theme':['endgame','mateIn2'],'mode':['all']}))==1
    ordered=server.query({'order':['stream'],'n':['2'],'max':['4000']})
    rest=server.query({'order':['stream'],'afterId':[ordered[-1]['id']],'max':['4000']})
    assert len(ordered+rest)==6 and len({x['id'] for x in ordered+rest})==6
    assert all(x['id']>ordered[-1]['id'] for x in rest)
    wrap=server.query({'order':['stream'],'beforeId':[ordered[-1]['id']],'max':['4000']})
    assert [x['id'] for x in wrap]==[x['id'] for x in ordered]
    ordered=server.query({'order':['streamRating'],'n':['2'],'max':['4000']})
    rest=server.query({'order':['streamRating'],'afterId':[ordered[-1]['id']],'afterRating':[str(ordered[-1]['rating'])],'max':['4000']})
    assert len(ordered+rest)==6 and len({x['id'] for x in ordered+rest})==6
    assert [(x['rating'],x['id']) for x in ordered+rest]==sorted((x['rating'],x['id']) for x in ordered+rest)
    assert len(server.query({'exclude':[ordered[0]['id']],'max':['4000']}))==5
print('Importação, contagem, intervalos, união e interseção OK')
