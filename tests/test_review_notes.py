"""Notebook persistence, independent positions, optimistic revisions and backups."""
import json
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import server

class NotebookTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.override=patch.object(server,'DATA',Path(self.temp.name))
        self.override.start()
        self.addCleanup(self.override.stop)
        self.doc='library:'+'a'*64
        self.slot='p:1:rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1'
        with closing(server.game_library_conn()) as c, c:
            c.execute("INSERT INTO games(digest,folder,white,black,event,date,result,pgn) VALUES(?,?,?,?,?,?,?,?)",('a'*64,'Histórico · PGN','A','B','Fixture','2024.01.01','*','1. e4 *'))
    def note(self,slot='general',body='texto',revision=0,doc=None):
        return {'doc':doc or self.doc,'slot':slot,'title':'A × B','label':'Observação','body':body,'revision':revision}
    def read(self,slot='general'):
        return server.review_notes_read({'doc':[self.doc],'slot':[slot]})
    def test_independent_notes_conflict_filters_and_backup(self):
        text='Estratégia e profilaxia.\n'*3000
        self.assertTrue(server.review_note_write(self.note(body=text))['saved'])
        self.assertTrue(server.review_note_write(self.note(slot=self.slot,body='e4'))['saved'])
        self.assertEqual(self.read()['body'],text)
        self.assertEqual(self.read(self.slot)['body'],'e4')
        self.assertTrue(server.review_note_write(self.note(body='stale'))['conflict'])
        self.assertEqual(self.read()['body'],text)
        for distinct in ('0','1'):
            q={'catalogue':['1'],'study':['annotated'],'distinct':[distinct]}
            self.assertEqual(server.library_query(q)['total'],1)
            self.assertTrue(server.library_query(q)['rows'][0]['annotated'])
        self.assertEqual(server.library_query({'study':['unreviewed']})['total'],0)
        snap=server.catalogue_backup()
        records=json.loads(Path(snap['path']).read_text())['review_notes']
        self.assertEqual(len(records),2)
        self.assertIn(text,[x['body'] for x in records])
        self.assertEqual(len(server.review_notes_read({'doc':[self.doc],'export':['1']})['rows']),2)
        self.assertTrue(server.review_note_write(self.note(body='',revision=1))['saved'])
        self.assertEqual(self.read()['body'],'')
        self.assertEqual(self.read()['revision'],2)
        self.assertEqual(len(server.review_notes_read({'doc':[self.doc]})['rows']),1)
        self.assertEqual(server.library_game(1)['pgn'],'1. e4 *')
    def test_limits(self):
        for body in (self.note(body='x'*100001),self.note(slot=self.slot,body='x'*50001),self.note(doc='../../bad'),self.note(slot='unknown'),self.note(revision=-1),self.note(body='\x00')):
            with self.assertRaises(ValueError):server.review_note_write(body)

if __name__=='__main__':unittest.main()
