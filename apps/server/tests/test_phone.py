import urllib.error
import urllib.request

import pytest

from prometheus.studio import phone, qr


def get(url: str, **headers: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as res:
        return res.status, res.read(), res.headers


def test_a_phone_gets_one_models_files_until_stopped(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(phone.BIND, "127.0.0.1")
    (tmp_path / "m.glb").write_bytes(b"glTF0123456789")
    (tmp_path / "secret.txt").write_text("no")
    share = phone.PhoneShare()
    try:
        link = share.link("<Barrel>", {"glb": tmp_path / "m.glb", "usdz": tmp_path / "none.usdz"})
        url = link["url"]
        assert url.startswith("http://127.0.0.1:") and link["android"] and not link["ios"]
        _, page, _ = get(url)
        assert b"&lt;Barrel&gt;" in page and b"<Barrel>" not in page and b"scene-viewer" in page
        assert get(url + "model.glb")[1] == b"glTF0123456789"
        status, part, headers = get(url + "model.glb", Range="bytes=0-3")
        assert (status, part, headers["Content-Range"]) == (206, b"glTF", "bytes 0-3/14")
        root = url.split("/ar/")[0]
        for wrong in ("secret.txt", "model.usdz", "..%2Fsecret.txt", "model.glb/x"):
            with pytest.raises(urllib.error.HTTPError):
                get(url + wrong)
        with pytest.raises(urllib.error.HTTPError):
            get(root + "/ar/guess/")
        old, url = url, share.link("Barrel", {"glb": tmp_path / "m.glb"})["url"]
        with pytest.raises(urllib.error.HTTPError):
            get(old)
    finally:
        share.stop()
    with pytest.raises(urllib.error.URLError):
        get(url)


def test_qr_has_the_shape_of_its_version() -> None:
    assert len(qr.matrix("x" * 10)) == 21  # version 1
    assert len(qr.matrix("http://192.168.100.100:65535/ar/" + "a" * 22 + "/")) == 33  # 4
    assert qr.svg("x").startswith("<svg")
    with pytest.raises(ValueError, match="too long"):
        qr.matrix("x" * 200)
