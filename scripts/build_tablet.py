from pathlib import Path
import csv,json,re
root=Path(__file__).resolve().parents[1]
out=root/'tablet-dist';out.mkdir(exist_ok=True)
with (root/'demo.csv').open(encoding='utf-8',newline='') as f:
    puzzles=[dict(id=x['PuzzleId'],fen=x['FEN'],moves=x['Moves'],rating=int(x['Rating']),popularity=int(x['Popularity']),themes=x['Themes'],game=x['GameUrl'],openings=x['OpeningTags']) for x in csv.DictReader(f)]
def read(p): return (root/p).read_text(encoding='utf-8')
def script(s): return '<script>'+re.sub(r'</script',r'<\\/script',s,flags=re.I)+'</script>'
h=read('index.html').replace('__CAISSA_VERSION__','1.9.0 · prévia')
h=h.replace('<link rel="icon" href="/favicon.ico">','').replace('<link rel="stylesheet" href="/style.css">','<style>'+read('style.css')+'\n.tablet-preview-notice{font-size:12px;line-height:1.5;color:var(--muted);border:1px solid var(--line);border-radius:9px;padding:9px 12px;margin:0 0 14px}.training-view .tablet-preview-notice{flex-shrink:0}.training-view .topbar{margin-bottom:3px}@media(max-width:850px){.tablet-preview-notice{font-size:11px}}</style>')
h=h.replace('A instalação inicial é automática. Reserve ao menos 15 GB livres e mantenha o CAISSA aberto. Após concluir, os problemas funcionam offline.','Esta prévia contém apenas uma amostra. A base integral está disponível na edição desktop.')
h=h.replace('<script src="/chess.js"></script>',script('window.CAISSA_PREVIEW_PUZZLES='+json.dumps(puzzles,ensure_ascii=False)+';')+script(read('scripts/tablet_api.js'))+script(read('chess.js')))
h=h.replace('<script src="/training.js"></script>',script(read('training.js')))
app=read('app.js').replace('A base completa é instalada automaticamente no primeiro início.','A base completa está disponível na edição desktop.').replace('Baixar base completa','Base completa (desktop)')
h=h.replace('<script src="/app.js"></script>',script(app)+script(read('scripts/tablet_ui.js')))
(out/'index.html').write_text(h,encoding='utf-8')
print('Tablet preview created:',len(h),'characters;',len(puzzles),'sample puzzles')
