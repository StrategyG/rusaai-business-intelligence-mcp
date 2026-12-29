#!/bin/sh
# Isolated smoke test, no network or host ports.
set -eu
export MCP_HOST=localhost MCP_SECRETS=/tmp
docker compose config -q
docker build -t rusa-pilot-check .
docker run --rm -i --read-only --network none --cap-drop ALL --tmpfs /data:uid=10001,gid=10001,mode=0700 rusa-pilot-check python - <<'PY'
import hashlib,json,os,secrets,subprocess,time,urllib.request
from pathlib import Path
from rusaai_bi_mcp.app import build_dispatcher
assert os.getuid()==10001 and len(build_dispatcher().implemented())==38
path=Path("/data/test.json")
path.write_text(json.dumps({hashlib.sha256(secrets.token_bytes(32)).hexdigest():
    dict(actor_id="test",tenant_id="sample",scopes=["bi.read"],expires_at=time.time()+60)}))
os.environ["RUSA_BI_TOKENS_FILE"]=str(path)
proc=subprocess.Popen(["python","-m","rusaai_bi_mcp.serve"])
try:
    for _ in range(50):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8765/healthz", timeout=1) as r:
                assert r.status==200
                print("UID 10001, registry, healthz OK")
                break
        except OSError:
            time.sleep(.1)
    else:
        raise RuntimeError("health check failed")
finally:
    proc.terminate()
    proc.wait()
PY
# Generate throwaway TLS fixtures in a private directory, never in the build context.
python - <<'PY'
import tempfile,subprocess,pathlib
with tempfile.TemporaryDirectory() as tmp:
    cert=pathlib.Path(tmp)/"fullchain.pem"
    key=pathlib.Path(tmp)/"privkey.pem"
    subprocess.run(["openssl","req","-x509","-nodes","-newkey","rsa:2048","-days","1",
                    "-subj","/CN=localhost","-keyout",key,"-out",cert],check=True,stderr=subprocess.DEVNULL)
    image=next(s.split()[-1] for s in pathlib.Path("compose.yaml").read_text().splitlines() if "image:" in s)
    cmd=["docker","run","--rm","--network","none","--user","10001:10001","--read-only",
         "--cap-drop","ALL","--tmpfs","/tmp","--entrypoint","nginx"]
    for src,dst in [(cert,"/run/tls/fullchain.pem"),(key,"/run/tls/privkey.pem")]:
        src.chmod(0o444)
        cmd+=["-v",f"{src}:{dst}:ro"]
    subprocess.run(cmd+["-v",f"{pathlib.Path('deploy/nginx.conf').resolve()}:/etc/nginx/nginx.conf:ro",image,"-t"],check=True)
PY
