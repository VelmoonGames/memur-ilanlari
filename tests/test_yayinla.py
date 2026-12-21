import subprocess
import time
from datetime import datetime
from pathlib import Path

from toplayici.calistir import _yayinla, kilit_al, kilit_birak

SIMDI = datetime(2026, 12, 9, 14, 0)


def git(kok: Path, *a: str) -> str:
    return subprocess.run(["git", *a], cwd=kok, capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.strip()


def _repo(tmp: Path, ad: str, origin: Path | None = None) -> Path:
    if origin:
        subprocess.run(["git", "clone", "-q", str(origin), str(tmp / ad)], check=True)
        k = tmp / ad
    else:
        k = tmp / ad
        k.mkdir()
        git(k, "init", "-q", "-b", "main")
    git(k, "config", "user.name", "t")
    git(k, "config", "user.email", "t@t")
    return k


def _veri(k: Path, icerik: str) -> Path:
    v = k / "docs" / "data" / "ilanlar.json"
    v.parent.mkdir(parents=True, exist_ok=True)
    v.write_text(icerik, encoding="utf-8")
    return v


def _origin_ile(tmp: Path):
    origin = tmp / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    a = _repo(tmp, "a")
    _veri(a, "{}")
    (a / "README.md").write_text("x", encoding="utf-8")
    git(a, "add", "-A"); git(a, "commit", "-qm", "ilk")
    git(a, "remote", "add", "origin", str(origin)); git(a, "push", "-q", "-u", "origin", "main")
    return origin, a


def test_yalniz_veri_dosyasi_commitlenir(tmp_path):
    origin, a = _origin_ile(tmp_path)
    (a / "app.js").write_text("yarim", encoding="utf-8")
    git(a, "add", "app.js")  # kullanıcının yarım işi
    v = _veri(a, '{"yeni": 1}')
    _yayinla(SIMDI, a, v)
    assert git(a, "show", "--name-only", "--format=", "HEAD") == "docs/data/ilanlar.json"
    assert "app.js" in git(a, "diff", "--cached", "--name-only")  # hâlâ sadece hazırlıkta
    assert git(a, "rev-parse", "HEAD") == git(a, "rev-parse", "origin/main")


def test_main_disinda_yayinlamaz(tmp_path):
    origin, a = _origin_ile(tmp_path)
    git(a, "checkout", "-q", "-b", "deneme")
    once = git(a, "rev-parse", "HEAD")
    _yayinla(SIMDI, a, _veri(a, '{"yeni": 1}'))
    assert git(a, "rev-parse", "HEAD") == once


def test_push_reddedilirse_rebase_edip_dener(tmp_path):
    origin, a = _origin_ile(tmp_path)
    b = _repo(tmp_path, "b", origin)
    (b / "README.md").write_text("github'dan düzenleme", encoding="utf-8")
    git(b, "commit", "-qam", "readme"); git(b, "push", "-q")
    _yayinla(SIMDI, a, _veri(a, '{"yeni": 1}'))
    git(a, "fetch", "-q")
    assert git(a, "rev-parse", "HEAD") == git(a, "rev-parse", "origin/main")
    assert (a / "README.md").read_text(encoding="utf-8") == "github'dan düzenleme"


def test_kilit(tmp_path):
    k = tmp_path / "kilit"
    assert kilit_al(k) is True
    assert kilit_al(k) is False  # ikinci çalıştırma beklemeden çıkar
    kilit_birak(k)
    assert kilit_al(k) is True
    eski = time.time() - 3600
    import os
    os.utime(k, (eski, eski))  # 1 saatlik takılı kilit
    assert kilit_al(k) is True


def test_osym_dosyasi_da_yayinlanir(tmp_path):
    origin, a = _origin_ile(tmp_path)
    v = _veri(a, '{"x":1}')
    o = v.with_name("osym.json")
    o.write_text("{}", encoding="utf-8")
    _yayinla(SIMDI, kok=a, veri=v, ek=o)
    assert git(origin, "show", "--name-only", "--format=", "main").split() == [
        "docs/data/ilanlar.json", "docs/data/osym.json"]
