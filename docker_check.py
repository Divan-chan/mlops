import os
import json
import subprocess
from pathlib import Path
from datetime import datetime, timezone

def main():
    env = os.environ.copy()
    git = subprocess.run(['git','rev-parse','HEAD'], capture_output=True, text=True)
    env['GIT_SHA'] = git.stdout.strip() or 'local'
    def compose(*args):
        subprocess.run(['docker','compose',*args], env=env, check=True)

    def check(mode):
        env['MODEL_VERSION'] = mode
        compose('up','-d','--force-recreate','api')
        compose('exec','-T','api','python','smoke.py',mode)
        compose('cp',f'api:/app/artifacts/smoke_{mode}.json',f'artifacts/local/{mode}.json')

    out = Path('artifacts/local')
    out.mkdir(exist_ok=True, parents=True)
    compose('build','api')
    check('active')
    try:
        check('baseline')
    finally:
        check('active')
    info = dict(image='canada-sales:v1',commit=env['GIT_SHA'],time=datetime.now(timezone.utc).isoformat())
    for name in ['active','baseline']:
        info[name] = json.loads((out/f'{name}.json').read_text())['summary']
    (out/'docker.json').write_text(json.dumps(info, indent=2))
    print('Docker OK', info)

if __name__ == '__main__':
    main()
