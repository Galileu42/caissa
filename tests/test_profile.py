import sys,tempfile,struct
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server,launcher
with tempfile.TemporaryDirectory() as d:
    with patch.object(server,'PROFILE',Path(d)/'profile.sqlite'):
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
    with patch.object(launcher,'ICON',Path(d)/'caissa.ico'):
        raw=launcher.icon_file().read_bytes()
        assert struct.unpack('<HHH',raw[:6])==(0,1,7)
        for i in range(7):
            size,offset=struct.unpack_from('<II',raw,6+i*16+8)
            assert raw[offset:offset+8]==b'\x89PNG\r\n\x1a\n' and offset+size<=len(raw)
print('Perfil SQLite: persistência, revisões, conflito e ícone ICO OK')
