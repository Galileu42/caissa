import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import chess.pgn
import server

PGN = """[Event "Fixture"]
[Site "Test"]
[Date "2026.12.01"]
[Round "1"]
[White "Alice"]
[Black "Bob"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 1-0
"""
NAME = 'lichess_db_broadcast_2026-11.pgn.zst'

class BroadcastTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.override = patch.object(server, 'DATA', Path(self.temp.name))
        self.override.start()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.override.stop)

    def test_ordinary_platform_games_excluded(self):
        casual=PGN.replace('[Event "Fixture"]','[Event "Rated Blitz game"]').replace('[Site "Test"]','[Site "https://lichess.org/abcd1234"]')
        self.assertEqual(server.broadcast_import_stream(io.StringIO(casual),None,None,chess.pgn),(0,1))
        official=PGN.replace('[Event "Fixture"]','[Event "World Blitz Championship"]').replace('[Site "Test"]','[Site "https://lichess.org/broadcast/example"]')
        self.assertEqual(server.broadcast_import_stream(io.StringIO(official),None,None,chess.pgn),(1,0))
        self.assertFalse(server.lumbra_archive_name_ok('Lumbra_Online_Complete.7z'))
        self.assertTrue(server.lumbra_archive_name_ok('Lumbra_OTB_Complete.7z'))
        with self.assertRaisesRegex(ValueError,'OTB Complete'):
            server.lumbra_begin({'accepted':True,'name':'Online Complete.7z','size':100})

    def test_catalogue_excludes_personal_games_in_search_and_export(self):
        from contextlib import closing
        private={'white':'Alice Local','black':'Bob','event':'Private game','date':'2026.12.01',
                 'result':'1-0','pgn':PGN.replace('Fixture','Private game')}
        server.library_insert({'games':[private]})
        with self.assertRaises(ValueError):
            server.library_insert({'folder':server.HIST_FOLDER,'games':[private]})
        with self.assertRaises(ValueError):
            server.library_query({'catalogue':['1'],'folder':['Geral']})
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        server.catalogue_batch(chess.pgn)
        with closing(server.game_library_conn()) as c:
            server.library_fide_schema(c)
            with c:c.execute("INSERT INTO catalogue_fide VALUES(1,'123456','')")
        q={'catalogue':['1']}
        self.assertEqual(server.library_query({})['total'],2)
        self.assertEqual(server.library_query({'folder':['Geral']})['total'],1)
        for extra in ({},{'distinct':['1']},{'distinct':['1'],'q':['Alice']},{'player_exact':['Alice']}):
            result=server.library_query({**q,**extra})
            self.assertEqual(result['total'],1)
            self.assertEqual([x['white'] for x in result['rows']],['Alice'])
            self.assertNotIn('Geral',result['folders'])
            data=io.BytesIO()
            self.assertEqual(server.library_query({**q,**extra},export=data)['count'],1)
            self.assertNotIn(b'Private game',data.getvalue())
        self.assertEqual([x['name'] for x in server.library_players({**q,'q':['Ali']})['rows']],['Alice'])
        self.assertEqual(server.library_events({**q,'q':['Private']})['rows'],[])
        self.assertEqual(server.library_fide_players({**q,'q':['123456']})['rows'],[])

    def test_casual_platform_headers_and_named_competitions(self):
        for event,site,link in [('Live Chess','Chess.com',''),('Daily Chess','?','https://www.chess.com/game/daily/102'),
                                ('Rated   Blitz game','?',''),('Online rapid 15+10','Internet',''),
                                ('Internet blitz 5\'','Internet ICC',''),('Kasparov Chess sim','New York',''),
                                ('?','https://lichess.org/abcdefgh/black','')]:
            with self.subTest(event=event):
                self.assertTrue(server.competition_exclusion({'Event':event,'Site':site,'Link':link}))
        for event in ('World Blitz Championship','Internet Cup Final','FIDE Candidates','Simpson Memorial'):
            self.assertFalse(server.competition_exclusion({'Event':event,'Site':'Chess.com'}))

    def test_figshare_layout_keeps_headers_moves_results_and_boundaries(self):
        import zipfile
        path=Path(self.temp.name)/'sample.zip'
        first=PGN.replace('2026','2000').replace('\n\n1. e4 e5 2. Nf3 Nc6 1-0',
            '\n\n\n\t 1.\te4 \te5 \n\t 2.\tNf3 \tNc6 \n\n1-0')
        second=first.replace('Alice','Ana').replace('1-0','1/2-1/2')
        empty=first.split('\n\n')[0].replace('Alice','Empty')
        with zipfile.ZipFile(path,'w') as arc:
            arc.writestr('all.pgn',first+'\n'+empty+'\n\n\n'+second)
        self.assertEqual(server.historic_import_zip(path,chess.pgn),(2,1))
        self.assertEqual(server.historic_import_zip(path,chess.pgn),(0,1))
        rows=server.library_query({'catalogue':['1']})['rows']
        self.assertEqual({(r['white'],r['result']) for r in rows},{('Alice','1-0'),('Ana','1/2-1/2')})
        for row in rows:
            g=chess.pgn.read_game(io.StringIO(server.library_game(row['id'])['pgn']))
            self.assertEqual(g.headers['Date'],'2000.12.01')
            self.assertEqual(len(list(g.mainline_moves())),4)

    def test_empty_history_can_be_retried_without_losing_previous_data(self):
        from contextlib import closing
        import zipfile,threading
        dest=Path(self.temp.name)/'figshare-4276523-v1.zip'
        with closing(server.game_library_conn()) as c:
            with c:
                c.execute('CREATE TABLE historic_archives(name TEXT PRIMARY KEY,digest TEXT NOT NULL)')
                c.execute("INSERT INTO historic_archives VALUES('figshare-4276523-v1','old')")
        with patch.object(server,'HIST_STATE',dict(server.HIST_STATE)),patch.object(server,'HIST_STOP',threading.Event()),patch.object(server,'historic_download') as download:
            self.assertTrue(server.historic_status()['needs_recheck'])
            with zipfile.ZipFile(dest,'w') as arc:arc.writestr('all.pgn',PGN)
            server.historic_run(use_pack=True)
            self.assertEqual(server.historic_status()['phase'],'error')
            self.assertFalse(server.historic_status()['complete'])
            self.assertTrue(dest.exists())
            with zipfile.ZipFile(dest,'w') as arc:arc.writestr('all.pgn',PGN.replace('2026','1999'))
            server.historic_run(use_pack=True)
            self.assertTrue(server.historic_status()['complete'])
            self.assertFalse(server.historic_status()['needs_recheck'])
            self.assertEqual(server.historic_status()['games'],1)
            server.historic_run(use_pack=True)
            self.assertEqual(download.call_count,2)

    def test_lumbra_checks_all_member_names_before_import(self):
        import zipfile
        path=Path(self.temp.name)/'OTB.zip'
        with zipfile.ZipFile(path,'w') as archive:
            archive.writestr('OTB.pgn',PGN)
            archive.writestr('Online/games.pgn',PGN)
        with self.assertRaisesRegex(ValueError,'Online'):
            server.historic_import_zip(path,chess.pgn,server.LUMBRA_FOLDER,before_year=None)
        local=path.with_name('Online Complete.pgn')
        local.write_text(PGN,encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'Online'):server.historic_local_import(local,True)
        self.assertEqual(server.library_query({})['total'],0)

    def test_lumbra_7z_stream_repeat_mixed_and_truncated(self):
        import subprocess,threading
        binary=server.lumbra_7z_binary()
        if not binary:self.skipTest('7-Zip indisponível')
        root=Path(self.temp.name)
        def pack(name,*files):
            archive=root/name
            subprocess.run([binary,'a',str(archive),*files],check=True,cwd=root,capture_output=True)
            return archive
        (root/'OTB.pgn').write_text(PGN,encoding='utf-8')
        (root/'Online.pgn').write_text(PGN.replace('Alice','Other'),encoding='utf-8')
        mixed=pack('mixed.7z','OTB.pgn','Online.pgn')
        valid=pack('games.7z','OTB.pgn')
        bad=root/'truncated.7z'
        bad.write_bytes(valid.read_bytes()[:25])
        with patch.object(server,'LUMBRA_STOP',threading.Event()),patch.object(server,'LUMBRA_STATE',dict(server.LUMBRA_STATE)):
            with self.assertRaisesRegex(ValueError,'Online'):server.lumbra_import_7z(mixed,chess.pgn)
            server.lumbra_run(bad,keep_source=True)
            self.assertEqual(server.lumbra_status()['phase'],'error')
            self.assertEqual(server.lumbra_status()['games'],0)
            self.assertEqual(server.lumbra_import_7z(valid,chess.pgn),(1,0))
            self.assertEqual(server.lumbra_import_7z(valid,chess.pgn),(0,0))
            self.assertTrue(valid.is_file())
            self.assertIn('CC BY-NC 4.0',server.library_game(1)['pgn'])

    def test_coverage_invalid_and_unknown_dates(self):
        from contextlib import closing
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        with closing(server.game_library_conn()) as c:
            with c:
                c.execute("INSERT INTO games(digest,folder,white,black,event,date,result,pgn) VALUES('legacy','Oficial · Lichess','A','B','?','????.??.??','*','')")
        server.catalogue_batch(chess.pgn,True)
        status=server.catalogue_status()
        self.assertEqual([status[k] for k in ('total','metadata','indexed','invalid')],[2,1,1,1])
        source=status['sources'][0]
        self.assertEqual((source['first'],source['last'],source['undated']),('2026.12.01','2026.12.01',1))

    def test_pace_index(self):
        self.assertEqual(server.library_pace({'TimeControl':'180+2'}),'blitz')
        self.assertEqual(server.library_pace({'TimeControl':'600+5'}),'rapid')
        self.assertEqual(server.library_pace({'TimeControl':'5400'}),'classical')
        self.assertEqual(server.library_pace({'TimeControl':'60'}),'bullet')
        self.assertEqual(server.library_pace({'TimeControl':'40/7200:3600'}),'unknown')
        from contextlib import closing
        with closing(server.game_library_conn()) as c:
            with c:
                c.execute('INSERT INTO games(digest,folder,white,black,event,date,result,pgn) VALUES(?,?,?,?,?,?,?,?)',('pace-test','Histórico · PGN','Alice','Bob','Fixture','2026.12.01','1-0',PGN.replace('[Result "1-0"]','[Result "1-0"]\n[TimeControl "600+5"]')))
        self.assertEqual(server.library_pace_batch(chess.pgn),1)
        self.assertEqual(server.library_pace_batch(chess.pgn),0)
        self.assertEqual(server.library_query({'pace':['rapid']})['total'],1)
        self.assertEqual(server.library_query({'pace':['blitz']})['total'],0)

    def test_fide_registry_import(self):
        path=Path(self.temp.name)/'list.xml'
        path.write_text('<playerslist><player><fideid>123456</fideid><name>Alice</name><country>BRA</country><title>FM</title><rating>2300</rating><rapid_rating>2200</rapid_rating><blitz_rating>2100</blitz_rating></player><player><fideid>999999</fideid><name>Bob</name></player></playerslist>')
        self.assertEqual(server.fide_registry_import(path,'2026-11'),2)
        self.assertEqual(server.fide_registry_import(path,'2026-12'),2)
        rows=server.fide_registry_profile('123456')['rows']
        self.assertEqual([x['month'] for x in rows],['2026-12','2026-11'])
        self.assertEqual(rows[0]['federation'],'BRA')
        self.assertEqual(rows[0]['standard'],2300)
        path.write_text('<playerslist/>')
        with self.assertRaises(ValueError):server.fide_registry_import(path,'2026-12')
        self.assertEqual(len(server.fide_registry_profile('123456')['rows']),2)

    def test_persistent_manual_month_queue(self):
        other='lichess_db_broadcast_2026-10.pgn.zst'
        server.broadcast_manual({'names':[NAME,other,NAME]})
        self.assertEqual(set(server.broadcast_queue_pending()),{NAME,other})
        self.assertFalse(server.broadcast_status()['enabled'])
        self.assertEqual(server.broadcast_status()['queue']['pending'],2)
        server.broadcast_queue_config({'action':'pause'})
        self.assertEqual(server.broadcast_queue_pending(),[])
        self.assertEqual(server.broadcast_status()['queue']['pending'],2)
        server.broadcast_queue_config({'action':'resume'})
        server.broadcast_queue_complete([NAME])
        self.assertEqual(server.broadcast_queue_pending(),[other])
        server.broadcast_queue_config({'action':'cancel'})
        self.assertEqual(server.broadcast_status()['queue']['pending'],0)
        server.broadcast_manual({'names':[other]})
        self.assertEqual(server.broadcast_queue_pending(),[other])

    def test_monthly_download_range_resume_and_fallback(self):
        import hashlib
        payload=b'abcdef'*100
        digest=hashlib.sha256(payload).hexdigest()
        cache=Path(self.temp.name)/'monthly-cache';cache.mkdir()
        path=cache/(NAME+'.'+digest+'.part')
        class Response(io.BytesIO):
            def __init__(self,data,status,headers):
                super().__init__(data);self.status=status;self.headers=headers
            def getcode(self):return self.status
        path.write_bytes(payload[:100])
        response=Response(payload[100:],206,{'Content-Range':f'bytes 100-{len(payload)-1}/{len(payload)}'})
        with patch.object(server,'broadcast_request',return_value=response) as request:
            self.assertEqual(server.broadcast_cached_download(NAME,digest).read_bytes(),payload)
            request.assert_called_once_with(NAME,100)
        with patch.object(server,'broadcast_request') as request:
            self.assertEqual(server.broadcast_cached_download(NAME,digest),path)
            request.assert_not_called()
        path.write_bytes(payload[:100])
        with patch.object(server,'broadcast_request',return_value=Response(payload,200,{'Content-Length':str(len(payload))})):
            self.assertEqual(server.broadcast_cached_download(NAME,digest).read_bytes(),payload)
        path.write_bytes(payload[:100])
        with patch.object(server,'broadcast_request',return_value=Response(payload[100:],206,{'Content-Range':f'bytes 99-{len(payload)-1}/{len(payload)}'})):
            with self.assertRaises(ValueError):server.broadcast_cached_download(NAME,digest)
        self.assertEqual(path.read_bytes(),payload[:100])

    def test_active_manual_download_pauses_and_resumes_from_partial(self):
        import hashlib
        import zstandard

        payload=zstandard.ZstdCompressor().compress(PGN.encode())
        digest=hashlib.sha256(payload).hexdigest()
        manifest=(digest+'  '+NAME+'\n').encode()
        split=40
        class Response(io.BytesIO):
            def __init__(self,data,status=200,headers=None):
                super().__init__(data)
                self.status=status
                self.headers=headers or {}
            def getcode(self):return self.status

        class InterruptingResponse(Response):
            def read(self,size):
                block=super().read(split)
                server.broadcast_config(False)  # The automatic control cannot stop a manual download.
                self.assert_running=server.BROADCAST_ACTIVE[1].is_set()
                server.broadcast_queue_config({'action':'pause'})
                return block

        server.broadcast_manual({'names':[NAME]})
        paused=InterruptingResponse(payload,headers={'Content-Length':str(len(payload))})
        with patch.object(server,'broadcast_request',side_effect=[Response(manifest),paused]):
            server.broadcast_sync({NAME})
        self.assertFalse(paused.assert_running)
        cache=Path(self.temp.name)/'monthly-cache'/(NAME+'.'+digest+'.part')
        self.assertEqual(cache.read_bytes(),payload[:split])
        state=server.broadcast_status()
        self.assertEqual((state['phase'],state['installed'],state['queue']['pending']),('paused',0,1))
        server.broadcast_manual({'names':[NAME]})
        self.assertTrue(server.broadcast_status()['queue']['paused'])
        server.broadcast_queue_config({'action':'resume'})
        resumed=Response(payload[split:],206,{'Content-Range':f'bytes {split}-{len(payload)-1}/{len(payload)}'})
        with patch.object(server,'broadcast_request',side_effect=[Response(manifest),resumed]) as request:
            server.broadcast_sync({NAME})
            request.assert_called_with(NAME,split)
        state=server.broadcast_status()
        self.assertEqual((state['phase'],state['installed'],state['games'],state['queue']['pending']),('done',1,1,0))
        self.assertFalse(cache.exists())

    def test_monthly_import_pause_preserves_verified_file_and_committed_games(self):
        import hashlib
        import zstandard
        from threading import Event
        from types import SimpleNamespace

        second=PGN.replace('[Round "1"]','[Round "2"]')
        payload=zstandard.ZstdCompressor().compress((PGN+'\n\n'+second).encode())
        digest=hashlib.sha256(payload).hexdigest()
        folder=Path(self.temp.name)/'monthly-cache'
        folder.mkdir()
        cache=folder/(NAME+'.'+digest+'.part')
        cache.write_bytes(payload)
        stop=Event()
        def read_first(stream):
            game=chess.pgn.read_game(stream)
            stop.set()
            return game

        with patch.object(server,'broadcast_request') as request:
            with self.assertRaises(InterruptedError):
                server.broadcast_import_file(NAME,digest,SimpleNamespace(read_game=read_first,StringExporter=chess.pgn.StringExporter),stop)
            self.assertEqual((server.broadcast_status()['installed'],server.broadcast_status()['games']),(0,1))
            self.assertEqual(cache.read_bytes(),payload)
            self.assertEqual(server.broadcast_import_file(NAME,digest,chess.pgn),(1,0))
            request.assert_not_called()
        self.assertEqual((server.broadcast_status()['installed'],server.broadcast_status()['games']),(1,2))
        self.assertFalse(cache.exists())

    def test_search_indexes_and_large_offset(self):
        from contextlib import closing
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        with closing(server.game_library_conn()) as c:
            server.library_search_indexes(c)
            server.library_search_indexes(c)
            names={r[1] for r in c.execute('PRAGMA index_list(games)')}
            self.assertTrue({'games_event_date','games_date_id','games_folder_date'}<=names)
        self.assertEqual(server.library_query({'event':['Fixture'],'year':['2026'],'sort':['recent']})['total'],1)
        self.assertEqual(server.library_query({'offset':['13000000']})['rows'],[])

    def test_historical_range_resume(self):
        import hashlib
        data=b'archive fixture'*100
        digest=hashlib.md5(data).hexdigest()
        dest=Path(self.temp.name)/'historical.zip'
        partial=dest.with_name(dest.name+'.'+digest+'.part')
        meta={'url':server.HIST_PACK_URL,'size':len(data),'md5':digest}
        class Response(io.BytesIO):
            def __init__(self,payload,code,headers):
                super().__init__(payload);self.code=code;self.headers=headers
            def getcode(self):return self.code
        partial.write_bytes(data[:30])
        server.HIST_STOP.clear()
        with patch.object(server,'library_require_space'),patch.object(server,'historic_open',return_value=Response(data[30:],206,{'Content-Range':f'bytes 30-{len(data)-1}/{len(data)}'})) as request:
            server.historic_download(meta,dest)
            request.assert_called_once_with(meta['url'],30)
        self.assertEqual(dest.read_bytes(),data)
        other=dest.with_name('other.zip')
        part=other.with_name(other.name+'.'+digest+'.part')
        part.write_bytes(data[:30])
        with patch.object(server,'library_require_space'),patch.object(server,'historic_open',return_value=Response(data[:50],200,{})):
            with self.assertRaises(ValueError):server.historic_download(meta,other)
        self.assertEqual(part.read_bytes(),data[:50])
        with patch.object(server,'library_require_space'),patch.object(server,'historic_open',return_value=Response(data[:10],200,{})):
            with self.assertRaises(ValueError):server.historic_download(meta,other)
        self.assertEqual(part.read_bytes(),data[:50])
        with patch.object(server,'library_require_space'),patch.object(server,'historic_open',return_value=Response(data,200,{})):
            server.historic_download(meta,other)
        self.assertEqual(other.read_bytes(),data)
        corrupt=dest.with_name('corrupt.zip')
        corrupt_part=corrupt.with_name(corrupt.name+'.'+digest+'.part')
        with patch.object(server,'library_require_space'),patch.object(server,'historic_open',return_value=Response(b'x'*len(data),200,{})):
            with self.assertRaisesRegex(ValueError,'MD5'):server.historic_download(meta,corrupt)
        self.assertFalse(corrupt_part.exists())
        self.assertFalse(corrupt.exists())
        self.assertEqual(dest.read_bytes(),data)

    def test_lumbra_direct_file_preserved(self):
        import time
        path=Path(self.temp.name)/'original.pgn'
        path.write_text(PGN,encoding='utf-8')
        original=path.read_bytes()
        with patch.object(server,'broadcast_parser',return_value=chess.pgn),patch.object(server,'LUMBRA_STATE',dict(server.LUMBRA_STATE,phase='idle')):
            with self.assertRaises(ValueError):server.lumbra_local_start({'accepted':False,'path':str(path)})
            self.assertTrue(server.lumbra_local_start({'accepted':True,'path':str(path)})['accepted'])
            deadline=time.monotonic()+10
            while time.monotonic()<deadline and server.lumbra_status()['phase']=='import':time.sleep(.05)
            self.assertEqual(server.lumbra_status()['phase'],'done')
            self.assertEqual(path.read_bytes(),original)
            self.assertEqual(server.library_query({'folder':[server.LUMBRA_FOLDER]})['total'],1)

    def test_discovery_incremental_counts_and_folder(self):
        from contextlib import closing
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        self.assertEqual(server.discovery_batch(),1)
        self.assertEqual(server.discovery_batch(),0)
        self.assertEqual(server.library_players({'q':['Alice']})['rows'][0]['games'],1)
        server.broadcast_import_stream(io.StringIO(PGN.replace('Fixture','Candidates')),None,None,chess.pgn,server.HIST_FOLDER)
        self.assertEqual(server.library_players({'q':['Alice']})['rows'][0]['games'],2)
        self.assertEqual(server.library_players({'q':['Alice'],'folder':[server.HIST_FOLDER]})['rows'][0]['games'],1)
        self.assertEqual(server.library_events({'year':['2026']})['complete'],True)
        self.assertEqual(server.library_events({'q':['Candidates']})['rows'][0]['games'],1)
        self.assertEqual(server.discovery_batch(),0)

    def test_integrity_and_compacted_export(self):
        from contextlib import closing
        import sqlite3
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        gid=server.library_query({})['rows'][0]['id']
        server.official_study_write({'id':gid,'pgn':PGN})
        server.library_audit_run()
        self.assertEqual(server.library_audit_status()['phase'],'done')
        self.assertGreater(server.library_audit_status()['page_bytes'],0)
        target=Path(self.temp.name)/'exports';target.mkdir()
        server.external_backup_run(target,True)
        state=server.external_backup_status()
        self.assertEqual(state['phase'],'done',state)
        with closing(sqlite3.connect(Path(state['path'])/'games.sqlite')) as c:
            self.assertEqual(c.execute('SELECT pgn FROM official_studies WHERE game_id=?',(gid,)).fetchone()[0],PGN)
            self.assertEqual(c.execute('PRAGMA quick_check').fetchone()[0],'ok')
        self.assertEqual(server.library_query({})['total'],1)
        self.assertEqual(server.official_study_read(gid)['pgn'],PGN)

    def test_filtered_pgn_export(self):
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        server.broadcast_import_stream(io.StringIO(PGN.replace('Fixture','Candidates').replace('2026.12.01','2025.03.02')),None,None,chess.pgn)
        out=io.BytesIO()
        result=server.library_query({'event':['Candidates'],'year':['2025'],'export_count':['1']},export=out)
        self.assertEqual(result['count'],1)
        self.assertEqual(result['bytes'],len(out.getvalue()))
        self.assertIn(b'Candidates',out.getvalue())
        self.assertNotIn(b'Fixture',out.getvalue())
        out=io.BytesIO()
        self.assertEqual(server.library_query({'distinct':['1'],'export_count':['1'],'export_offset':['1']},export=out)['count'],1)
        with self.assertRaises(ValueError):server.library_query({'export_count':['50001']},export=io.BytesIO())
        self.assertEqual(server.library_query({})['total'],2)

    def test_possible_duplicates_empty(self):
        self.assertEqual(server.catalogue_possible_duplicates()['rows'],[])

    def test_review_different_dates_preserves_studies(self):
        game=PGN.replace('Nc6 1-0','Nc6 3. Bb5 a6 4. Ba4 Nf6 5. O-O Be7 6. Re1 b5 1-0')
        for date in ('2026.12.01','2026.12.02','2026.??.??','2025.12.01'):
            record=game.replace('2026.12.01',date)
            self.assertEqual(server.broadcast_import_stream(io.StringIO(record),None,None,chess.pgn),(1,0))
        server.catalogue_batch(chess.pgn)
        study=game.replace('1. e4','1. e4 {Preparação}')
        server.official_study_write({'id':1,'pgn':study})
        groups=server.catalogue_possible_duplicates()['rows']
        self.assertEqual([r['n'] for r in groups],[3])
        detail=server.catalogue_duplicate_group({'signature':[groups[0]['signature']]})
        self.assertEqual({r['date'] for r in detail['rows']},{'2026.12.01','2026.12.02','2026.??.??'})
        self.assertEqual([r['id'] for r in detail['rows'] if r['annotated']],[1])
        self.assertEqual(server.official_study_read(1)['pgn'],study)
        self.assertEqual(server.catalogue_duplicates()['rows'],[])
        self.assertEqual(server.library_query({})['total'],4)

    def test_preparation_uses_only_selected_aliases(self):
        for name in ('José Silva','Silva, Jose','Jose Silva'):
            server.broadcast_import_stream(io.StringIO(PGN.replace('Alice',name)),None,None,chess.pgn)
        server.catalogue_batch(chess.pgn)
        profile=server.catalogue_player({'exact':['José Silva'],'player_alias':['Silva, Jose']})
        self.assertEqual(profile['results']['white']['wins'],2)
        self.assertEqual(set(profile['aliases']),{'José Silva','Silva, Jose'})
        with self.assertRaises(ValueError):
            server.catalogue_player({'exact':['José Silva'],'player_alias':['Bob']})

    def test_player_alias_variants_explicit(self):
        self.assertEqual(server.library_name_key('Carlsen, Magnus'),server.library_name_key('Magnus Carlsen'))
        self.assertEqual(server.library_name_key('José Silva'),server.library_name_key('Silva, Jose'))
        self.assertNotEqual(server.library_name_key('Magnus Carlsen'),server.library_name_key('Other Carlsen'))
        with self.assertRaises(ValueError):server.library_query({'player_exact':['Alice'],'player_alias':['Bob']})

    def test_player_preparation_by_color_and_year(self):
        one=PGN.replace('[Event "Fixture"]','[Event "Fixture"]\n[ECO "C20"]\n[Opening "King Pawn"]')
        two=one.replace('2026.12.01','2025.12.01').replace('[Result "1-0"]','[Result "0-1"]').replace('1-0','0-1')
        server.broadcast_import_stream(io.StringIO(one),None,None,chess.pgn)
        server.broadcast_import_stream(io.StringIO(two),None,None,chess.pgn)
        while server.catalogue_batch(chess.pgn):pass
        profile=server.catalogue_player({'exact':['Alice'],'color':['white'],'from':['2026'],'to':['2026']})
        self.assertEqual(profile['results']['white']['wins'],1)
        self.assertEqual(profile['results']['white']['losses'],0)
        self.assertEqual(profile['opponents'][0]['opponent'],'Bob')
        self.assertEqual(profile['repertoire'][0]['eco'],'C20')
        self.assertEqual(profile['repertoire'][0]['score'],100)
        self.assertEqual(server.catalogue_player({'exact':['Alice'],'from':['2025'],'to':['2025']})['results']['white']['losses'],1)

    def test_manifest(self):
        self.assertEqual(server.broadcast_manifest('a'*64+'  '+NAME), {NAME:'a'*64})
        with self.assertRaises(ValueError):
            server.broadcast_manifest('a'*64+'  ../../unsafe.pgn.zst')

    def test_import_dedup_and_study(self):
        self.assertEqual(server.broadcast_import_stream(io.StringIO(PGN), NAME, 'a'*64, chess.pgn), (1,0))
        self.assertEqual(server.broadcast_import_stream(io.StringIO(PGN), NAME, 'a'*64, chess.pgn), (0,0))
        row=server.library_query({'folder':['Oficial · Lichess']})['rows'][0]
        original=server.library_game(row['id'])['pgn']
        note=original.replace('1. e4', '1. e4 {Note}')
        self.assertTrue(server.official_study_write({'id':row['id'],'pgn':note})['saved'])
        self.assertEqual(server.official_study_read(row['id'])['pgn'],note)
        self.assertEqual(server.library_game(row['id'])['pgn'],original)
        self.assertEqual(server.broadcast_status()['installed'],1)
        self.assertEqual(server.broadcast_status()['games'],1)

    def test_historical_and_position(self):
        with patch.object(server,'broadcast_parser',return_value=chess.pgn):
            self.assertEqual(server.history_import({'pgn':PGN}),{'added':1,'rejected':0})
            self.assertEqual(server.history_import({'pgn':PGN}),{'added':0,'rejected':0})
            board=chess.Board()
            board.push_san('e4')
            board.push_san('e5')
            result=server.library_positions({'fen':board.fen(),'q':'Alice','cursor':0})
            self.assertEqual(result['scanned'],1)
            self.assertEqual(len(result['rows']),1)
            self.assertEqual(result['rows'][0]['ply'],2)
            self.assertEqual(result['rows'][0]['folder'],'Histórico · PGN')
            self.assertFalse(result['more'])
            self.assertEqual(server.library_positions({'fen':board.fen(),'cursor':result['cursor']})['rows'],[])

    def test_live_events(self):
        import json
        fixture={'tour':{'name':'Championship'},'rounds':[{'id':'abcdefgh','name':'Round 1','ongoing':True},{'id':'ijklmnop','name':'Round 2','finished':True}]}
        with patch.object(server,'live_request',return_value=json.dumps(fixture).encode()):
            self.assertEqual(server.live_events()['rows'],[{'id':'abcdefgh','event':'Championship','round':'Round 1'}])

    def test_live_round(self):
        with patch.object(server,'broadcast_parser',return_value=chess.pgn), patch.object(server,'live_request',return_value=PGN.encode()) as request:
            result=server.live_round('abcdefgh')
            self.assertEqual(result['rows'][0]['white'],'Alice')
            self.assertEqual(result['rows'][0]['result'],'1-0')
            self.assertEqual(request.call_args.args[0],'/api/broadcast/round/abcdefgh.pgn')
            with self.assertRaises(ValueError):
                server.live_round('../bad')

    def test_historic_zip_filters_and_attribution(self):
        import zipfile
        path=Path(self.temp.name)/'history.zip'
        old=PGN.replace('2026.12.01','1910.12.01')
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('all.pgn',old+'\n\n'+PGN)
        self.assertEqual(server.historic_import_zip(path,chess.pgn),(1,1))
        rows=server.library_query({'folder':[server.HIST_FOLDER]})['rows']
        self.assertEqual(len(rows),1)
        imported=server.library_game(rows[0]['id'])['pgn']
        self.assertIn('CC BY 4.0',imported)
        self.assertIn('4276523.v1',imported)
        self.assertEqual(server.historic_import_zip(path,chess.pgn),(0,1))
        self.assertTrue(server.official_study_write({'id':rows[0]['id'],'pgn':imported})['saved'])

    def test_historic_metadata(self):
        import json
        fixture={'license':{'name':'CC BY 4.0'},'files':[{'name':'all.pgn.zip','id':123,'size':1024,'computed_md5':'a'*32}]}
        with patch.object(server,'historic_open',return_value=io.BytesIO(json.dumps(fixture).encode())):
            self.assertEqual(server.historic_metadata()['md5'],'a'*32)
        fixture['license']={'name':'Unknown'}
        with patch.object(server,'historic_open',return_value=io.BytesIO(json.dumps(fixture).encode())):
            with self.assertRaises(ValueError):
                server.historic_metadata()

    def test_historic_api_fallback(self):
        import json
        fixture={'data':{'license':'CC BY 4.0','files':[{'name':'all.pgn.zip','id':123,'size':1024,'computed_md5':'a'*32}]}}
        with patch.object(server,'historic_open',side_effect=[OSError('old endpoint'),io.BytesIO(json.dumps(fixture).encode())]):
            self.assertEqual(server.historic_metadata()['md5'],'a'*32)
        self.assertFalse(server.historic_license_ok('CC BY-NC 4.0'))
        self.assertTrue(server.historic_license_ok({'url':'https://creativecommons.org/licenses/by/4.0/'}))

    def test_historic_null_license_pinned_release(self):
        import json
        fixture={'id':4276523,'doi':'10.6084/m9.figshare.4276523.v1','version':1,'license':{'value':None,'name':None,'url':None},'files':[{'name':'all.pgn.zip','id':6971717,'size':870891090,'computed_md5':'90bed9e33640e7eab354a40dfd1eddb8'}]}
        def read(_):return io.BytesIO(json.dumps(fixture).encode())
        with patch.object(server,'historic_open',side_effect=read):
            self.assertEqual(server.historic_metadata()['size'],870891090)
            fixture['files'][0]['computed_md5']='b'*32
            with self.assertRaises(ValueError):server.historic_metadata()
            fixture['files'][0]['computed_md5']='90bed9e33640e7eab354a40dfd1eddb8'
            fixture['license']={'name':'CC BY-NC 4.0'}
            with self.assertRaises(ValueError):server.historic_metadata()

    def test_historic_redirect_r2(self):
        import urllib.request
        req=urllib.request.Request('https://ndownloader.figshare.com/files/6971717')
        redirect=server.HistoricRedirect()
        dst='https://44c1cec316ec56bca76dfd65d2882b20.r2.cloudflarestorage.com/archive.zip'
        self.assertEqual(redirect.redirect_request(req,None,302,'',{},dst).full_url,dst)
        with self.assertRaises(ValueError):
            redirect.redirect_request(req,None,302,'',{},'https://unrelated.r2.cloudflarestorage.com/archive.zip')

    def test_game_round_field(self):
        with patch.object(server,'broadcast_parser',return_value=chess.pgn):
            pgn=PGN.replace('[Round "1"]','[Round "12.2"]')
            self.assertEqual(server.history_import({'pgn':pgn})['added'],1)
            self.assertEqual(server.library_query({})['rows'][0]['round'],server.library_round(pgn))
        self.assertEqual(server.library_round('[Round "4.2"]\n\n1. e4'),'4.2')
        self.assertEqual(server.library_round('1. e4'),'?')

    def test_shared_moves_preserve_source_pgn_and_studies(self):
        import chess
        from contextlib import closing
        game=chess.pgn.Game()
        game.headers.update({'Event':'Fixture','Site':'Test','Date':'2026.12.01','Round':'1','White':'Alice','Black':'Bob','Result':'1/2-1/2'})
        node=game
        for _ in range(25):
            for move in ('g1f3','g8f6','f3g1','f6g8'):
                node=node.add_variation(chess.Move.from_uci(move))
        pgn=game.accept(chess.pgn.StringExporter(headers=True,variations=False,comments=False))
        other=pgn.replace('[Site "Test"]','[Site "Other"]')
        self.assertEqual(server.broadcast_import_stream(io.StringIO(pgn),None,None,chess.pgn),(1,0))
        self.assertEqual(server.broadcast_import_stream(io.StringIO(other),None,None,chess.pgn,server.LUMBRA_FOLDER,attribution=(server.LUMBRA_SOURCE,server.LUMBRA_LICENSE)),(1,0))
        server.catalogue_batch(chess.pgn,False)
        originals={row['id']:server.library_game(row['id'])['pgn'] for row in server.library_query({})['rows']}
        gid=max(originals)
        server.official_study_write({'id':gid,'pgn':originals[gid]})
        server.discovery_batch()
        with closing(server.game_library_conn()) as c:
            before=server.discovery_status(c)
        self.assertEqual(server.catalogue_share_moves_batch(),2)
        self.assertEqual(server.catalogue_share_moves_batch(),0)
        with closing(server.game_library_conn()) as c:
            self.assertEqual(server.discovery_status(c),before)
        server.library_audit_run()
        self.assertEqual(server.library_audit_status()['phase'],'done')
        with closing(server.game_library_conn()) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM game_shared_moves').fetchone()[0],1)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM game_shared_pgn').fetchone()[0],2)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM games WHERE pgn='CAISSA_SHARED_PGN_V1'").fetchone()[0],2)
        self.assertEqual({i:server.library_game(i)['pgn'] for i in originals},originals)
        self.assertEqual(server.official_study_read(gid)['pgn'],originals[gid])
        grouped=server.library_query({'distinct':['1']})
        self.assertEqual(grouped['total'],1)
        self.assertEqual(grouped['rows'][0]['id'],gid)
        self.assertEqual(grouped['rows'][0]['duplicate_count'],2)
        out=io.BytesIO()
        self.assertEqual(server.library_query({'folder':[server.LUMBRA_FOLDER]},export=out)['count'],1)
        self.assertIn(b'CC BY-NC',out.getvalue())

    def test_display_duplicates(self):
        with patch.object(server,'broadcast_parser',return_value=chess.pgn):
            self.assertEqual(server.history_import({'pgn':PGN})['added'],1)
            self.assertEqual(server.history_import({'pgn':PGN.replace('[Site "Test"]','[Site "Other"]')})['added'],1)
            self.assertEqual(server.history_import({'pgn':PGN.replace('2026.12.01','2026.12.02')})['added'],1)
            server.catalogue_batch(chess.pgn,False)
            self.assertEqual(server.library_query({})['total'],3)
            self.assertEqual(server.library_query({'distinct':['1']})['total'],2)

    def test_lumbra_zip_progress_accumulates_across_members(self):
        import zipfile
        from threading import Event

        path=Path(self.temp.name)/'archive.ZIP'
        other=PGN.replace('[Round "1"]','[Round "2"]')
        invalid=PGN.split('1. e4')[0]+'*\n'
        with zipfile.ZipFile(path,'w') as archive:
            archive.writestr('first.pgn',PGN)
            archive.writestr('second.pgn',PGN+'\n\n'+other+'\n\n'+invalid)
        with patch.object(server,'LUMBRA_STATE',dict(server.LUMBRA_STATE,phase='idle')), patch.object(server,'LUMBRA_STOP',Event()):
            server.lumbra_run(path,keep_source=True)
            status=server.lumbra_status()
            self.assertEqual(status['phase'],'done')
            self.assertEqual((status['seen'],status['added'],status['rejected'],status['games']),(4,2,1,2))
            self.assertTrue(path.is_file())
            server.lumbra_run(path,keep_source=True)
            status=server.lumbra_status()
            self.assertEqual((status['seen'],status['added'],status['rejected'],status['games']),(4,0,1,2))

    def test_lumbra_large_import_session_and_license(self):
        old=PGN.replace('2026.12.01','2017.12.01')
        data=old.encode('utf-8')
        with patch.object(server,'LUMBRA_STATE',dict(server.LUMBRA_STATE,phase='idle')), patch.object(server,'LUMBRA_SESSION',None), patch.object(server,'LUMBRA_STOP',__import__('threading').Event()), patch.object(server,'broadcast_parser',return_value=chess.pgn):
            with self.assertRaises(ValueError):
                server.lumbra_begin({'accepted':False,'name':'games.pgn','size':len(data)})
            with patch.object(server,'lumbra_7z_binary',return_value=None),self.assertRaises(ValueError):
                server.lumbra_begin({'accepted':True,'name':'games.7z','size':len(data)})
            session=server.lumbra_begin({'accepted':True,'name':'games.pgn','size':len(data)})
            token=session['token']
            with self.assertRaises(ValueError):
                server.lumbra_chunk('bad',0,data)
            with self.assertRaises(ValueError):
                server.lumbra_chunk(token,2,data)
            with self.assertRaises(ValueError):
                server.lumbra_finish({'token':token})
            half=len(data)//2
            self.assertEqual(server.lumbra_chunk(token,0,data[:half])['offset'],half)
            self.assertEqual(server.lumbra_chunk(token,half,data[half:])['offset'],len(data))
            self.assertTrue(server.lumbra_finish({'token':token})['accepted'])
            import time
            deadline=time.monotonic()+10
            while time.monotonic()<deadline and server.lumbra_status()['phase']=='import':
                time.sleep(.02)
            status=server.lumbra_status()
            self.assertEqual(status['phase'],'done',status)
            self.assertEqual(status['games'],1)
            row=server.library_query({'folder':[server.LUMBRA_FOLDER]})['rows'][0]
            imported=server.library_game(row['id'])['pgn']
            self.assertIn('CC BY-NC 4.0',imported)
            self.assertIn('Michael Jansen',imported)
            self.assertFalse((Path(self.temp.name)/'lumbra-upload.pgn').exists())
            self.assertEqual(server.broadcast_import_stream(io.StringIO(old),None,None,chess.pgn,server.LUMBRA_FOLDER),(0,0))
            # A restricted copy must not suppress an independently licensed copy.
            self.assertEqual(server.broadcast_import_stream(io.StringIO(old),None,None,chess.pgn,server.HIST_FOLDER),(1,0))
            session=server.lumbra_begin({'accepted':True,'name':'games.pgn','size':len(data)})
            self.assertTrue(server.lumbra_pause()['accepted'])
            self.assertEqual(server.lumbra_status()['phase'],'paused')
            self.assertFalse((Path(self.temp.name)/'lumbra-upload.pgn').exists())

    def test_lumbra_resume_survives_restart_and_preserves_prefix(self):
        import hashlib,threading,time
        data=PGN.encode()
        name='OTB.pgn'
        args={'accepted':True,'name':name,'size':len(data)}
        with patch.object(server,'LUMBRA_STATE',dict(server.LUMBRA_STATE,phase='idle')),patch.object(server,'LUMBRA_SESSION',None),patch.object(server,'LUMBRA_STOP',threading.Event()),patch.object(server,'broadcast_parser',return_value=chess.pgn):
            first=server.lumbra_begin(args)
            half=len(data)//2
            server.lumbra_chunk(first['token'],0,data[:half])
            server.lumbra_pause()
            path=Path(self.temp.name)/'lumbra-upload.pgn'
            self.assertEqual(path.read_bytes(),data[:half])
            self.assertEqual(server.lumbra_status()['staged']['offset'],half)
            # Simulate process restart: only the disk state survives.
            server.LUMBRA_STATE.update(phase='idle',bytes=0)
            server.LUMBRA_SESSION=None
            with self.assertRaisesRegex(ValueError,'parcial preservado'):
                server.lumbra_begin(dict(args,name='different.pgn'))
            self.assertEqual(path.read_bytes(),data[:half])
            second=server.lumbra_begin(args)
            self.assertEqual(second['offset'],half)
            self.assertEqual(second['prefix_hashes'],[hashlib.sha256(data[:half]).hexdigest()])
            with self.assertRaises(ValueError):server.lumbra_chunk(first['token'],half,data[half:])
            server.lumbra_chunk(second['token'],half,data[half:])
            server.lumbra_finish({'token':second['token']})
            deadline=time.monotonic()+10
            while time.monotonic()<deadline and server.lumbra_status()['phase']=='import':time.sleep(.02)
            self.assertEqual(server.lumbra_status()['phase'],'done')
            self.assertEqual(server.lumbra_status()['games'],1)
            self.assertNotIn('staged',server.lumbra_status())
            self.assertFalse(path.exists())

    def test_lumbra_restart_requires_explicit_confirmation(self):
        import threading
        data=PGN.encode()
        args={'accepted':True,'name':'OTB.pgn','size':len(data)}
        with patch.object(server,'LUMBRA_STATE',dict(server.LUMBRA_STATE,phase='idle')),patch.object(server,'LUMBRA_SESSION',None),patch.object(server,'LUMBRA_STOP',threading.Event()):
            first=server.lumbra_begin(args)
            server.lumbra_chunk(first['token'],0,data[:10])
            server.lumbra_pause()
            self.assertEqual(server.lumbra_begin(dict(args,restart=True))['offset'],0)
            server.lumbra_pause()
            self.assertNotIn('staged',server.lumbra_status())

    def test_lumbra_all_rejected_is_not_success(self):
        import threading
        path=Path(self.temp.name)/'OTB.pgn'
        path.write_text(PGN.replace('Fixture','?'),encoding='utf-8')
        with patch.object(server,'LUMBRA_STATE',dict(server.LUMBRA_STATE,phase='idle')),patch.object(server,'LUMBRA_STOP',threading.Event()),patch.object(server,'broadcast_parser',return_value=chess.pgn):
            server.lumbra_run(path,keep_source=True)
            status=server.lumbra_status()
            self.assertEqual((status['phase'],status['seen'],status['added'],status['rejected']),('error',1,0,1))
            self.assertTrue(path.exists())
            path.write_text(PGN,encoding='utf-8')
            server.lumbra_run(path,keep_source=True)
            self.assertEqual(server.lumbra_status()['phase'],'done')
            server.lumbra_run(path,keep_source=True)
            self.assertEqual(server.lumbra_status()['phase'],'done')
            self.assertEqual(server.lumbra_status()['added'],0)

    def test_unidentified_event_is_excluded_from_new_tournament_imports(self):
        for event in ('?', '-', 'Unknown','Training game','Private game','Live Chess'):
            self.assertTrue(server.competition_exclusion({'Event':event,'Site':'?'}))
        self.assertFalse(server.competition_exclusion({'Event':'Candidates Tournament','Site':'?'}))
        self.assertEqual(server.broadcast_import_stream(io.StringIO(PGN.replace('Fixture','?')),None,None,chess.pgn),(0,1))
        self.assertEqual(server.library_query({'catalogue':['1']})['total'],0)

    def test_lumbra_complete_accepts_current_games(self):
        import zipfile
        path=Path(self.temp.name)/'complete.zip'
        with zipfile.ZipFile(path,'w') as z:z.writestr('games.pgn',PGN)
        with patch.object(server,'LUMBRA_STATE',dict(server.LUMBRA_STATE)),patch.object(server,'broadcast_parser',return_value=chess.pgn),patch.object(server,'LUMBRA_STOP',__import__('threading').Event()):
            server.lumbra_run(path)
            self.assertEqual(server.lumbra_status()['phase'],'done')
            self.assertEqual(server.library_query({'folder':[server.LUMBRA_FOLDER]})['total'],1)

    def test_remote_game_save(self):
        rows=[{'pgn':PGN,'result':'1-0'}]
        with patch.object(server,'live_round',return_value={'rows':rows}),patch.object(server,'broadcast_parser',return_value=chess.pgn):
            body={'round':'abcdefgh','index':0,'pgn':PGN}
            self.assertEqual(server.save_remote_game(body)['added'],1)
            self.assertEqual(server.save_remote_game(body)['added'],0)
            with self.assertRaises(ValueError):server.save_remote_game(dict(body,pgn='wrong'))

    def test_recent_round_queue_and_final_games(self):
        import json
        now=1800000000
        events={'tour':{'name':'World Championship'},'rounds':[{'id':'abcdefgh','ongoing':True},{'id':'ijklmnop','finished':True},{'id':'qrstuvwx','startsAt':now*1000}]}
        self.assertEqual(server.recent_discover(json.dumps(events).encode(),now),2)
        self.assertEqual({row['id'] for row in server.recent_due(now)},{'abcdefgh','ijklmnop'})
        complete=PGN.replace('2026.12.01','2026.12.09')
        unfinished=complete.replace('Alice','Carol').replace('[Result "1-0"]','[Result "*"]').replace('Nc6 1-0','Nc6 *')
        with patch.object(server,'live_request',return_value=(complete+'\n\n'+unfinished).encode()):
            rows={r['id']:r for r in server.recent_due(now)}
            self.assertEqual(server.recent_import_round(rows['abcdefgh'],chess.pgn,now),(1,1))
            self.assertEqual(server.recent_import_round(rows['ijklmnop'],chess.pgn,now),(0,1))
        self.assertEqual(server.recent_status()['pending'],1)
        self.assertEqual(server.recent_status()['rounds'],1)
        self.assertEqual([r['id'] for r in server.recent_due(now+60)],['abcdefgh'])
        events['rounds'][0].update(ongoing=False,finished=True)
        server.recent_discover(json.dumps(events).encode(),now+60)
        self.assertEqual(server.recent_due(now+60)[0]['finished'],1)
        self.assertEqual(server.broadcast_status()['games'],1)

    def test_recent_preferences_private_token(self):
        self.assertEqual(server.recent_preferences(),(True,''))
        with self.assertRaises(ValueError):
            server.recent_config({'enabled':True,'token':'bad!'})
        with patch.object(server,'RECENT_WAKE',__import__('threading').Event()):
            status=server.recent_config({'enabled':False,'token':'testtoken_12345'})
            self.assertFalse(status['enabled'])
            self.assertTrue(status['token_configured'])
            self.assertNotIn('testtoken_12345',str(status))
            self.assertEqual(server.recent_preferences(),(False,'testtoken_12345'))
            self.assertFalse(server.recent_config({'enabled':True,'token':''})['token_configured'])

    def test_catalogue_index_filters_and_repertoire(self):
        pgn=PGN.replace('[Result "1-0"]','[Result "1-0"]\n[WhiteElo "2550"]\n[BlackElo "2450"]\n[ECO "C20"]\n[Opening "King Pawn Game"]')
        server.broadcast_import_stream(io.StringIO(pgn),None,None,chess.pgn,server.HIST_FOLDER)
        self.assertEqual(server.catalogue_batch(chess.pgn,False),1)
        self.assertEqual(server.catalogue_batch(chess.pgn,True),1)
        self.assertEqual(server.catalogue_batch(chess.pgn,True),0)
        stats=server.catalogue_status()
        self.assertEqual((stats['metadata'],stats['indexed'],stats['total']),(1,1,1))
        filtered=server.library_query({'player':['ALICE'],'color':['white'],'eco':['C20'],'rating':['2400'],'from':['2026'],'to':['2026']})
        self.assertEqual(filtered['total'],1)
        self.assertEqual(server.library_query({'rating':['2500']})['total'],0)
        gid=filtered['rows'][0]['id']
        with patch.object(server,'broadcast_parser',return_value=chess.pgn):
            board=chess.Board()
            board.push_san('e4')
            exact=server.library_positions({'fen':board.fen(),'indexed':True})
            self.assertEqual((exact['rows'][0]['id'],exact['rows'][0]['ply']),(gid,1))
            self.assertTrue(exact['indexed'])
            pawns=server.library_positions({'fen':board.fen(),'mode':'pawns'})
            self.assertEqual(pawns['rows'][0]['id'],gid)
            material=server.library_positions({'fen':board.fen(),'mode':'material'})
            self.assertEqual(material['rows'][0]['ply'],0)
            self.assertEqual(server.catalogue_explorer({'fen':board.fen(),'name':'Alice','color':'white'})['moves'][0]['uci'],'e7e5')
            self.assertEqual(server.catalogue_explorer({'fen':board.fen(),'name':'Alice','color':'black'})['moves'],[])
            self.assertTrue(server.catalogue_watch({'fen':board.fen(),'label':'My opening','add':True})['saved'])
        player=server.catalogue_player({'name':['Alice']})
        self.assertEqual(player['results']['white']['wins'],1)
        self.assertEqual(player['years'][0]['rating'],2550)
        self.assertTrue(server.catalogue_collection({'id':gid,'name':'Favorites','add':True})['saved'])
        self.assertEqual(server.library_query({'collection':['Favorites']})['total'],1)
        self.assertEqual(server.catalogue_collections()['rows'][0]['games'],1)
        server.catalogue_collection({'id':gid,'name':'Favorites','add':False})
        self.assertEqual(server.library_query({'collection':['Favorites']})['total'],0)

    def test_position_search_filters_and_partial_index(self):
        event='World Championship Fixture'
        first=PGN.replace('[Event "Fixture"]',f'[Event "{event}"]')
        second=first.replace('[White "Alice"]','[White "Carol"]')
        third=first.replace('2026.12.01','2025.12.01').replace('[Round "1"]','[Round "2"]')
        server.broadcast_import_stream(io.StringIO('\n\n'.join([first,second,third])),None,None,chess.pgn)
        server.catalogue_batch(chess.pgn,True,1)
        board=chess.Board()
        board.push_san('e4')
        query={'fen':board.fen(),'event_text':'world fixture','year':'2026','round':'1'}
        with patch.object(chess.pgn,'read_game',wraps=chess.pgn.read_game) as read:
            matches=server.library_positions(query)
            self.assertEqual(read.call_count,1)
        self.assertEqual([(r['white'],r['ply'],r['round']) for r in matches['rows']],
                         [('Alice',1,'1'),('Carol',1,'1')])
        self.assertEqual(matches['scanned'],2)
        fast=server.library_positions({**query,'indexed':True})
        self.assertEqual([r['white'] for r in fast['rows']],['Alice'])
        self.assertEqual(server.library_positions({**query,'cursor':matches['cursor']})['rows'],[])
        self.assertEqual(server.library_positions({**query,'round':'2'})['rows'],[])

    def test_player_discovery_before_metadata_index(self):
        one=PGN.replace('[White "Alice"]','[White "Carlsen, Magnus"]')
        two=PGN.replace('[White "Alice"]','[White "Carlsen, Other"]')
        server.broadcast_import_stream(io.StringIO(one+'\n\n'+two),None,None,chess.pgn)
        rows=server.library_players({'q':['carlsen']})['rows']
        self.assertEqual({r['name'] for r in rows},{'Carlsen, Magnus','Carlsen, Other'})
        self.assertEqual(server.library_players({'q':['magnus carlsen']})['rows'][0]['name'],'Carlsen, Magnus')
        result=server.library_query({'player_exact':['Carlsen, Magnus']})
        self.assertEqual(result['total'],1)
        self.assertEqual(result['rows'][0]['white'],'Carlsen, Magnus')
        self.assertEqual(server.library_query({'player_exact':['Carlsen, Magnus'],'color':['black']})['total'],0)

    def test_player_opponent_outcome_sort_and_coverage(self):
        one=PGN.replace('[Black "Bob"]','[Black "José"]')
        two=PGN.replace('2026.12.01','2020.01.01').replace('[White "Alice"]','[White "José"]').replace('[Black "Bob"]','[Black "Alice"]')
        server.broadcast_import_stream(io.StringIO(one+'\n\n'+two),None,None,chess.pgn)
        self.assertEqual(server.library_players({'q':['jose']})['rows'][0]['name'],'José')
        query={'player_exact':['Alice'],'opponent':['jose']}
        self.assertEqual(server.library_query(query)['total'],2)
        self.assertEqual(server.library_query({**query,'outcome':['win']})['rows'][0]['white'],'Alice')
        self.assertEqual(server.library_query({**query,'outcome':['loss']})['rows'][0]['black'],'Alice')
        self.assertEqual(server.library_query({**query,'sort':['oldest']})['rows'][0]['date'],'2020.01.01')
        self.assertEqual(server.library_query({**query,'sort':['recent']})['rows'][0]['date'],'2026.12.01')
        self.assertEqual(sum(r['games'] for r in server.catalogue_status()['sources']),2)

    def test_fide_identity_preserves_homonyms(self):
        one=PGN.replace('[White "Alice"]','[White "Same Name"]\n[WhiteFideId "123456"]')
        two=PGN.replace('[White "Alice"]','[White "Same Name"]\n[WhiteFideId "654321"]').replace('2026.12.01','2025.12.01')
        three=PGN.replace('[White "Alice"]','[White "Alias, Player"]\n[WhiteFideId "123456"]').replace('2026.12.01','2024.12.01')
        server.broadcast_import_stream(io.StringIO(one+'\n\n'+two+'\n\n'+three),None,None,chess.pgn)
        self.assertEqual(server.library_fide_batch(chess.pgn),3)
        self.assertEqual(server.library_fide_batch(chess.pgn),0)
        rows=server.library_fide_players({'q':['Same Name']})['rows']
        self.assertEqual({r['id'] for r in rows},{'123456','654321'})
        self.assertEqual(server.library_query({'fide':['123456']})['total'],2)
        self.assertEqual(server.library_query({'fide':['654321']})['total'],1)
        self.assertEqual(server.library_fide_players({'q':['123456']})['rows'][0]['games'],2)
        profile=server.catalogue_player({'fide':['123456']})
        self.assertEqual(profile['results']['white']['wins'],2)
        self.assertEqual(set(profile['aliases']),{'Same Name','Alias, Player'})
        with patch.object(server,'broadcast_parser',return_value=chess.pgn):
            board=chess.Board()
            board.push_san('e4')
            self.assertEqual(len(server.library_positions({'fen':board.fen(),'fide':'654321'})['rows']),1)

    def test_checkpoint_and_study_filter(self):
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        gid=server.library_query({})['rows'][0]['id']
        scores=[{'lines':[{'type':'cp','score':20,'depth':18,'pv':['e2e4']}]}]
        self.assertEqual(server.library_query({'study':['unreviewed']})['total'],1)
        with patch.object(server,'broadcast_parser',return_value=chess.pgn),patch.object(server,'catalogue_analysis_identity',return_value='engine-one'):
            self.assertTrue(server.catalogue_checkpoint_save({'id':gid,'depth':18,'scores':scores})['saved'])
            self.assertEqual(server.catalogue_checkpoint_read(gid),{'depth':18,'scores':scores})
            with self.assertRaises(ValueError):server.catalogue_checkpoint_save({'id':gid,'depth':18,'scores':scores*6})
        with patch.object(server,'catalogue_analysis_identity',return_value='engine-two'):
            self.assertIsNone(server.catalogue_checkpoint_read(gid)['scores'])
        server.official_study_write({'id':gid,'pgn':PGN})
        self.assertEqual(server.library_query({'study':['annotated']})['total'],1)
        self.assertEqual(server.library_query({'study':['unreviewed']})['total'],0)

    def test_catalogue_saved_analysis_and_backup(self):
        import json
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        row=server.library_query({})['rows'][0]
        gid=row['id']
        scores=[{'lines':[{'type':'cp','score':10,'depth':18,'pv':[]}]} for _ in range(5)]
        with patch.object(server,'broadcast_parser',return_value=chess.pgn),patch.object(server,'catalogue_analysis_identity',return_value='engine-one'):
            self.assertTrue(server.catalogue_analysis_save({'id':gid,'scores':scores})['saved'])
            self.assertEqual(server.catalogue_analysis_read(gid)['scores'],scores)
            self.assertTrue(server.catalogue_analysis_read(gid)['compatible'])
            with self.assertRaises(ValueError):
                server.catalogue_analysis_save({'id':gid,'scores':scores[:-1]})
        with patch.object(server,'catalogue_analysis_identity',return_value='engine-two'):
            self.assertFalse(server.catalogue_analysis_read(gid)['compatible'])
        server.official_study_write({'id':gid,'pgn':PGN})
        server.catalogue_collection({'id':gid,'name':'Favorites','add':True})
        backup=server.catalogue_backup()
        payload=json.loads(Path(backup['path']).read_text())
        self.assertEqual(len(payload['studies']),1)
        self.assertEqual(len(payload['collections']),1)
        self.assertEqual(len(payload['analyses']),1)
        self.assertNotIn('token',payload)

    def test_catalogue_cross_source_duplicates_are_not_deleted(self):
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        server.broadcast_import_stream(io.StringIO(PGN.replace('Fixture','Other source')),None,None,chess.pgn,server.HIST_FOLDER)
        server.catalogue_batch(chess.pgn,False)
        server.broadcast_import_stream(io.StringIO(PGN.replace('2026.12.01','2026.12.02')),None,None,chess.pgn)
        server.catalogue_batch(chess.pgn,False)
        groups=server.catalogue_duplicates()['rows']
        self.assertEqual(len(groups),1)
        group=groups[0]
        self.assertEqual(group['n'],2)
        detail=server.catalogue_duplicate_group({'signature':[group['signature']],'date':[group['date']]})
        self.assertEqual(len(detail['rows']),2)
        self.assertEqual(len({r['id'] for r in detail['rows']}),2)
        self.assertEqual(server.library_query({})['total'],3)

    def test_catalogue_coverage_and_batch_exercises(self):
        pgn=PGN.replace('Fixture','World Chess Championship')
        server.broadcast_import_stream(io.StringIO(pgn),None,None,chess.pgn)
        server.catalogue_batch(chess.pgn,False)
        self.assertEqual(server.catalogue_coverage()['rows'][0]['category'],'Mundiais')
        gid=server.library_query({})['rows'][0]['id']
        scores=[{'lines':[{'type':'cp','score':200,'depth':18,'pv':['e2e4']},{'type':'cp','score':-200,'depth':18,'pv':['d2d4']}]}]+[{'lines':[{'type':'cp','score':10,'depth':18,'pv':[]}]} for _ in range(4)]
        with patch.object(server,'broadcast_parser',return_value=chess.pgn),patch.object(server,'catalogue_analysis_identity',return_value='engine'):
            server.catalogue_analysis_save({'id':gid,'scores':scores})
            result=server.catalogue_exercises()
            self.assertEqual(len(result['rows']),1)
            self.assertEqual(result['rows'][0]['solution'],['e2e4'])

    def test_notebook_restore_never_overwrites_current_notes(self):
        doc='game:'+'b'*64
        general={'doc':doc,'slot':'general','title':'Partida importada','label':'Comentário','body':'original','revision':0}
        slot='p:0:8/4k3/8/8/8/8/4K3/8 w - - 0 1'
        server.review_note_write(general)
        server.review_note_write({**general,'slot':slot,'body':'posição'})
        backup=server.catalogue_backup()
        server.review_note_write({**general,'revision':1,'body':'novo'})
        from contextlib import closing
        with closing(server.game_library_conn()) as c,c:c.execute('DELETE FROM review_notes WHERE slot=?',(slot,))
        with patch.object(server,'broadcast_parser',return_value=chess.pgn):
            result=server.catalogue_restore({'name':Path(backup['path']).name,'confirm':True})
        self.assertEqual(result['review_notes'],1)
        self.assertEqual(server.review_notes_read({'doc':[doc],'slot':['general']})['body'],'novo')
        self.assertEqual(server.review_notes_read({'doc':[doc],'slot':[slot]})['body'],'posição')

    def test_catalogue_restore_preserves_current_study(self):
        import sqlite3
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        gid=server.library_query({})['rows'][0]['id']
        server.official_study_write({'id':gid,'pgn':PGN})
        server.catalogue_collection({'id':gid,'name':'Favorites','add':True})
        backup=server.catalogue_backup()
        current=PGN.replace('1. e4','1. e4 {New note}')
        server.official_study_write({'id':gid,'pgn':current})
        server.catalogue_collection({'id':gid,'name':'Favorites','add':False})
        with patch.object(server,'broadcast_parser',return_value=chess.pgn):
            result=server.catalogue_restore({'name':Path(backup['path']).name,'confirm':True})
        self.assertEqual(result['collections'],1)
        self.assertEqual(result['studies'],0)
        self.assertEqual(server.official_study_read(gid)['pgn'],current)
        with self.assertRaises(ValueError):
            server.catalogue_restore({'name':'../games.sqlite','confirm':True})
        with server.game_library_conn() as c:
            self.assertEqual(c.execute('PRAGMA journal_mode').fetchone()[0],'wal')
            c.execute('DELETE FROM official_studies')
            c.execute('DELETE FROM catalogue_collections')
            c.execute('DELETE FROM games')
        with patch.object(server,'broadcast_parser',return_value=chess.pgn):
            result=server.catalogue_restore({'name':Path(backup['path']).name,'confirm':True})
        self.assertEqual(result['games'],1)
        self.assertEqual(result['studies'],1)
        self.assertEqual(server.library_query({})['total'],1)

    def test_event_and_calendar_filters_without_index(self):
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        second=PGN.replace('Fixture','Candidates').replace('2026.12.01','2025.03.02').replace('[Round "1"]','[Round "7"]')
        server.broadcast_import_stream(io.StringIO(second),None,None,chess.pgn)
        self.assertEqual(server.library_events({'q':['Can']})['rows'],[{'event':'Candidates','year':'2025','games':1}])
        self.assertEqual(server.library_events({'year':['2026']})['rows'][0]['event'],'Fixture')
        self.assertEqual(server.library_query({'event':['Candidates'],'year':['2025'],'round':['7'],'month':['2025-03'],'player_exact':['Alice']})['total'],1)
        self.assertEqual(server.library_query({'event':['Candidates'],'year':['2026']})['total'],0)
        self.assertEqual(server.library_query({'event_text':['Candidates']})['total'],1)
        with self.assertRaises(ValueError):server.library_query({'month':['2025-13']})

    def test_storage_reserve_persists_and_blocks_import(self):
        from collections import namedtuple
        Usage=namedtuple('Usage','total used free')
        self.assertEqual(server.library_reserve(),0)
        server.library_storage_config({'reserve_gib':20})
        self.assertEqual(server.library_reserve(),20)
        with patch.object(server.shutil,'disk_usage',return_value=Usage(30*1024**3,15*1024**3,15*1024**3)):
            with self.assertRaises(ValueError):server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
            self.assertEqual(server.library_query({})['total'],0)
            server.library_storage_config({'reserve_gib':0})
            self.assertEqual(server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn),(1,0))
        with self.assertRaises(ValueError):server.library_storage_config({'reserve_gib':True})

    def test_offline_library_transfer(self):
        from contextlib import closing
        root=Path(self.temp.name)
        dest=root/'external';dest.mkdir()
        with patch.object(server,'GAME_LIBRARY_OVERRIDE',None):
            server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
            gid=server.library_query({})['rows'][0]['id']
            server.official_study_write({'id':gid,'pgn':PGN})
            server.library_move_request({'directory':str(dest),'confirm':True})
            self.assertEqual(server.library_move_status()['phase'],'pending')
            result=server.apply_library_move()
            self.assertEqual(result['phase'],'done',result)
            self.assertTrue((root/'games.sqlite').exists())
            self.assertTrue(Path(result['path']).is_file())
            self.assertEqual(server.official_study_read(gid)['pgn'],PGN)
            self.assertEqual(server.library_query({})['total'],1)
            self.assertEqual(server.game_library_path(),Path(result['path']))
            self.assertEqual(server.apply_library_move()['phase'],'done')

    def test_resume_skips_committed_games_and_rolls_back_cursor_with_batch(self):
        import threading
        from contextlib import closing
        from types import SimpleNamespace
        from sqlite3 import IntegrityError
        from unittest.mock import Mock
        stop=threading.Event()
        records='\n\n'.join(PGN.replace('Alice',str(i)) for i in range(101))
        key='monthly-v1:'+NAME+':'+'a'*64
        def read(stream):
            g=chess.pgn.read_game(stream)
            if g and g.headers['White']=='99':stop.set()
            return g
        options=dict(filename=NAME,digest='a'*64,resume_key=key)
        parser=SimpleNamespace(read_game=read,StringExporter=chess.pgn.StringExporter)
        with self.assertRaises(InterruptedError):
            server.broadcast_import_stream(io.StringIO(records),pgn_module=parser,stop=stop,**options)
        with closing(server.game_library_conn()) as c:
            self.assertEqual(c.execute('SELECT seen FROM import_resume').fetchone()[0],100)
            c.execute("CREATE TRIGGER fail_import BEFORE INSERT ON import_resume BEGIN SELECT RAISE(ABORT,'fixture'); END")
        with self.assertRaises(IntegrityError):
            server.broadcast_import_stream(io.StringIO(records),pgn_module=chess.pgn,**options)
        with closing(server.game_library_conn()) as c:
            self.assertEqual(server.library_count(c),100)
            self.assertEqual(c.execute('SELECT seen FROM import_resume').fetchone()[0],100)
            c.execute('DROP TRIGGER fail_import')
        parser.read_game=Mock(wraps=chess.pgn.read_game)
        self.assertEqual(server.broadcast_import_stream(io.StringIO(records),pgn_module=parser,**options),(1,0))
        self.assertEqual(parser.read_game.call_count,2)  # remaining PGN and EOF
        with closing(server.game_library_conn()) as c:
            self.assertEqual(server.library_count(c),101)
            self.assertIsNone(c.execute('SELECT * FROM import_resume').fetchone())
            self.assertEqual(c.execute('SELECT sha FROM broadcast_archives').fetchone()[0],'a'*64)

    def test_figshare_resume_uses_member_identity_and_counts_rejections(self):
        from types import SimpleNamespace
        from threading import Event
        from zipfile import ZipFile
        path=Path(self.temp.name)/'fixture.zip'
        first=PGN.replace('2026.','2000.')
        second=first.replace('Alice','Carlos')
        with ZipFile(path,'w') as z:
            z.writestr('one.pgn',PGN+'\n\n'+first)
            z.writestr('two.pgn',second)
        stop=Event()
        def report(n,added,rejected):
            if n==2:stop.set()
        with self.assertRaises(InterruptedError):
            server.historic_import_zip(path,chess.pgn,stop=stop,progress=report,resume_prefix='zip-a')
        parsed=[]
        def read(stream):
            g=chess.pgn.read_game(stream)
            if g:parsed.append(g.headers['White'])
            return g
        parser=SimpleNamespace(read_game=read,StringExporter=chess.pgn.StringExporter)
        self.assertEqual(server.historic_import_zip(path,parser,resume_prefix='zip-a'),(1,1))
        self.assertEqual(parsed,['Carlos'])
        parsed.clear()
        self.assertEqual(server.historic_import_zip(path,parser,resume_prefix='zip-b'),(0,1))
        self.assertEqual(parsed,['Alice','Alice','Carlos'])

    def test_indexed_totals_scope_pagination_and_grouping(self):
        from contextlib import closing
        with closing(server.game_library_conn()) as c:server.library_search_indexes(c)
        own={'folder':'Anotações','games':[{'pgn':PGN,'white':'Alice','date':'2030.01.01'}]}
        self.assertEqual(server.library_insert(own),dict(added=1,total=1))
        self.assertEqual(server.library_insert(own),dict(added=0,total=1))
        for folder in server.CAT_FOLDERS[:3]:
            pgn=PGN.replace('Fixture',folder)
            self.assertEqual(server.broadcast_import_stream(io.StringIO(pgn),None,None,chess.pgn,folder),(1,0))
        q={'catalogue':['1'],'sort':['recent'],'limit':['1']}
        ids=[server.library_query({**q,'offset':[str(i)]})['rows'][0]['id'] for i in range(3)]
        self.assertEqual(ids,[4,3,2])
        self.assertEqual(server.library_query({**q,'sort':['oldest']})['rows'][0]['id'],2)
        self.assertEqual(server.library_query(q)['total'],3)
        self.assertEqual(server.library_query({})['total'],4)
        self.assertNotIn('Anotações',server.library_query(q)['folders'])
        self.assertEqual(server.catalogue_batch(chess.pgn),3)
        server.official_study_write({'id':3,'pgn':PGN})
        grouped=server.library_query({**q,'distinct':['1']})
        self.assertEqual((grouped['total'],grouped['rows'][0]['id'],grouped['rows'][0]['duplicate_count']),(1,3,3))
        with closing(server.game_library_conn()) as c:
            self.assertFalse(server.catalogue_pending(c,'catalogue_meta',True))
            c.execute('DELETE FROM catalogue_meta WHERE game_id=2')
            self.assertTrue(server.catalogue_pending(c,'catalogue_meta',True))
            c.rollback()
            c.execute('DELETE FROM games WHERE id=2')
            self.assertEqual(server.library_count(c,scoped=True),2)
            c.rollback()
            with c:c.execute("UPDATE games SET date='????.??.??' WHERE id=2")
        self.assertEqual(server.library_query({**q,'distinct':['1']})['total'],2)
        status=server.catalogue_status()
        self.assertEqual(status['total'],3)
        self.assertEqual(sum(x['undated'] for x in status['sources']),1)
        self.assertIsNone(next(x['first'] for x in status['sources'] if x['undated']))

    def test_move_preserves_analysis_and_rejects_wrong_disk(self):
        import shutil,sqlite3
        from contextlib import closing
        root=Path(self.temp.name)
        dest=root/'other';dest.mkdir()
        state={'rating':1540,'history':[],'preferences':{'theme':'Medieval HD'}}
        scores=[{'lines':[{'type':'cp','score':8,'depth':17,'pv':[]}]} for _ in range(5)]
        note=PGN.replace('1. e4','1. e4 {centro}')
        with patch.object(server,'PROFILE',root/'profile.sqlite'),patch.object(server,'GAME_LIBRARY_OVERRIDE',None),patch.object(server,'catalogue_analysis_identity',return_value='engine-one'):
            server.profile_write({'revision':0,'state':state})
            server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
            server.official_study_write({'id':1,'pgn':note})
            server.catalogue_collection({'id':1,'name':'Estudar','add':True})
            server.catalogue_analysis_save({'id':1,'scores':scores})
            server.catalogue_checkpoint_save({'id':1,'depth':17,'scores':scores[:2]})
            with closing(server.game_library_conn()) as c:server.library_search_indexes(c)
            body={'directory':str(dest),'confirm':True}
            with patch.object(server.shutil,'disk_usage',return_value=shutil._ntuple_diskusage(1,1,0)):
                with self.assertRaises(ValueError):server.library_move_request(body)
            server.library_move_request(body)
            result=server.apply_library_move()
            self.assertEqual(result['phase'],'done',result)
            self.assertEqual(result['verified']['catalogue_analyses'],1)
            target=Path(result['path'])
            detached=target.with_name('detached.sqlite')
            target.rename(detached)
            with self.assertRaises(ValueError):server.load_library_location()
            with self.assertRaises(sqlite3.OperationalError):server.game_library_conn()
            self.assertFalse(target.exists())
            shutil.copyfile(root/'games.sqlite',target)
            with self.assertRaises(ValueError):server.load_library_location()
            with self.assertRaises(ValueError):server.game_library_conn()
            target.unlink()
            detached.rename(target)
            server.load_library_location()
            self.assertEqual(server.profile_read()['state'],state)
            self.assertEqual(server.official_study_read(1)['pgn'],note)
            self.assertEqual(server.catalogue_analysis_read(1)['scores'],scores)
            self.assertEqual(server.catalogue_checkpoint_read(1)['scores'],scores[:2])
            self.assertEqual(server.library_query({'collection':['Estudar']})['total'],1)
            pointer=root/'library-location.json'
            prior=pointer.read_bytes()
            server.library_move_request(body)
            with patch.object(server,'load_library_location',side_effect=OSError('disconnect')):
                self.assertEqual(server.apply_library_move()['phase'],'error')
            self.assertEqual(pointer.read_bytes(),prior)
            server.load_library_location()
            self.assertEqual(server.game_library_path(),target)

    def test_move_refuses_missing_shared_pgn(self):
        from contextlib import closing
        root=Path(self.temp.name)
        server.broadcast_import_stream(io.StringIO(PGN),None,None,chess.pgn)
        with closing(server.game_library_conn()) as c:
            with c:c.execute("UPDATE games SET pgn='CAISSA_SHARED_PGN_V1'")
        server.library_move_request({'directory':str(root),'confirm':True})
        self.assertEqual(server.apply_library_move()['phase'],'error')
        self.assertFalse((root/'library-location.json').exists())
        self.assertTrue((root/'games.sqlite').exists())

    def test_tablebase_fallback(self):
        with patch.object(server,'study_tablebase',side_effect=[ValueError('missing'),{'source':'online'}]) as probe:
            self.assertEqual(server.study_tablebase_auto('fen'),{'source':'online'})
            self.assertEqual([call.args for call in probe.call_args_list],[('fen',False),('fen',True)])

if __name__=='__main__':
    unittest.main()
