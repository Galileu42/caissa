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


# Academy persistence and explicit external query adapters.
from unittest.mock import patch
FEN='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
END='7k/8/5K2/8/8/8/8/3Q4 w - - 0 1'
with tempfile.TemporaryDirectory() as tmp:
    data=Path(tmp)
    fake_engine=data/'stockfish';fake_engine.write_bytes(b'test')
    calls=[]
    def fake_batch(fens,depth,multipv,threads,hash_mb):
        calls.append((fens,depth,multipv))
        return [{'lines':[{'depth':depth,'type':'cp','score':20,'pv':['e2e4']}],'bestmove':'e2e4'} for fen in fens]
    with patch.object(server,'DATA',data),patch.object(server,'PROFILE',data/'profile.sqlite'),patch.object(server.engine,'binary',return_value=str(fake_engine)),patch.object(server.engine,'analyze_batch',side_effect=fake_batch):
        state={'rating':1200,'history':[],'preferences':{'academy':{'minutes':60}}}
        assert server.profile_write({'revision':0,'state':state})['backup']
        dates=server.profile_backups()['dates'];assert len(dates)==1
        assert server.profile_backup_read(dates[0])==state
        newer={'rating':1300,'history':[],'preferences':{}}
        assert server.profile_write({'revision':1,'state':newer})['saved']
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(data/'profile.sqlite')) as c:
            c.execute("UPDATE profile SET payload='invalid-json' WHERE id=1");c.commit()
        restored=server.profile_read();assert restored['recovered']=='revisão anterior' and restored['state']==state
        with closing(sqlite3.connect(data/'profile.sqlite')) as c:
            c.execute("UPDATE profile SET previous='invalid-json' WHERE id=1");c.commit()
        restored=server.profile_read();assert restored['recovered'].startswith('profile-') and restored['state']==state

        assert server.cached_review_batch([FEN],14)[0]['lines'][0]['depth']==14
        assert server.cached_review_batch([FEN,FEN],14)[0]['bestmove']=='e2e4'
        assert len(calls)==1
        server.cached_review_batch([FEN],18);assert len(calls)==2
        try:server.study_tablebase(FEN,False)
        except ValueError as e:assert 'sete peças' in str(e)
        else:raise AssertionError('Tablebase accepted 32 pieces')
        try:server.study_tablebase(END,False)
        except ValueError as e:assert 'Syzygy' in str(e)
        else:raise AssertionError('Missing local tables accepted')
    with patch.object(server,'study_online',return_value={'opening':{'name':'King Pawn'},'moves':[{'uci':'e2e4','white':2,'draws':3,'black':1}]}):
        assert server.study_masters(FEN)['moves'][0]['white']==2
    with patch.object(server,'study_online',return_value={'category':'win','dtz':3,'moves':[{'uci':'d1d8','category':'loss','dtz':-2}]}):
        assert server.study_tablebase(END,True)['category']=='win'
print('Academia: backup, cache persistente e adaptadores externos OK')


with tempfile.TemporaryDirectory() as tmp:
    data=Path(tmp)
    with patch.object(server,'DATA',data),patch.object(server,'PROFILE',data/'profile.sqlite'),patch.object(server,'DB',data/'puzzles.sqlite'):
        rows=[{'pgn':f'[White "Player {i}"]\\n1.e4 e5 *','white':f'Player {i}','black':'Opponent','event':'Training','result':'*'} for i in range(2000)]
        for i in range(0,len(rows),100):server.library_insert({'folder':'Training','games':rows[i:i+100]})
        assert server.library_query({})['total']==2000
        assert server.library_insert({'folder':'Training','games':rows[:100]})['added']==0
        r=server.library_query({'q':['Player 1234'],'limit':['5']});assert r['total']==1
        assert server.library_game(r['rows'][0]['id'])['white']=='Player 1234'
        assert len(server.library_query({'limit':['30'],'offset':['30']})['rows'])==30
        assert server.diagnostics()['databases']['biblioteca']['state']=='ok'
print('Indexed library: 2000 records, duplicate suppression, query, pagination and integrity OK')


with tempfile.TemporaryDirectory() as tmp:
    data=Path(tmp)
    with patch.object(server,'DATA',data),patch.object(server,'PROFILE',data/'profile.sqlite'):
        state={'rating':1234,'history':[],'preferences':{}}
        server.profile_write({'revision':0,'state':state})
        date=server.profile_backups()['dates'][0]
        (data/'profile.sqlite').write_bytes(b'corrupted database bytes')
        restored=server.repair_profile({'date':date,'confirm':'RESTAURAR'})
        assert restored['restored']
        assert server.profile_read()['state']==state
        assert (Path(restored['quarantine'])/'profile.sqlite').read_bytes()==b'corrupted database bytes'
print('Physical SQLite recovery with explicit confirmation and quarantine OK')

import io

# Installer checksum validation and resumable files, no real network in unit tests.
import hashlib
names=[f'K{x}vK.rtb{ext}' for x in 'QRBNP' for ext in 'wz']
manifest='\n'.join('a'*64+'  3-4-5-'+('wdl' if x.endswith('w') else 'dtz')+'/'+x for x in names)
assert len(server.tb_manifest(manifest,3))==10
try:server.tb_manifest(manifest,5)
except ValueError:pass
else:raise AssertionError('Incomplete tablebase manifest accepted')
with tempfile.TemporaryDirectory() as tmp:
    target=Path(tmp)/'KQvK.rtbw';payload=b'tablebase test';digest=hashlib.sha256(payload).hexdigest()
    with patch.object(server,'tb_request',side_effect=lambda url:io.BytesIO(payload)) as fetch:
        server.TB_STOP.clear()
        assert server.tb_download(server.TB_BASE+'3-4-5-wdl/KQvK.rtbw',target,digest,1024)
        assert target.read_bytes()==payload
        assert not server.tb_download(server.TB_BASE+'3-4-5-wdl/KQvK.rtbw',target,digest,1024)
        assert fetch.call_count==1
        try:server.tb_download(server.TB_BASE+'3-4-5-wdl/KQvK.rtbw',target,'b'*64,1024)
        except ValueError:pass
        else:raise AssertionError('Invalid checksum accepted')
        assert target.read_bytes()==payload and not target.with_name(target.name+'.part').exists()
print('Syzygy checksum validation, file reuse and atomic replacement OK')

# External backup: retains original, preserves SQLite contents, rejects relative paths.
with tempfile.TemporaryDirectory() as tmp:
    from contextlib import closing
    import sqlite3
    root=Path(tmp); source=root/'source'; source.mkdir(); dest=root/'dest'; dest.mkdir()
    with patch.object(server,'DATA',source), patch.object(server,'EXTERNAL_BACKUP_STATE',dict(server.EXTERNAL_BACKUP_STATE)):
        with closing(server.game_library_conn()) as c:
            with c:c.execute("INSERT INTO games(digest,folder,white,black,event,date,result,pgn) VALUES(?,?,?,?,?,?,?,?)",('a','Geral','A','B','T','2020.01.01','1-0','test'))
        try:server.external_backup_start({'directory':'relative','confirm':True})
        except ValueError:pass
        else:raise AssertionError('relative path accepted')
        server.external_backup_run(dest)
        state=server.external_backup_status();assert state['phase']=='done',state
        assert (source/'games.sqlite').is_file()
        with closing(sqlite3.connect(Path(state['path'])/'games.sqlite')) as c:
            assert c.execute('SELECT white FROM games').fetchone()==('A',)
        server.external_backup_run(dest)
        assert len(list(dest.glob('CAISSA-biblioteca-*')))==2
print('Cópia externa SQLite OK')
