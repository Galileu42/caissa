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
print('Importação, contagem, intervalos, união e interseção OK')
