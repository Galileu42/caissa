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

    def test_tablebase_fallback(self):
        with patch.object(server,'study_tablebase',side_effect=[ValueError('missing'),{'source':'online'}]) as probe:
            self.assertEqual(server.study_tablebase_auto('fen'),{'source':'online'})
            self.assertEqual([call.args for call in probe.call_args_list],[('fen',False),('fen',True)])

if __name__=='__main__':
    unittest.main()
