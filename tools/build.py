"""Build on Windows x64 with Python 3.12, Node/npm and Inno Setup 6."""
from pathlib import Path
import subprocess as sp, zipfile, os, shutil, sys, sysconfig
BASE = Path(__file__).resolve().parents[1]
os.chdir(BASE)
BUILD = BASE/"build"
STAGE = BUILD/"stage"
def run(*args): sp.run(list(map(str,args)),check=True)
def fetch(url, path):
    if not path.exists():
        run("curl.exe","--fail","--location","--retry","3","--output",str(path)+".part",url)
        Path(str(path)+".part").replace(path)
def prepare():
    if sys.platform!="win32" or sys.version_info[:2]!=(3,12) or sys.maxsize < 2**32: raise SystemExit("Build with Windows x64 Python 3.12")
    BUILD.mkdir(exist_ok=True)
    # This generated folder alone may be refreshed. Do not package a developer checkout.
    if STAGE.exists():
        assert STAGE.resolve().parent == BUILD.resolve() and not STAGE.is_symlink() and not STAGE.is_junction()
        shutil.rmtree(STAGE)
    STAGE.mkdir()
    for folder in ("app","vendor","licenses"): shutil.copytree(BASE/folder,STAGE/folder,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    for f in ("README.md","LICENSE","package.json","package-lock.json"): shutil.copy2(f,STAGE)
    shutil.copy2("tools/codex-dist.json",STAGE/"app")
    sp.run([shutil.which("npm.cmd"),"ci","--ignore-scripts","--omit=dev","--no-audit","--no-fund"],cwd=STAGE,check=True)
    nver="24.18.0"; n=f"node-v{nver}-win-x64"; nz=BUILD/(n+".zip")
    fetch(f"https://nodejs.org/dist/v{nver}/{n}.zip",nz)
    with zipfile.ZipFile(nz) as z:
        for fname in ("node.exe","LICENSE"):
            dst=STAGE/"node"/fname;dst.parent.mkdir(exist_ok=True)
            with z.open(n+"/"+fname) as src, dst.open("wb") as out: shutil.copyfileobj(src,out)
    pz=BUILD/"python-3.12.10-embed-amd64.zip"
    fetch("https://www.python.org/ftp/python/3.12.10/"+pz.name,pz)
    py=STAGE/"python"
    with zipfile.ZipFile(pz) as z: z.extractall(py)
    (py/"python312._pth").write_text("python312.zip\n.\nsite-packages\n../app\n../vendor/weflow\n",encoding="ascii")
    run(sys.executable,"-m","pip","install","--disable-pip-version-check","--no-compile","--only-binary=:all:","--no-deps","--target",py/"site-packages","sqlcipher3-wheels==0.5.7","zstandard==0.25.0")
    run(py/"python.exe","-c","import sqlcipher3,zstandard,read_queries")
if __name__=="__main__":
    prepare()
    if "--stage-only" not in sys.argv:
        default=Path(os.environ["LOCALAPPDATA"])/"Programs/Inno Setup 6/ISCC.exe"
        compiler=os.environ.get("ISCC") or shutil.which("iscc") or (default if default.exists() else Path(os.environ["ProgramFiles(x86)"])/"Inno Setup 6/ISCC.exe")
        run(compiler,"installer/setup.iss")
