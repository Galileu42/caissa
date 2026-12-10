"""Live, bounded library source verification; does not modify the user database."""
import json
import sys
import tempfile
from pathlib import Path
from contextlib import closing

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
import chess.pgn

def main():
    results={}
    with tempfile.TemporaryDirectory(prefix='caissa-live-source-') as tmp:
        server.DATA=Path(tmp)
        try:
            meta=server.historic_metadata()
            results['figshare_metadata']={'ok':True,'bytes':meta['size'],'md5':meta['md5']}
            try:
                with server.historic_open(meta['url']) as response:header=response.read(4)
                assert header==b'PK\x03\x04',repr(header)
                results['figshare_download_start']={'ok':True,'zip_header':True}
            except Exception as exc:
                results['figshare_download_start']={'ok':False,'error':str(exc)}
                import urllib.request
                from urllib.parse import urlsplit
                class Trace(server.HistoricRedirect):
                    def redirect_request(self,req,fp,code,msg,headers,newurl):
                        u=urlsplit(newurl)
                        print('Redirect target:',u.scheme,u.hostname,u.port,flush=True)
                        return super().redirect_request(req,fp,code,msg,headers,newurl)
                for url in (meta['url'],'https://figshare.com/ndownloader/files/6971717','https://api.figshare.com/v2/file/download/6971717'):
                    try:
                        with urllib.request.build_opener(Trace()).open(urllib.request.Request(url,headers={'Range':'bytes=0-3','User-Agent':'CAISSA'}),timeout=20) as response:
                            print('Archive probe:',url,response.status,repr(response.read(4)),flush=True)
                    except Exception as error:print('Archive probe:',url,str(error),flush=True)
        except Exception as exc:
            results['figshare_metadata']={'ok':False,'error':str(exc)}
            for endpoint in (server.HIST_ARTICLE,server.HIST_LEGACY_ARTICLE):
                try:
                    with server.historic_open(endpoint) as response:public=json.loads(response.read(512*1024))
                    if isinstance(public.get('data'),dict):public=public['data']
                    print('Figshare public metadata:',endpoint,json.dumps({k:public.get(k) for k in ('id','doi','version','license','files')},ensure_ascii=False)[:5000],flush=True)
                except Exception as error:print('Figshare endpoint:',endpoint,str(error),flush=True)
        try:
            with server.broadcast_request('sha256sums.txt') as response:
                manifest=server.broadcast_manifest(response.read(128*1024).decode('ascii'))
            assert manifest, 'Manifesto vazio'
            name='lichess_db_broadcast_2020-04.pgn.zst'
            assert name in manifest
            first=server.broadcast_import_file(name,manifest[name],chess.pgn)
            second=server.broadcast_import_file(name,manifest[name],chess.pgn)
            assert first[0]>0 and second[0]==0,(first,second)
            results['monthly_download']={'ok':True,'latest_manifest':max(manifest),'sample':name,'imported':first[0],'repeat_added':second[0]}
        except Exception as exc:
            results['monthly_download']={'ok':False,'error':str(exc)}
        try:
            raw=server.live_request('/api/broadcast?nb=100','application/x-ndjson',8*1024*1024,60)
            count=server.recent_discover(raw,1)
            assert count>0,'Nenhuma rodada disponível'
            results['recent_discovery']={'ok':True,'rounds':count}
        except Exception as exc:
            results['recent_discovery']={'ok':False,'error':str(exc)}
    print(json.dumps(results,ensure_ascii=False,indent=2))
    if not all(x['ok'] for x in results.values()):raise SystemExit(1)
if __name__=='__main__':main()
