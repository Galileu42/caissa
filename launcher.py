import subprocess,sys
from pathlib import Path
import updates
try:
    v=updates.apply_pending()
    if v: print('CAISSA atualizado para',v)
except Exception as e:
    print('Não foi possível instalar a atualização:',e)
    print('A versão anterior será iniciada.')
sys.exit(subprocess.call([sys.executable,str(Path(__file__).resolve().parent/'server.py'),*sys.argv[1:]]))
