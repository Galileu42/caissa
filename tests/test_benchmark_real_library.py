from contextlib import closing
import importlib.util
import sqlite3
import tempfile
import unittest
from pathlib import Path
from scripts.benchmark_real_library import benchmark

class RealLibraryAudit(unittest.TestCase):
    def test_read_only_and_sample(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/'games.sqlite'
            with closing(sqlite3.connect(p)) as c, c:
                c.execute('CREATE TABLE games(id INTEGER PRIMARY KEY,date TEXT,white TEXT,black TEXT,folder TEXT,pgn TEXT)')
                c.execute('CREATE TABLE game_shared_pgn(game_id INTEGER,key TEXT,header TEXT)')
                c.execute('CREATE TABLE game_shared_moves(key TEXT,body TEXT)')
                c.executemany('INSERT INTO games VALUES(?,?,?,?,?,?)',[(1,'2020.01.01','A','B','test','1. e4 e5 *'),(2,'2020.01.01','A','B','test','CAISSA_SHARED_PGN_V1'),(3,'2020.01.01','A','B','test',''),(4,'2020.01.01','A','B','test','CAISSA_SHARED_PGN_V1')])
                c.execute("INSERT INTO game_shared_pgn VALUES(2,'x','')")
                c.execute("INSERT INTO game_shared_moves VALUES('x','1. d4 d5 *')")
            data=p.read_bytes()
            report=benchmark(p,'A',0,True)
            self.assertEqual(report['games'],4)
            self.assertTrue(report['quick_check_ok'])
            self.assertEqual(p.read_bytes(),data)
            if importlib.util.find_spec('chess'):
                sample=benchmark(p,verify_sample=4)['pgn_sample']
                self.assertEqual(sample['checked'],4)
                self.assertEqual(sample['legal_nonempty'],2)
                self.assertEqual(sample['empty'],1)
                self.assertEqual(sample['missing_shared'],1)
                self.assertEqual(p.read_bytes(),data)
if __name__=='__main__':
    unittest.main()
