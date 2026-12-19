import sys,tempfile,struct,sqlite3,json
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server,launcher
with tempfile.TemporaryDirectory() as d:
    with patch.object(server,'PROFILE',Path(d)/'profile.sqlite'),patch.object(server,'DATA',Path(d)):
        assert server.profile_read()=={'revision':0,'state':None}
        p={'rating':1200,'history':[],'preferences':{'palette':'green'}}
        assert server.profile_write({'revision':0,'state':p})['revision']==1
        assert server.profile_read()['state']==p
        assert server.profile_write({'revision':0,'state':p})['conflict']
        p['rating']=1300
        assert server.profile_write({'revision':1,'state':p})['revision']==2
        assert server.profile_read()['state']['rating']==1300
        try:server.profile_write({'revision':2,'state':{'rating':5000,'history':[]}});raise AssertionError('invalid profile')
        except ValueError:pass
        with closing(sqlite3.connect(server.PROFILE)) as c, c:c.execute("UPDATE profile SET payload='corrupt' WHERE id=1")
        recovered=server.profile_read()
        assert recovered['state']['rating']==1200 and recovered['recovered']=='revisão anterior'
        p['rating']=1400
        assert server.profile_write({'revision':2,'state':p})['revision']==3
        with closing(sqlite3.connect(server.PROFILE)) as c, c:
            assert json.loads(c.execute('SELECT previous FROM profile').fetchone()[0])['rating']==1200
            c.execute("UPDATE profile SET payload='corrupt again' WHERE id=1")
        assert server.profile_read()['state']['rating']==1200

    with patch.object(launcher,'ICON',Path(d)/'caissa.ico'):
        raw=launcher.icon_file().read_bytes()
        assert struct.unpack('<HHH',raw[:6])==(0,1,7)
        for i in range(7):
            size,offset=struct.unpack_from('<II',raw,6+i*16+8)
            assert raw[offset:offset+8]==b'\x89PNG\r\n\x1a\n' and offset+size<=len(raw)
print('Perfil SQLite: persistência, revisões, conflito e ícone ICO OK')
