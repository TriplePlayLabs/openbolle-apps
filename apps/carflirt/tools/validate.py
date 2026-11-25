"""Validate in the canonical catalog directory shape, without editing that repository."""
import json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];catalog=Path(os.environ.get('BOLLE_APPS_REPO',ROOT.parent/'openbolle-apps'))
if not (catalog/'tools/controleer.py').is_file():print('SKIP catalog validator: set BOLLE_APPS_REPO');sys.exit(0)
with tempfile.TemporaryDirectory(prefix='carflirt-catalog-') as temp:
 stage=Path(temp)/'carflirt';shutil.copytree(ROOT,stage,ignore=shutil.ignore_patterns('__pycache__','.venv','.git'))
 subprocess.run([sys.executable,str(catalog/'tools/controleer.py'),*(['--contract'] if '--contract' in sys.argv else []),str(stage)],check=True)
 import jsonschema
 jsonschema.validate(json.loads((catalog/'winkel.json').read_text()),json.loads((catalog/'schema/winkel.schema.json').read_text()))
 print('Standalone store schema: PASS')
